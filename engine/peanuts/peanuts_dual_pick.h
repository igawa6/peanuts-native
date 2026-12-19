// The dual-screen screen finder (peanuts_dual.c): which render targets of a frame hold the two DS screens. Pure, so the host tests replay a frame's draws through it
// (engine/host/tests/t_pn_dual_pick.c): no Vulkan calls, no globals. The includer defines vka_img (serial, d.width, d.height, f.vk) and VkFormat.
// Sizes are the game's (d.width/d.height), not the image's: DM_RES_SCALE makes the images larger
#pragma once
#include <stddef.h>
#include <stdint.h>

typedef struct {   // one frame's draws (pd_observe), cleared after each pd_choose
    vka_img *ds_from_256;
    uint64_t comp_serial;
    vka_img *pending_ds;
    struct { vka_img *ds, *ui; } pair[2];
    int npairs;
    vka_img *rt1440[6];
    int n1440;
    int extra_after;
    int ui_blend_en, ui_src_rgb;
    vka_img *comp_img;
    int top_fx;
} pd_rec;

typedef struct { uint64_t main_ds, main_ui, sub_ui; } pd_latch;   // the serials picked in an earlier frame: kept across frames
typedef struct { vka_img *main_ds, *main_ui, *sub_ds, *sub_ui; int premul; } pd_pick;

static void pd_observe(pd_rec *r, vka_img *dst, VkFormat dst_fmt, vka_img *tex, int blend_en, int src_rgb) {
    if (!dst || !tex) return;
    uint32_t dst_w = dst->d.width, dst_h = dst->d.height;
    // A 256x192 -> 512x384 draw: the game draws both DS layers this way, RTOMain (120) last, so the last one is kept (Thor traces, dual_traces/device_*).
    if (dst_w == 512 && dst_h == 384 && dst_fmt == VK_FORMAT_R8G8B8A8_UNORM &&
        tex->d.width == 256 && tex->d.height == 192 && tex->f.vk == VK_FORMAT_R8G8B8A8_UNORM) {
        r->ds_from_256 = dst;
        return;
    }
    // Final 1920x1080 sRGB composite pass (e.g. serial 3141/3246)
    if (dst_w == 1920 && dst_h == 1080 && dst_fmt == VK_FORMAT_R8G8B8A8_SRGB) {
        if (r->comp_serial && r->comp_serial != dst->serial) {
            r->npairs = 0; r->n1440 = 0; r->pending_ds = NULL; r->extra_after = 0;
            r->top_fx = 0;
        }
        r->comp_serial = dst->serial;
        r->comp_img = dst;
        if (tex->d.width == 512 && tex->d.height == 384 && tex->f.vk == VK_FORMAT_R8G8B8A8_UNORM) {
            int repeat_ds = (r->npairs >= 1 && r->pair[0].ds == tex) ||
                            (r->npairs >= 2 && r->pair[1].ds == tex);
            if (repeat_ds) {
                // Encounter transition post-process pass (e.g. wavy ripple / zoom / white fade drawn over Top on 1920x1080).
                r->top_fx = 1;
            } else {
                r->pending_ds = tex;
            }
        } else if (tex->d.width == 1440 && tex->d.height == 1080 && tex->f.vk == VK_FORMAT_R8G8B8A8_UNORM) {
            if (r->n1440 < 6) r->rt1440[r->n1440++] = tex;
            if (r->pending_ds) {
                if (r->npairs < 2) {
                    r->pair[r->npairs].ds = r->pending_ds;
                    r->pair[r->npairs].ui = tex;
                    r->npairs++;
                    r->ui_blend_en = blend_en;
                    r->ui_src_rgb = src_rgb;
                } else {
                    r->extra_after++;
                }
                r->pending_ds = NULL;
            } else {
                if (blend_en) { r->ui_blend_en = blend_en; r->ui_src_rgb = src_rgb; }
            }
        } else if ((r->npairs >= 2 || r->n1440 >= 2) && (tex->d.width > 16 || tex->d.height > 16)) {
            // Count non-trivial overlay draws after the DS screen targets; small 1-5 draw badges (Autosave/Manual Save) stay in DUAL.
            r->extra_after++;
        } else if (tex->d.width > 16 || tex->d.height > 16) {
            r->pending_ds = NULL;
        }
    }
}

