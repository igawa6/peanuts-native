// The offset a texel buffer view must be a multiple of (VkBufferViewCreateInfo, Vulkan 1.3's texel buffer alignment, always on there), kept apart
// from vka_dev.c so dm/tools/tests/test_vka_tbuf_align.py can build it alone. min_align: minTexelBufferOffsetAlignment, the limit without Vulkan 1.3; bytes: the device's
// uniform or storage TexelBufferOffsetAlignmentBytes (0: not reported); single_texel: its matching ...OffsetSingleTexelAlignment; texel: the view format's texel size in bytes;
// on: 0 for the old rule (DM_VK_TBUF_ALIGN=0). The lesser of bytes and, where one texel suffices, the texel's size (one component's for a three-component format)
#pragma once
#include <stdint.h>

static inline uint32_t vka_tbuf_align_rule(uint32_t min_align, uint32_t bytes, int single_texel, uint32_t texel, int on) {
    if (!on || !bytes) return min_align ? min_align : 1;
    uint32_t al = bytes;
    if (single_texel && texel) { uint32_t t = texel % 3 == 0 ? texel / 3 : texel; if (t && t < al) al = t; }
    return al;
}

// A buffer made for both uses (vka_mem.c seg_buffer: UNIFORM_TEXEL_BUFFER_BIT | STORAGE_TEXEL_BUFFER_BIT) must meet both limits whichever view it gets (VUIDs
// VkBufferViewCreateInfo-buffer-02750 and -02751): the least multiple of the uniform (u_bytes, u_single) and storage (s_bytes, s_single) alignments. Turnip and
// Qualcomm report the same for both, so this changes nothing there
static inline uint32_t vka_tbuf_align_both(uint32_t min_align, uint32_t u_bytes, int u_single, uint32_t s_bytes, int s_single, uint32_t texel, int on) {
    uint32_t a = vka_tbuf_align_rule(min_align, u_bytes, u_single, texel, on), b = vka_tbuf_align_rule(min_align, s_bytes, s_single, texel, on);
    uint32_t x = a, y = b;
    while (y) { uint32_t t = x % y; x = y; y = t; }
    return a / x * b;
}
