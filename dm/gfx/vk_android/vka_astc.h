// BC1 / BC3 textures as ASTC 4x4 on a GPU that has ASTC but no BC (Mali): the guest's blocks are rewritten at upload, so the texture stays compressed on the GPU
// (8 bits a texel, against 32 as RGBA8). The encoder is DSR Native's (vka_astc.cpp). Used by vka_tex.c when V.bc_astc is set (DM_VK_BC_ASTC)
#ifndef VKA_ASTC_H
#define VKA_ASTC_H
#include <stdint.h>
#ifdef __cplusplus
extern "C" {
#endif
// Which conversion nvn_format takes: 0 none, 1 BC1 (RGB), 2 BC1 with punch-through alpha, 3 BC3. All give ASTC 4x4 (UNORM, or sRGB for the sRGB formats)
int vka_astc_kind(int nvn_format);
// bx x by blocks: src is the guest's blocks, rows of bx blocks tightly packed (8 bytes each for BC1, 16 for BC3); dst takes bx * by * 16 bytes, rows of bx blocks
void vka_astc_convert(int nvn_format, const uint8_t *src, uint8_t *dst, uint32_t bx, uint32_t by);
#ifdef __cplusplus
}
#endif
#endif