// 1: the frame shows both screens, their targets in *o (main_ui and sub_ui always set; main_ds, sub_ds may be NULL in the 3D-RTT mode); 0: passthrough
static int pd_choose(const pd_rec *r, pd_latch *l, pd_pick *o) {
    *o = (pd_pick){0};
    if (r->npairs == 2 && r->extra_after < 6 &&
        r->pair[0].ds && r->pair[0].ui && r->pair[1].ds && r->pair[1].ui &&
        r->pair[0].ds != r->pair[1].ds && r->pair[0].ui != r->pair[1].ui) {
        int mi = -1;
        if (l->main_ds) {
            if (r->pair[0].ds->serial == l->main_ds) mi = 0;
            else if (r->pair[1].ds->serial == l->main_ds) mi = 1;
        }
        if (mi < 0 && r->ds_from_256) {
            if (r->pair[0].ds == r->ds_from_256) mi = 0;
            else if (r->pair[1].ds == r->ds_from_256) mi = 1;
        }
        if (mi < 0) mi = r->pair[0].ds->serial < r->pair[1].ds->serial ? 0 : 1;
        int si = 1 - mi;
        l->main_ui = r->pair[mi].ui->serial;
        l->sub_ui  = r->pair[si].ui->serial;
        l->main_ds = r->pair[mi].ds->serial;
        o->main_ds = r->pair[mi].ds;
        o->main_ui = r->pair[mi].ui;
        o->sub_ds  = r->pair[si].ds;
        o->sub_ui  = r->pair[si].ui;
        // NVN_BLEND_FUNC_ONE = 2 (premultiplied), NVN_BLEND_FUNC_SRC_ALPHA = 5 (straight alpha).
        o->premul = r->ui_blend_en && r->ui_src_rgb == 2;
        return 1;
    }
    if (r->n1440 >= 2 && r->extra_after < 6) {
        // Battle / 3D-RTT mode: Top = (1440x1080 3D battle RT e.g. 65) + RTOMainUI (122), Bottom = RTOSubUI (124) (+ optional 512x384).
        vka_img *mui = NULL, *sui = NULL, *mbg = NULL, *sbg = NULL;
        for (int i = 0; i < r->n1440; i++) {
            vka_img *im = r->rt1440[i];
            if (l->main_ui && im->serial == l->main_ui) {
                mui = im;
                if (i > 0 && r->rt1440[i - 1]->serial != l->sub_ui && r->rt1440[i - 1] != im) mbg = r->rt1440[i - 1];
            } else if (l->sub_ui && im->serial == l->sub_ui) {
                sui = im;
                if (i > 0 && r->rt1440[i - 1]->serial != l->main_ui && r->rt1440[i - 1] != im && r->rt1440[i - 1] != mbg) sbg = r->rt1440[i - 1];
            }
        }
        if (!mui && !sui && !l->main_ui && !l->sub_ui) {
            if (r->npairs == 1 && r->n1440 == 2) {
                mui = r->pair[0].ui; mbg = r->pair[0].ds;
                sui = (r->rt1440[0] == mui) ? r->rt1440[1] : r->rt1440[0];
                l->main_ds = mbg->serial;
                l->main_ui = mui->serial;
                l->sub_ui  = sui->serial;
            } else if (r->n1440 == 3) {
                mbg = r->rt1440[0]; mui = r->rt1440[1]; sui = r->rt1440[2];
            }
        }
        if (!mbg && mui && sui) {
            for (int i = 0; i < r->n1440; i++) {
                vka_img *im = r->rt1440[i];
                if (im != mui && im != sui && im != sbg) { mbg = im; break; }
            }
        }
        if (mui && sui) {
            if (!mbg && r->npairs == 1 && r->pair[0].ui == mui) mbg = r->pair[0].ds;
            if (!sbg && r->npairs == 1 && r->pair[0].ui == sui) sbg = r->pair[0].ds;
            o->main_ds = mbg;
            o->main_ui = mui;
            o->sub_ds  = sbg;
            o->sub_ui  = sui;
            o->premul = r->ui_blend_en && r->ui_src_rgb == 2;
            return 1;
        }
    }
    return 0;
}
