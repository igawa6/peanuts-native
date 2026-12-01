"""PEANUTS(upstream-candidate): Sparse uploads use the production uploader and deswizzler with a CPU copy sink.

Mapped, changed and unmapped pages must match a full decode without staging the
unchanged volume. No game data or Vulkan driver is needed.
"""
from pathlib import Path
import os
import shlex
import shutil
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[3]


class SparseVolume(unittest.TestCase):
    @unittest.skipUnless(shutil.which('cc'), 'C compiler required')
    def test_partial_uploads(self):
        source = (ROOT / 'dm/gfx/vk_android/vka_tex.c').read_text()
        ranges = source[source.index('static void sub_range('):source.index('// The finest level with a mapped page')]
        zeros = source[source.index('static int zero_rows('):source.index('// Tiles across image level')]
        upload = source[source.index('static void upload_sparse_parts('):source.index('static void upload_sparse(')]
        pre = r'''
#include <assert.h>
#include <stdint.h>
#include <stdatomic.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include "dm/gfx/tex/nvn_deswizzle.h"
typedef int VkCommandBuffer;
typedef uint8_t *VkBuffer;
typedef struct { uint64_t bufferOffset; uint32_t bufferRowLength, bufferImageHeight;
    struct { uint32_t aspectMask, mipLevel, baseArrayLayer, layerCount; } imageSubresource;
    struct { int32_t x, y, z; } imageOffset;
    struct { uint32_t width, height, depth; } imageExtent;
} VkBufferImageCopy;
typedef struct { int vk; uint32_t bw, bh, bpb; } vka_fmt;
typedef struct { uint8_t *ptr, *buf; uint64_t off; } vka_span;
typedef struct { nvn_texdesc d; nvn_texlayout L; vka_fmt f; uint8_t *mem, *img; void *vpool, *rs;
    uint64_t serial; uint32_t levels, base, w, h, depth, layers, aspect; } vka_img;
enum { NVN_TEXTURE_TARGET_3D = 2, VK_IMAGE_LAYOUT_GENERAL = 1, ZHALF = 2 << 20 };
#define VRED(...) do { fprintf(stderr, __VA_ARGS__); abort(); } while (0)
#define VRED_ONCE(...) VRED(__VA_ARGS__)
#define VLOG(...) ((void)0)
static uint8_t zero_bytes[ZHALF], *g_zbuf = zero_bytes, *scratch;
static uint8_t *mapped, *changed; static size_t pages, staged, largest, copies;
static vka_img *current;
static int zero_src(void) { return 1; }
static int is_astc(int f) { (void)f; return 0; }
static const uint8_t k_astc_zero[16] = {0};
static void astc_zero_blocks(uint8_t *p, size_t n) { (void)p; (void)n; }
static int res_level(vka_img *im, uint32_t i, uint32_t r, uint64_t b) { (void)im; (void)i; (void)r; (void)b; return 0; }
static uint32_t rs_ntx(vka_img *im, uint32_t i) { (void)im; (void)i; abort(); }
static int vks_tile(void *p, uint32_t i, uint32_t l, uint32_t x, uint32_t y, int b) { (void)p; (void)i; (void)l; (void)x; (void)y; (void)b; abort(); }
static int page_any(uint8_t *table, uint64_t addr, uint64_t len) {
    uint64_t off = addr - (uintptr_t)current->mem;
    assert(off + len <= current->L.size);
    for (size_t p = off / 4096; p < (off + len + 4095) / 4096; p++) if (table[p]) return 1;
    return 0;
}
static int nvn_sparse_any(void *p, uint64_t a, uint64_t n) { (void)p; return page_any(mapped, a, n); }
static int nvn_sparse_since(void *p, uint64_t a, uint64_t n, uint64_t g, uint64_t s) { (void)p; (void)g; (void)s; return page_any(changed, a, n); }
static uint64_t nvn_sparse_copy(void *p, uint8_t *dst, uint64_t a, uint64_t n) {
    (void)p; uint64_t off = a - (uintptr_t)current->mem, zero = 0; assert(off + n <= current->L.size);
    for (uint64_t k = 0; k < n; k++) { int m = mapped[(off + k) / 4096]; dst[k] = m ? current->mem[off + k] : 0; zero += !m; }
    return zero;
}
static int vka_scratch(size_t size, size_t align, vka_span *s) {
    (void)align; free(scratch); scratch = malloc(size); assert(scratch);
    memset(scratch, 0xCD, size); *s = (vka_span){scratch, scratch, 0};
    staged += size; if (size > largest) largest = size; return 1;
}
static VkCommandBuffer vka_up_point(VkCommandBuffer cb) { return cb; }
static void copy_buffer(VkCommandBuffer cb, VkBuffer buf, uint8_t *img, int layout, uint32_t n, const VkBufferImageCopy *r) {
    (void)cb; (void)layout; const vka_fmt *f = &current->f;
    size_t pitch = (current->w + f->bw - 1) / f->bw * f->bpb, rows = (current->h + f->bh - 1) / f->bh;
    for (uint32_t k = 0; k < n; k++, copies++) {
        assert(r[k].imageSubresource.mipLevel == 0 && r[k].imageSubresource.baseArrayLayer == 0 && r[k].imageSubresource.layerCount == 1);
        assert(r[k].imageOffset.x == 0 && r[k].imageOffset.y >= 0 && r[k].imageOffset.z >= 0);
        assert(r[k].imageOffset.y + r[k].imageExtent.height <= current->h && r[k].imageOffset.z + r[k].imageExtent.depth <= current->depth);
        size_t rp = (r[k].bufferRowLength + f->bw - 1) / f->bw * f->bpb;
        size_t rh = ((r[k].bufferImageHeight ? r[k].bufferImageHeight : r[k].imageExtent.height) + f->bh - 1) / f->bh;
        size_t nr = (r[k].imageExtent.height + f->bh - 1) / f->bh;
        for (uint32_t z = 0; z < r[k].imageExtent.depth; z++) for (size_t y = 0; y < nr; y++) {
            size_t src = r[k].bufferOffset + (z * rh + y) * rp;
            if (buf == g_zbuf) assert(src + pitch <= ZHALF);
            size_t dst = ((r[k].imageOffset.z + z) * rows + r[k].imageOffset.y / f->bh + y) * pitch;
            memcpy(img + dst, buf + src, pitch);
        }
    }
}
static struct { void (*vkCmdCopyBufferToImage)(VkCommandBuffer, VkBuffer, uint8_t *, int, uint32_t, const VkBufferImageCopy *); } vk = {copy_buffer};
static void copy_bound(vka_img *im, VkCommandBuffer cb, const vka_span *s, uint32_t i, uint32_t ly, uint32_t w, uint32_t h, size_t p, uint32_t r, uint32_t k, uint32_t e, uint32_t y) {
    (void)im; (void)cb; (void)s; (void)i; (void)ly; (void)w; (void)h; (void)p; (void)r; (void)k; (void)e; (void)y; abort();
}
'''
        cases = r'''
static void check(vka_img *im, int all, size_t bound) {
    size_t row = (im->w + im->f.bw - 1) / im->f.bw * im->f.bpb, rows = (im->h + im->f.bh - 1) / im->f.bh, size = row * rows * im->depth;
    uint8_t *storage = malloc(im->L.size), *expected = malloc(size);
    assert(storage && expected); nvn_sparse_copy(im, storage, (uintptr_t)im->mem, im->L.size);
    assert(!nvn_deswizzle(&im->d, 0, 0, storage, expected, row));
    staged = largest = copies = 0; upload_sparse_parts(im, 1, 0, 0, all, 0);
    assert(!memcmp(expected, im->img, size));
    if (staged > bound) fprintf(stderr, "target %d format %#x packed %#x: staging %zu > %zu\n", im->d.target, im->d.format, im->d.pkg_block_h, staged, bound);
    assert(staged <= bound);
    free(storage); free(expected);
}
static void volume(int fmt, int sw, int packed, int is3d, int wide) {
    vka_img im = {0}; im.d = (nvn_texdesc){is3d ? 2 : 1, fmt, 0x20, 0, wide ? 1664 : 192, wide ? 448 : 68, is3d ? (wide ? 49 : 113) : 1, 1, 0, packed};
    nvn_tex_layout(&im.d, &im.L); im.w = im.d.width; im.h = im.d.height; im.depth = im.d.depth; im.levels = im.layers = 1;
    int bw, bh; im.f.bpb = nvn_fmt_bpb(fmt, &bw, &bh); im.f.bw = bw; im.f.bh = bh;
    im.mem = malloc(im.L.size); im.vpool = &im; current = &im;
    size_t slice = (im.w + bw - 1) / bw * im.f.bpb * ((im.h + bh - 1) / bh), size = slice * im.depth;
    im.img = malloc(size); memset(im.img, 0xAB, size);
    for (size_t n = 0; n < im.L.size; n++) im.mem[n] = (n * 13 + n / 4096) % 251 + 1;
    pages = (im.L.size + 4095) / 4096; mapped = calloc(pages, 1); changed = calloc(pages, 1); nvn_gob_switch2 = sw;
    uint32_t br, sd; uint64_t sb;
    assert(!(is3d ? nvn_deswizzle_slabs(&im.d, 0, &br, &sd, &sb) : nvn_deswizzle_bands(&im.d, 0, &sd, &sb)));
    size_t rows = (im.h + bh - 1) / bh, selected = sb / 4096;
    size_t bound = is3d ? (slice / rows) * (br < rows ? br : rows) * sd : size;
    assert(selected < pages); mapped[selected] = 1; check(&im, 1, bound);
    if (wide) printf("wide volume %#x: one changed page stages %zu bytes, a full depth slab %zu\n", fmt, staged, slice * sd);
    check(&im, 0, 0); assert(!copies); // no pages or mappings changed
    memset(im.mem + selected * 4096, 0x6E, 4096); changed[selected] = 1; check(&im, 0, bound);
    if (is3d && rows > br) { // another band of the same slab; its removal must leave the first band intact
        size_t other = selected + sb / ((rows + br - 1) / br) / 4096;
        assert(other < pages && other != selected); memset(changed, 0, pages);
        changed[other] = mapped[other] = 1; check(&im, 0, bound);
        mapped[other] = 0; check(&im, 0, 0);
        memset(changed, 0, pages); changed[selected] = 1;
    }
    mapped[selected] = 0; check(&im, 0, 0); // unmapping must erase stale texels without staging
    memset(changed, 0, pages); selected = ((im.L.layer_size - 1) / sb) * sb / 4096;
    if (selected >= pages) selected = pages - 1;
    changed[selected] = mapped[selected] = 1; check(&im, 0, bound); // clipped final slab
    memset(mapped, 1, pages); memset(changed, 1, pages); check(&im, 0, size);
    memset(mapped, 0, pages); check(&im, 0, 0);
    free(im.mem); free(im.img); free(mapped); free(changed);
}
int main(void) {
    for (int sw = 0; sw < 2; sw++) for (int fmt = 0; fmt < 3; fmt++) for (int packed = 0; packed < 2; packed++)
        volume(fmt == 0 ? 0x42 : fmt == 1 ? 0x50 : 0x25, sw, packed ? 0x42 : 0, 1, 0);
    volume(0x42, 0, 0, 0, 0); volume(0x25, 1, 0, 0, 0);
    volume(0x42, 0, 0, 1, 1); volume(0x50, 0, 0, 1, 1); free(scratch);
    puts("sparse uploads: bytes match; changed, absent and unmapped slabs bounded"); return 0;
}
'''
        with tempfile.TemporaryDirectory(prefix='sparse-volume-') as directory:
            path = Path(directory)
            c = path / 'volume.c'
            c.write_text(pre + ranges + zeros + upload + cases)
            binary = path / 'volume'
            flags = shlex.split(os.environ.get('CC_FLAGS', ''))
            subprocess.run(['cc', '-std=c11', '-O2', *flags, '-I', str(ROOT), str(c),
                            str(ROOT / 'dm/gfx/tex/nvn_deswizzle.c'), str(ROOT / 'dm/gfx/nvn/nvn_tex.c'),
                            '-o', str(binary)], check=True)
            subprocess.run([str(binary)], check=True, timeout=45)


if __name__ == '__main__':
    unittest.main()
