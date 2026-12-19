// The dual-screen screen finder (engine/peanuts/peanuts_dual_pick.h) replayed from "dual_trace:" lines: each "draw" line goes through pd_observe, each "frame" line runs
// pd_choose and checks its pick (active, main and sub serials, premul) and the frame's counters (npairs, n1440, extra_after, top_fx) against the line's own values.
// The device_* files were logged on a phone by a temporary trace switch in peanuts_dual.c (removed after); any other text on a line is ignored. latch=- takes the
// latch the previous frame of the same file left (hand-written scenes). A frame whose draw lines were cut (dropped= above 0) is replayed but not checked; a frame
// whose draw lines do not number draws= fails, and so does a file with no checked frame.
// Usage: t_pn_dual_pick <trace file>...; the exit status is the number of failed files
#include <stdint.h>
#include <stdio.h>
#include <string.h>

typedef enum { VK_FORMAT_R8G8B8A8_UNORM = 37, VK_FORMAT_R8G8B8A8_SRGB = 43 } VkFormat;
typedef struct vka_img {
    uint64_t serial;
    struct { uint32_t width, height; } d;   // the game's sizes
    uint32_t w, h;                          // the image's (DM_RES_SCALE)
    struct { VkFormat vk; } f;
} vka_img;
#include "../../peanuts/peanuts_dual_pick.h"

enum { MAXIMG = 512 };
static vka_img g_img[MAXIMG];
static int g_nimg;

static vka_img *img_of(uint64_t serial, uint32_t gw, uint32_t gh, uint32_t iw, uint32_t ih, int fmt) {
    vka_img *im = NULL;
    for (int i = 0; i < g_nimg; i++) if (g_img[i].serial == serial) { im = &g_img[i]; break; }
    if (!im) {
        if (g_nimg == MAXIMG) return NULL;
        im = &g_img[g_nimg++];
        im->serial = serial;
    }
    im->d.width = gw; im->d.height = gh; im->w = iw; im->h = ih;
    if (fmt >= 0) im->f.vk = (VkFormat)fmt;
    return im;
}

static unsigned long long sn(const vka_img *im) { return im ? (unsigned long long)im->serial : 0; }

