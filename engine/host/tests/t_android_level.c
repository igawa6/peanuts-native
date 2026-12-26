// Level bounds for a level child's views (engine/gfx/vk_android/vka_level.h; vka_tex_desc.c view_of and storage_subres and vka.h vka_img_lv): a child's views stop at
// its own declared level count on its parent's image, including level-0 mip prefixes and children at coarser levels; ordinary, soft and sparse images keep their
// own image levels. Also whether an image can be remade with storage use (vka_tex_desc.c storage_able / img_storage_upgrade / vka_tex_id_storage_pending):
// level children and their parents are refused. Positive and negative boundary cases of the shared arithmetic, with no image made.
#include <stdio.h>
#include "../../gfx/vk_android/vka_level.h"

static int fails;
#define CHECK(c, ...) do { if (!(c)) { fails++; printf("FAIL %s:%d: ", __FILE__, __LINE__); printf(__VA_ARGS__); printf("\n"); } } while (0)

int main(void) {
    // Ordinary image: levels, texture levels and view limit all its own.
    CHECK(vka_img_levels(0, 7, 0, 7) == 7, "ordinary image's level count changed");
    CHECK(vka_img_tex_levels(0, 0, 7, 0, 7) == 7, "ordinary image's texture level count changed");
    CHECK(vka_img_lmax(0, 0, 7, 7) == 7, "ordinary image's view limit changed");
    CHECK(vka_level_in(0, 7) && vka_level_in(6, 7) && !vka_level_in(7, 7) && !vka_level_in(8, 7), "ordinary image's level bound is off");
    CHECK(vka_level_clamp(0, 7, 7) == 7 && vka_level_clamp(1, 7, 7) == 6 && vka_level_clamp(6, 1, 7) == 1, "ordinary image's level clamp is off");
    CHECK(vka_level_clamp(0, UINT32_MAX, 7) == 7 && vka_level_clamp(1, UINT32_MAX, 7) == 6 && vka_level_clamp(6, UINT32_MAX, 7) == 1, "a maximum level count is not clamped to the levels left");

    // Soft or sparse image from base level 1 with 6 image levels: 7 texture levels, 6 image levels.
    CHECK(vka_img_levels(0, 6, 0, 6) == 6, "soft image's level count changed");
    CHECK(vka_img_tex_levels(0, 1, 6, 0, 6) == 7, "soft image's texture level count changed");
    CHECK(vka_img_lmax(0, 0, 7, 6) == 6, "soft image's view limit changed");

    // Level-0 mip prefix: a 6-level child over the first 6 levels of its 7-level parent's image.
    CHECK(vka_img_levels(1, 7, 0, 6) == 6, "level-0 child's level count is not its own");
    CHECK(vka_img_tex_levels(1, 0, 7, 0, 6) == 6, "level-0 child's texture levels are not its own");
    CHECK(vka_img_lmax(1, 0, 6, 7) == 6, "level-0 child's view limit reaches the parent's last level");
    CHECK(vka_level_in(0, 6) && vka_level_in(5, 6) && !vka_level_in(6, 6), "level-0 child's level bound is off");
    CHECK(vka_level_clamp(0, 6, 6) == 6 && vka_level_clamp(5, 4, 6) == 1 && vka_level_clamp(5, 1, 6) == 1, "level-0 child's level clamp is off");

    // Child starting at level 2 with 5 levels over a 9-level parent image: views may name parent levels 2..6, never 7.
    CHECK(vka_img_levels(1, 9, 2, 5) == 5, "level-2 child's level count is not its own");
    CHECK(vka_img_tex_levels(1, 0, 9, 2, 5) == 5, "level-2 child's texture levels are not its own");
    CHECK(vka_img_lmax(1, 2, 5, 9) == 7, "level-2 child's view limit is wrong");
    CHECK(vka_level_in(2, 7) && vka_level_in(6, 7) && !vka_level_in(7, 7), "level-2 child's level bound is off");
    CHECK(vka_level_clamp(2, 5, 7) == 5 && vka_level_clamp(5, 4, 7) == 2 && vka_level_clamp(6, 2, 7) == 1, "level-2 child's level clamp is off");

    // A declared level count of 0 counts as one level, as on an NVN texture that sets no levels.
    CHECK(vka_img_levels(1, 9, 2, 0) == 1 && vka_img_lmax(1, 2, 1, 9) == 3, "zero-level child is not bounded to one level");

    // Storage upgrade eligibility (vka_img_storage_able): the same predicate storage_pending uses, so a level child or parent with children does not end a pass
    // for a remake img_storage_upgrade refuses. Arguments: no_storage, rs, par, nkids, upgrade, color_aspect, own_feature, need_feature.
    CHECK(vka_img_storage_able(0, 0, 0, 0, 1, 1, 1, 0), "ordinary image with its own storage feature is not upgradeable");
    CHECK(vka_img_storage_able(0, 0, 0, 0, 1, 1, 0, 1), "image whose requested format has storage is not upgradeable");
    CHECK(!vka_img_storage_able(0, 0, 0, 0, 1, 1, 0, 0), "image without any storage feature is upgradeable");
    CHECK(!vka_img_storage_able(1, 0, 0, 0, 1, 1, 1, 1), "an image refused before is upgradeable");
    CHECK(!vka_img_storage_able(0, 1, 0, 0, 1, 1, 1, 1), "a scaled image is upgradeable");
    CHECK(!vka_img_storage_able(0, 0, 1, 0, 1, 1, 1, 1), "a level child is upgradeable");
    CHECK(!vka_img_storage_able(0, 0, 0, 1, 1, 1, 1, 1), "a level parent with children is upgradeable");
    CHECK(!vka_img_storage_able(0, 0, 0, 0, 0, 1, 1, 1), "storage upgrade disabled is still upgradeable");
    CHECK(!vka_img_storage_able(0, 0, 0, 0, 1, 0, 1, 1), "a non-colour aspect is upgradeable");
    printf("%s: %s\n", __FILE__, fails ? "FAILED" : "ok");
    return fails != 0;
}
