// SPDX-License-Identifier: GPL-3.0-only
//! The stencil a shader stored into a depth-stencil texture's storage, on its way into the image.
//!
//! A game clears or fills the stencil of a depth-stencil texture with a compute shader that stores into the texture's storage
//! through a storage buffer (Skyrim: a 4x4 pattern of 0 to 30 in the stencil's low five bits, its clear of the scene's stencil
//! each frame). On the console the texture is its storage; here it is an image the GPU drew, which kept the stencil from before.
//! So after the dispatch the stencil bytes are unpacked ([`rt_texture::stencil_plane`]) and copied into the image's stencil. Its
//! depth stays the image's: the host never writes the depth into such storage, so what is there is not the game's.

use super::compute::{End, Kernel, KernelInfo};
use super::lifetime::cache;
use super::vk::*;
use super::{PnVkbGpuWrite, PnVkbKeptMemory, Tex, tex};
use crate::diag::{PN_VKB_DESC_STORAGE_BUFFER, PN_VKB_RES_BUF, PN_VKB_RES_WRITE, PnVkbRes};
use rt_texture::USAGE_TRANSFER_DST;
use rt_texture::cache::PnTexCache;
use rt_texture::image::PnTexImg;
use rt_texture::live_images::{pn_tex_live_first, pn_tex_live_next};
use rt_texture::stencil_plane::STENCIL_PLANE_SPV;
use std::ffi::{c_int, c_void};
use std::ptr::{null, null_mut, with_exposed_provenance};
use std::slice::from_raw_parts;
use std::sync::OnceLock;
use std::sync::atomic::{AtomicI32, AtomicU32, Ordering::Relaxed};

/// `NVN_FORMAT_DEPTH24_STENCIL8`, `NVN_TEXTURE_FLAGS_COMPRESSIBLE`, `NVN_TEXTURE_TARGET_2D`.
const DEPTH24_STENCIL8: i32 = 0x35;
const COMPRESSIBLE: i32 = 8;
const TARGET_2D: i32 = 1;

/// An image and the store to carry into it.
struct Store {
    image: u64,
    serial: u64,
    size: [u32; 2],
    /// The storage in the placed memory, and the shader's push constants.
    from: BufferPart,
    push: [u32; 8],
}

