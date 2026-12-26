// Level bounds for a level child's views (vka_tex.c level_child; vka_tex_desc.c view_of and storage_subres; vka_img_lv in vka.h) and whether an image can be remade
// with storage use (vka_tex_desc.c storage_able, img_storage_upgrade, vka_tex_id_storage_pending): a child's views stop at its own declared level count on its
// parent's image, and level children and their parents are never remade with storage use. Pure arithmetic, so engine/host/tests/t_android_level.c checks the same
// rules on the host.
#ifndef VKA_LEVEL_H
#define VKA_LEVEL_H
#include <stdint.h>

// Levels a texture may sample through the image: the child's own declared levels, else the image's levels.
static inline uint32_t vka_img_levels(int par, uint32_t levels, uint32_t lvk, uint32_t d_levels) {
    return par ? (d_levels ? d_levels : 1) : levels - lvk;
}
// Total texture levels a view's range is based on before base is applied: a child's declared levels, else base + image levels.
static inline uint32_t vka_img_tex_levels(int par, uint32_t base, uint32_t levels, uint32_t lvk, uint32_t d_levels) {
    return par ? (d_levels ? d_levels : 1) : base + levels - lvk;
}
// First image level a view cannot name: past the child's range on the parent's image, else the image's level count.
static inline uint32_t vka_img_lmax(int par, uint32_t lvk, uint32_t tex_levels, uint32_t img_levels) {
    return par ? lvk + tex_levels : img_levels;
}
static inline int vka_level_in(uint32_t l0, uint32_t lmax) { return l0 < lmax; }
// Clamp a view's level count at lmax (caller has checked vka_level_in(l0, lmax), so lmax - l0 cannot underflow and no sum can wrap).
static inline uint32_t vka_level_clamp(uint32_t l0, uint32_t nl, uint32_t lmax) { return nl > lmax - l0 ? lmax - l0 : nl; }
// Whether an image can be remade with storage use: enabled, colour, not refused or scaled, not a level child or a parent with children, and its own or requested
// format has the storage feature. Matches img_storage_upgrade's eligibility so vka_tex_id_storage_pending does not end a render pass for an image it refuses.
static inline int vka_img_storage_able(int no_storage, int rs, int par, int nkids, int upgrade, int color_aspect, int own_feature, int need_feature) {
    return !no_storage && !rs && !par && !nkids && upgrade && color_aspect && (own_feature || need_feature);
}
#endif
