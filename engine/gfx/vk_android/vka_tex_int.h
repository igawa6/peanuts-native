// The texture cache's files (vka_tex.c and vka_tex_*.c): what they share. Included by them only
#ifndef VKA_TEX_INT_H
#define VKA_TEX_INT_H
#include "vka.h"
#include "vka_poolslot.h"
#include "../nvn/nvn_gpu.h"
#include "../tex/nvn_deswizzle.h"
#include "../nvn/dmsh_abi_vk.h"
#include "../nvn/nvn_dirty.h"
#include <errno.h>
#include <fcntl.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/mman.h>
#include <unistd.h>
#include "vka_zshare.h"
#include "vka_gml.h"
#include "vka_texlimit.h"
#include "vka_linger.h"
#include "vka_spvpatch.h"
#include "game_profile.h"
#include "vka_texown.h"
#include "vka_presentpin.h"   // the present's pin only on a serial miss (engine/host/tests/t_android_presentpin.c)
#include "vka_sampfilter.h"
#include "vka_tbuf.h"   // which GPU writes keep a texel buffer from being read through the CPU's copy
#include "vka_spanix.h"   // the address indexes over g_gw (engine/host/tests/t_android_spanix.c)
#include "vka_texcontent.h"   // which first-sampled textures take their content from their storage, NVN2 and NVN1 (engine/host/tests/t_android_texcontent.c)
#include "vka_texfollow.h"   // the follow rule: CPU-written textures for every game, kept off GPU-written storage (engine/host/tests/t_android_texfollow.c)
#include "vka_wbfollow.h"
#include "vka_raw32.h"   // profile image_raw32 (id_view)
#include "vka_cubeview.h"   // a cube view's layers, NVN cubes as Vulkan faces (view_of, storage_subres)
#include "vka_relist.h"   // a sampled view in a format the image's list lacks: the image remade with it (img_relist; engine/host/tests/t_android_relist.c)
#include "vka_sparse_plain.h"   // profile sparse_plain_all, on by default (storage_mode, mirror_mip_storage, vka_tex_mirror_mip)
#include "../nvn/nvn_tex.h"
#include "vka_imgfam.h"   // image families: live resolution variants share one allocation (DM_VK_IMG_FAMILY)
enum { VL_PER_IMAGE = VKFL_MAX };   // learned formats one image takes at most (vka_img.fl.x)   // under g_vlmu
#pragma GCC visibility push(hidden)   // one library: the files reach each other's state directly, not through the GOT
// vka_tex.c
// vka_tex_fmt.c
VkFormatFeatureFlags feats(VkFormat f);
extern _Thread_local int t_vl_run;
extern pthread_mutex_t g_vlmu;
int vl_bytes(VkFormat v);
int vl_pair_ok(VkFormat a, VkFormat b);
int vl_formats(VkFormat a, uint32_t w, uint32_t h, int img, VkFormat *out, int max);
int vl_learn(VkFormat a, VkFormat b, uint32_t w, uint32_t h);
#pragma GCC visibility pop
static VkFormat srgb_twin(VkFormat f) {
    switch (f) {
    case VK_FORMAT_R8G8B8A8_UNORM: return VK_FORMAT_R8G8B8A8_SRGB; case VK_FORMAT_B8G8R8A8_UNORM: return VK_FORMAT_B8G8R8A8_SRGB;
    case VK_FORMAT_BC1_RGB_UNORM_BLOCK: return VK_FORMAT_BC1_RGB_SRGB_BLOCK; case VK_FORMAT_BC1_RGBA_UNORM_BLOCK: return VK_FORMAT_BC1_RGBA_SRGB_BLOCK;
    case VK_FORMAT_BC2_UNORM_BLOCK: return VK_FORMAT_BC2_SRGB_BLOCK; case VK_FORMAT_BC3_UNORM_BLOCK: return VK_FORMAT_BC3_SRGB_BLOCK; case VK_FORMAT_BC7_UNORM_BLOCK: return VK_FORMAT_BC7_SRGB_BLOCK;
    default: return f >= VK_FORMAT_ASTC_4x4_UNORM_BLOCK && f <= VK_FORMAT_ASTC_12x12_SRGB_BLOCK ? (VkFormat)(f + 1) : f;
    }
}
static VkFormat raw_unorm_twin(VkFormat f) {
    switch (f) {
    case VK_FORMAT_R8G8B8A8_SRGB: return VK_FORMAT_R8G8B8A8_UNORM;
    case VK_FORMAT_B8G8R8A8_SRGB: return VK_FORMAT_B8G8R8A8_UNORM;
    case VK_FORMAT_A8B8G8R8_SRGB_PACK32: return VK_FORMAT_A8B8G8R8_UNORM_PACK32;
    default: return f;
    }
}
#endif