impl Tex {
    /// The shader's pipeline: tried once.
    fn stencil_kernel(&self) -> Option<&'static Kernel> {
        static KERNEL: OnceLock<Option<Kernel>> = OnceLock::new();
        let make = || {
            let info = KernelInfo {
                code: STENCIL_PLANE_SPV,
                sampler: 0,
                writes_image: false,
                constants: size_of::<[u32; 8]>(),
                in_frame: true,
                stop: null(),
            };
            self.make_kernel(&info).ok().map(|(k, _)| k)
        };
        KERNEL.get_or_init(make).as_ref()
    }

    /// The image last used of those the GPU drew whose storage starts at `addr` and ends within `size` bytes. The caller holds the
    /// cache's lock.
    unsafe fn stencil_image(&self, c: *mut PnTexCache, addr: u64, size: u64) -> *mut PnTexImg {
        let mem: *const u8 = with_exposed_provenance(addr as usize);
        let mut found: *mut PnTexImg = null_mut();
        // SAFETY: the live images.
        unsafe {
            let (live, mut place) = (&raw const (*c).live, 0);
            let mut im = pn_tex_live_first(live, mem, &mut place);
            while !im.is_null() {
                let covered = (*im).mem == mem
                    && (*im).d.format == DEPTH24_STENCIL8
                    && (*im).d.flags & COMPRESSIBLE != 0
                    && size >= (*im).L.size;
                let newer = found.is_null() || (*im).last_frame > (*found).last_frame;
                if covered
                    && newer
                    && (*im).gpu_owned != 0
                    && (*im).inited != 0
                    && !self.pool_gone(im)
                {
                    found = im;
                }
                im = pn_tex_live_next(live, im, mem, &mut place);
            }
        }
        found
    }

    /// What to record for `im`; None: it has more than one level, layer or sample, or the GPU cannot read its storage in one piece.
    fn stencil_plan(&self, im: &PnTexImg, addr: u64) -> Option<Store> {
        let one = im.samples <= 1 && im.layers == 1 && im.levels == 1 && im.base == 0;
        let writable = im.aspect & ASPECT_STENCIL != 0 && im.usage & USAGE_TRANSFER_DST != 0;
        if !one
            || !writable
            || !im.par.is_null()
            || im.d.target != TARGET_2D
            || im.L.is_switch2 != 0
        {
            return None;
        }
        let at = self.level_back((&im.d, &im.L), addr, [0, 0], 4);
        if !at.addr_ok || at.base != 0 || at.dst_off % 4 != 0 {
            return None;
        }
        let align = self.dev.storage_buffer_align.max(1);
        let start = at.dst_off / align * align;
        let range = at.dst_off - start + at.bytes;
        let pitch = im.w.div_ceil(4);
        if range > self.dev.storage_buffer_range.into()
            || pitch.div_ceil(64).max(im.h) > self.dev.max_groups
        {
            return None;
        }
        Some(Store {
            image: im.img.addr() as u64,
            serial: im.serial,
            size: [im.w, im.h],
            from: BufferPart {
                buffer: at.dst_buf,
                offset: start,
                range,
            },
            push: [
                ((at.dst_off - start) / 4) as u32,
                im.d.width,
                im.d.height,
                at.gobs,
                at.th,
                im.w,
                im.h,
                pitch,
            ],
        })
    }

    /// The stencil a dispatch stored into the `size` bytes at `addr`, into the image of the depth-stencil texture there.
    unsafe fn stencil_stored(&self, c: *mut PnTexCache, cmd: Handle, addr: u64, size: u64) -> bool {
        static LEFT: AtomicI32 = AtomicI32::new(0);
        static DONE: AtomicU32 = AtomicU32::new(0);
        if !self.live().is_none_or(|l| l.stencil_store.load(Relaxed)) {
            return false;
        }
        // SAFETY: the cache's lock around the live images and the one found, which the write noted keeps until this submission is done.
        let s = unsafe {
            (self.host.write_back.lock)(1);
            let im = self.stencil_image(c, addr, size);
            let mut s = None;
            if !im.is_null() {
                s = self
                    .stencil_plan(&*im, addr)
                    .filter(|_| self.stencil_kernel().is_some());
                if s.is_some() {
                    let write = PnVkbGpuWrite {
                        level: -1,
                        part: null(),
                        alias_later: false,
                        by_slot: false,
                        file: c"stencil_store.rs".as_ptr(),
                        line: line!() as c_int,
                    };
                    self.gpu_wrote(c, im, &write, -1, None);
                } else {
                    let (serial, w, h) = ((*im).serial, (*im).w, (*im).h);
                    let (layers, samples) = ((*im).layers, (*im).samples);
                    self.red_once(&LEFT, || {
                        format!(
                            "a shader stores into the storage of depth-stencil texture serial {serial} ({w}x{h}, {layers} layers, {samples} samples): not carried into its image"
                        )
                    });
                }
            }
            (self.host.write_back.lock)(0);
            s
        };
        let (Some(s), Some(k)) = (s, self.stencil_kernel()) else {
            return false;
        };
        let [width, height] = s.size;
        let pitch = s.push[7];
        let bytes = u64::from(pitch) * 4 * u64::from(height);
        let mut rows = PnVkbKeptMemory {
            buffer: 0,
            offset: 0,
            ptr: null_mut(),
        };
        let align = self.dev.storage_buffer_align.max(16);
        // SAFETY: the host writes what it gives.
        if unsafe { (self.host.upload.scratch)(bytes, align, &mut rows) } == 0 {
            return false;
        }
        let to = End::Buffer(BufferPart {
            buffer: rows.buffer,
            offset: rows.offset,
            range: bytes,
        });
        if !self.bind_buffers(cmd, k, &End::Buffer(s.from), &to) {
            return false;
        }
        self.full_barrier(cmd, line!()); // the dispatch's stores
        self.bind_kernel(cmd, k);
        self.dispatch(cmd, k, &s.push, [pitch.div_ceil(64), height]);
        // SAFETY: a note to the replay.
        unsafe { (self.host.pipeline_changed)() };
        self.full_barrier(cmd, line!());
        let copy = BufferImageCopy {
            buffer_offset: rows.offset,
            row_length: pitch * 4,
            aspect: ASPECT_STENCIL,
            layers: 1,
            extent: [width, height, 1],
            ..Default::default()
        };
        // SAFETY: the rows just written and the image, which has a stencil of this size.
        unsafe {
            (self.vk.cmd_copy_buffer_to_image)(cmd, rows.buffer, s.image, LAYOUT_GENERAL, 1, &copy);
        }
        self.full_barrier(cmd, line!());
        if DONE.fetch_add(1, Relaxed) < 4 {
            self.log(format!(
                "stencil stored through a storage buffer: carried into texture serial {} ({width}x{height})",
                s.serial
            ));
        }
        true
    }
}

/// The dispatch recorded into `cmd` had the `n` bindings `res`: the stencil it stored through a storage buffer into a depth-stencil
/// texture's storage, into the texture's image (`DM_VK_STENCIL_STORE`).
///
/// # Safety
/// `cmd` is being recorded by this thread, outside a render pass; the caller does not hold the cache's lock. `res` holds `n`
/// bindings, none where that is not above 0.
#[unsafe(no_mangle)]
pub unsafe extern "C" fn pn_vkb_tex_stencil_stored(
    cmd: *mut c_void,
    res: *const PnVkbRes,
    n: c_int,
) {
    let (Some(t), Ok(n @ 1..)) = (tex(), usize::try_from(n)) else {
        return;
    };
    // SAFETY: the caller's contract.
    for r in unsafe { from_raw_parts(res, n) }
        .iter()
        .filter(|r| stores(r))
    {
        // SAFETY: as above.
        unsafe { t.stencil_stored(cache(), cmd, r.addr, r.size) };
    }
}

/// Whether a shader may store into guest memory through this binding.
fn stores(r: &PnVkbRes) -> bool {
    r.what == PN_VKB_RES_BUF
        && r.desc == PN_VKB_DESC_STORAGE_BUFFER
        && r.flags & PN_VKB_RES_WRITE != 0
        && r.addr != 0
        && r.size != 0
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn only_a_writable_storage_buffer_in_guest_memory_stores() {
        let buffer = PnVkbRes {
            what: PN_VKB_RES_BUF,
            desc: PN_VKB_DESC_STORAGE_BUFFER,
            flags: PN_VKB_RES_WRITE,
            addr: 0x1000,
            size: 256,
            ..Default::default()
        };
        assert!(stores(&buffer));
        for other in [
            PnVkbRes { what: 2, ..buffer },
            PnVkbRes { desc: 6, ..buffer },
            PnVkbRes { flags: 0, ..buffer },
            PnVkbRes { addr: 0, ..buffer },
            PnVkbRes { size: 0, ..buffer },
        ] {
            assert!(!stores(&other));
        }
    }
}