// One trace file: returns the number of failed frames (-1: it could not be read or has no checked frame)
static int replay(const char *path, int *nframes) {
    FILE *fp = fopen(path, "r");
    if (!fp) { printf("FAIL %s: cannot open\n", path); return -1; }
    char line[1024];
    int ln = 0, fails = 0, ndraws = 0, nskip = 0;
    pd_rec rec; memset(&rec, 0, sizeof rec);
    pd_latch latch = {0};
    g_nimg = 0; memset(g_img, 0, sizeof g_img);
    *nframes = 0;
    while (fgets(line, sizeof line, fp)) {
        ln++;
        const char *p = strstr(line, "dual_trace: ");
        if (!p) continue;
        p += strlen("dual_trace: ");
        if (!strncmp(p, "draw ", 5)) {
            unsigned long long f, ds, ts; unsigned dgw, dgh, diw, dih, tgw, tgh, tiw, tih; int dfmt, tfmt, blend, src;
            if (sscanf(p, "draw f=%llu dst=%llu dg=%ux%u di=%ux%u dfmt=%d tex=%llu tg=%ux%u ti=%ux%u tfmt=%d blend=%d src=%d",
                       &f, &ds, &dgw, &dgh, &diw, &dih, &dfmt, &ts, &tgw, &tgh, &tiw, &tih, &tfmt, &blend, &src) != 15) {
                printf("FAIL %s:%d: bad draw line\n", path, ln); fails++; continue;
            }
            vka_img *dst = img_of(ds, dgw, dgh, diw, dih, -1);
            vka_img *tex = img_of(ts, tgw, tgh, tiw, tih, tfmt);
            if (!dst || !tex) { printf("FAIL %s:%d: more than %d images\n", path, ln, MAXIMG); fails++; continue; }
            ndraws++;
            pd_observe(&rec, dst, (VkFormat)dfmt, tex, blend, src);
        } else if (!strncmp(p, "frame ", 6)) {
            unsigned long long f, tk, lm = 0, lu = 0, ls = 0, mds, mui, sds, sui; char lat[64];
            int act, premul, npairs, n1440, extra, topfx, draws, dropped;
            if (sscanf(p, "frame f=%llu ticket=%llu latch=%63s active=%d main=%llu/%llu sub=%llu/%llu premul=%d npairs=%d n1440=%d extra_after=%d top_fx=%d draws=%d dropped=%d",
                       &f, &tk, lat, &act, &mds, &mui, &sds, &sui, &premul, &npairs, &n1440, &extra, &topfx, &draws, &dropped) != 15) {
                printf("FAIL %s:%d: bad frame line\n", path, ln); fails++; continue;
            }
            if (strcmp(lat, "-")) {
                if (sscanf(lat, "%llu,%llu,%llu", &lm, &lu, &ls) != 3) { printf("FAIL %s:%d: bad latch %s\n", path, ln, lat); fails++; continue; }
                latch.main_ds = lm; latch.main_ui = lu; latch.sub_ui = ls;
            }
            int nd = ndraws; ndraws = 0;
            int g_np = rec.npairs, g_n1440 = rec.n1440, g_extra = rec.extra_after, g_topfx = rec.top_fx;
            pd_pick pk;
            int a = pd_choose(&rec, &latch, &pk);
            memset(&rec, 0, sizeof rec);
            if (nd != draws) { printf("FAIL %s:%d frame %llu: %d draw lines, the frame line says draws=%d\n", path, ln, f, nd, draws); fails++; continue; }
            if (dropped > 0) { nskip++; continue; }
            (*nframes)++;
            int bad = a != act || sn(pk.main_ds) != mds || sn(pk.main_ui) != mui || sn(pk.sub_ds) != sds || sn(pk.sub_ui) != sui || (a && pk.premul != premul) ||
                      g_np != npairs || g_n1440 != n1440 || g_extra != extra || g_topfx != topfx;
            if (bad) {
                fails++;
                printf("FAIL %s:%d frame %llu: got active=%d main=%llu/%llu sub=%llu/%llu premul=%d npairs=%d n1440=%d extra_after=%d top_fx=%d\n"
                       "     want active=%d main=%llu/%llu sub=%llu/%llu premul=%d npairs=%d n1440=%d extra_after=%d top_fx=%d\n",
                       path, ln, f, a, sn(pk.main_ds), sn(pk.main_ui), sn(pk.sub_ds), sn(pk.sub_ui), pk.premul, g_np, g_n1440, g_extra, g_topfx,
                       act, mds, mui, sds, sui, premul, npairs, n1440, extra, topfx);
            }
        }
    }
    fclose(fp);
    if (ndraws) { printf("FAIL %s: %d draw lines after the last frame line\n", path, ndraws); fails++; }
    if (!*nframes) { printf("FAIL %s: no checked frame (%d not checked: draw lines cut)\n", path, nskip); return -1; }
    if (nskip) printf("note %s: %d frames not checked (draw lines cut)\n", path, nskip);
    return fails;
}

int main(int argc, char **argv) {
    if (argc < 2) { printf("usage: t_pn_dual_pick <trace file>...\n"); return 1; }
    int bad_files = 0;
    for (int i = 1; i < argc; i++) {
        int nf = 0, r = replay(argv[i], &nf);
        const char *name = strrchr(argv[i], '/') ? strrchr(argv[i], '/') + 1 : argv[i];
        if (r) bad_files++;
        if (r >= 0) printf("%s %s: %d frames\n", r ? "FAIL" : "PASS", name, nf);
    }
    return bad_files;
}
