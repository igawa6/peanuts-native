"""Evicting many images of the texture cache walks the texture registry once, not once for each image (GitHub issue #3845).

An image that goes has the texture IDs that name it written again (redirty_ids), which looks up every registered ID. DOOM Eternal registers 113,664 of them, and its dynamic resolution
leaves 300 to 700 dead images at each sweep: a walk for each, about half a millisecond, all in one frame. The sweep and the prune now find the IDs of all their images in one walk.

The eviction, the sweep and the prune of vka_tex.c and the registry walks of vka_tex_desc.c are compiled as they are, over the real registry, serial map, live list and limit rules
(vka_treg.h, vka_smap.h, vka_livemap.h, vka_texlimit.h), with stand-ins for Vulkan. An image is freed as soon as it goes, so a use after that is caught by the address sanitizer.
"""
from pathlib import Path
import os
import re
import shutil
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
VK = ROOT / 'engine/gfx/vk_android'


def function(src, name):
    """The definition of a function that starts in the first column."""
    m = re.search(r'^(?:static )?[A-Za-z_][\w ]*[ *]' + name + r'\([^;{]*\) \{.*\n', src, re.M)
    if m.group().count('{') == m.group().count('}'):
        return m.group()   # (all of it on one line)
    return src[m.start():src.index('\n}\n', m.start()) + 3]


def between(src, start, end):
    i = src.index(start)
    return src[i:src.index(end, i)]


PRELUDE = r'''
#include <stdatomic.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#define CHECK(c, ...) do { if (!(c)) { fprintf(stderr, "line %d: %s: ", __LINE__, #c); fprintf(stderr, __VA_ARGS__); fprintf(stderr, "\n"); exit(2); } } while (0)
#define VLOG(...) ((void)sizeof(printf(__VA_ARGS__)))
#define VRED VLOG
typedef struct { uint64_t serial; const void *pool; } tex_t;
typedef struct { int x; } view_t;
typedef struct { tex_t t; view_t v; uint8_t has_v, img; uint64_t pgen; } treg_ent;
typedef struct vka_img {
    uint64_t serial; const uint8_t *mem; struct { int format; } d; uint32_t w, h; uint64_t bytes;
    int refs, gpu_owned, cpu_dirty, is_video; uint8_t gl_ahb; uint64_t last_frame, wr_last, linger, pool_frame, last_fence; uint32_t wr_run; int holds, idl;
    struct vka_img *par, *mnext; uint32_t nkids, rw_pend, smap_n; int live_ix;
    int no;   // the test's own number for it
} vka_img;
#include "vka_treg.h"
#define VKA_SMAP_IM vka_img
#include "vka_smap.h"
#define VKA_LIVE_T vka_img
#include "vka_livemap.h"
#include "vka_texlimit.h"
#include "../nvn/nvn_hmap.h"

static uint64_t g_lookups;   // what a walk of the registry costs
static vksm g_smap; static smap_ent *map_get(uint64_t s) { g_lookups++; return vksm_get(&g_smap, s); }
static void map_del_im(vka_img *im) { vksm_del_im(&g_smap, im); }
static vka_img **g_live; static int g_nlive, g_livecap; static vkl_index g_lvx; static nvn_hmap g_tex_own;
static vka_img *live_first(const uint8_t *mem, int *k) { return vkl_first(g_live, g_nlive, &g_lvx, mem, k); }
static vka_img *live_next(const vka_img *im, const uint8_t *mem, int *k) { return vkl_next(g_live, g_nlive, &g_lvx, im, mem, k); }
static uint64_t g_frame = 1000, g_clock, g_img_bytes; static int g_prune_ms, g_gone[2000], g_ngone;   // g_gone: the images that went, in order
static uint64_t vka_frame(void) { return g_frame; }
static uint64_t vka_done(void) { return 1; }
static uint64_t now_ns(void) { return g_clock; }
static int dm_movie_playing(void) { return 0; }
static uint64_t vka_imem_zbytes(void) { return 0; }
static int nvn_pool_registration_live(const tex_t *t, uint64_t gen) { (void)t; (void)gen; return 1; }
static int tex_obj_holds(uintptr_t obj, uint64_t serial) { return *(const uint64_t *)obj == serial; }
static int env(const char *key, int def) { return !strcmp(key, "DM_VK_PRUNE_MS") ? g_prune_ms : def; }
#define VKA_ENV(key, def) env(key, def)
static uint64_t g_img_evict_n, g_img_evict_b, g_gpu_ev_n, g_gpu_ev_b, g_gpu_once_b, g_img_lim, g_prune_dry, g_img_ws; static int g_gpu_once_n, g_psi_shrink, g_img_pinned; static vktl_psi g_psi;
static vktl_cfg img_cfg(void) { return vktl_cfg_default(); }
static void img_limit_update(uint64_t f) { (void)f; }   // (each case sets g_img_lim)
static int gpu_once_guard(void) { return 1; }
static int gpu_allow(const vka_img *im, int guard) { (void)im; (void)guard; return 0; }
static void unref_locked(vka_img *im) {   // as the real one: out of the map and the live list; freed at once, as when the GPU is done with it
    if (--im->refs) return;
    map_del_im(im); vkl_del(g_live, &g_nlive, &g_lvx, im); g_img_bytes -= im->bytes; g_gone[g_ngone++] = im->no; g_clock += 1000000; free(im);
}
// No memory for the list of the images' IDs: 1 = from the start, 2 = when it has to grow
static int g_no_memory; static void *t_realloc(void *p, size_t n, const char *fn) { return !strcmp(fn, "vka_ids_collect") && (p ? g_no_memory : g_no_memory == 1) ? NULL : realloc(p, n); }
#define realloc(p, n) t_realloc(p, n, __func__)
'''
MAIN = r'''
#undef realloc
enum { NIMG = 1000, NID = 10000, MB = 1 << 20 };
static uint64_t g_objs[NIMG]; static uint8_t g_mem[NIMG]; static int g_nimg, g_nid; static int g_names[NID + 1], g_id[NID + 1];   // g_names[k]: the image ID g_id[k] names
static vka_img *image_at(const uint8_t *mem, int bytes_mb, uint64_t last) {
    vka_img *im = calloc(1, sizeof *im); im->no = g_nimg; im->serial = 100 + (uint64_t)g_nimg++; im->mem = mem; im->bytes = (uint64_t)bytes_mb * MB; im->refs = 1; im->last_frame = last;
    vkl_add(&g_live, &g_nlive, &g_livecap, &g_lvx, im); vksm_put(&g_smap, im->serial, im); g_img_bytes += im->bytes; return im;
}
static vka_img *image(int bytes_mb, uint64_t last) { return image_at(&g_mem[g_nimg], bytes_mb, last); }
static void name(int id, uint64_t serial) { treg_add(id)->t.serial = serial; }
static void names(void) {   // 10,000 IDs in pages registered out of order, with holes; the images take turns, and one ID in five names a texture that has no image
    for (int k = 0; k < NID; k++) {
        int page = (k / 200 * 7) % 50, id = 1000 + page * 1024 + k % 200, no = k % 5 ? (k * 31) % g_nimg : -1;
        name(id, no < 0 ? 5000000 + (uint64_t)k : 100 + (uint64_t)no); g_id[g_nid] = id; g_names[g_nid++] = no;
    }
    for (int k = 0; k < 256; k++) name(TREG_GPU + k, 100 + (uint64_t)(k % g_nimg));   // past the bindless table: never written
}
static int gone(int no) { for (int i = 0; i < g_ngone; i++) if (g_gone[i] == no) return 1; return 0; }
// Exactly the IDs of the images that went are written again, each once; walks: the most walks of the registry it may take
static void check_ids(int walks) {
    int want = 0; for (int k = 0; k < g_nid; k++) { int w = g_names[k] >= 0 && gone(g_names[k]); want += w; CHECK((g_tdflag && g_tdflag[g_id[k]]) == w, "ID %d names image %d", g_id[k], g_names[k]); }
    CHECK(g_ntd == want, "%d IDs written again, %d expected", g_ntd, want);
    CHECK(g_lookups <= (uint64_t)walks * NID, "%d images went with %llu lookups: %.0f walks of %d IDs", g_ngone, (unsigned long long)g_lookups, (double)g_lookups / NID, NID);
}
// Render targets of the GPU's: drawn over since at another size, their texture object gone, or not dead (in use, unused for 60 frames only, or over storage nothing else uses)
static void targets(int superseded, int orphaned, int live) {
    nvn_hm_init(&g_tex_own, 8); vka_img *now = image(4, g_frame);
    for (int i = 0; i < superseded + orphaned + live; i++) {
        int s = i < superseded, o = !s && i < superseded + orphaned;
        const uint8_t *mem = &g_mem[g_nimg]; if (s) mem = now->mem;
        vka_img *im = image_at(mem, 4, s || o || i % 3 == 0 ? 300 + (uint64_t)i : i % 3 == 1 ? g_frame - 60 : g_frame); im->gpu_owned = 1;
        g_objs[im->no] = o ? 0 : im->serial; nvn_hm_put(&g_tex_own, &im->serial, &g_objs[im->no]);
    }
}
int main(int argc, char **argv) {
    const char *c = argc > 1 ? argv[1] : "";
    if (!strcmp(c, "sweep") || !strcmp(c, "sweep_no_list") || !strcmp(c, "sweep_short_list")) {   // (with no memory to list the IDs none of them is lost)
        g_no_memory = !strcmp(c, "sweep_no_list") ? 1 : !strcmp(c, "sweep_short_list") ? 2 : 0;
        targets(300, 20, 100); names(); img_dead_sweep_locked(g_frame);
        CHECK(g_ngone == 320 && g_nlive == 101, "%d images went, %d live", g_ngone, g_nlive); check_ids(1);
        for (int i = 0; i < g_nlive; i++) CHECK(!g_live[i]->idl, "image %d", g_live[i]->no);
    } else if (!strcmp(c, "one")) {
        for (int i = 0; i < 50; i++) image(4, 1);
        names(); img_evict_locked(g_live[20]); CHECK(g_ngone == 1 && gone(20), "%d images went", g_ngone); check_ids(1);
    } else if (!strcmp(c, "prune")) {   // 1,600 MiB of images, the limit 1,024: down to 960, the images used longest ago first
        for (int i = 0; i < 400; i++) image(4, 500 + (uint64_t)(i * 7 % 400));
        names(); g_img_lim = 1024ull * MB; vka_tex_prune_locked();
        CHECK(g_ngone == 160 && g_img_bytes == 960ull * MB, "%d images went, %llu MiB left", g_ngone, (unsigned long long)(g_img_bytes / MB));
        for (int i = 0; i < g_ngone; i++) CHECK(g_gone[i] * 7 % 400 == i, "image %d went as number %d", g_gone[i], i);
        check_ids(1);
    } else if (!strcmp(c, "budget")) {   // a budget spreads the evictions over frames (each takes 1 ms here, the clock is read every 8): each prune writes only the IDs of its own
        for (int i = 0; i < 400; i++) image(4, 500 + (uint64_t)i);
        names(); g_img_lim = 1024ull * MB; g_prune_ms = 4;
        for (int f = 1; f <= 20; f++) { vka_tex_prune_locked(); CHECK(g_ngone == 8 * f, "%d images went in %d frames", g_ngone, f); check_ids(f); g_frame++; }
        vka_tex_prune_locked(); CHECK(g_ngone == 160, "%d images went", g_ngone); check_ids(20);
    } else if (!strcmp(c, "stays")) {   // images the prune kept, or passed over because one of them is most of the cache: later they go alone, with the IDs that name them then
        vka_img *big = image(700, 400); for (int i = 0; i < 100; i++) image(4, 500 + (uint64_t)i);
        names(); g_img_lim = 1024ull * MB; vka_tex_prune_locked();
        CHECK(g_ngone == 35 && !gone(big->no), "%d images went, the first %d", g_ngone, g_gone[0]); check_ids(1);
        vka_img *kept = g_live[g_nlive - 1]; int last = kept->no, moved = 0;
        for (int k = 0; k < g_nid; k++) {   // every second ID of the big one now names another texture, and the IDs of a third name one of the two
            if (g_names[k] == big->no && moved++ % 2) { g_names[k] = 60; name(g_id[k], 160); } else if (g_names[k] == 61) { g_names[k] = k % 2 ? big->no : last; name(g_id[k], g_names[k] + 100); }
        }
        CHECK(!gone(60) && !gone(61) && last != 60 && last != 61, "%d", last);
        img_evict_locked(big); img_evict_locked(kept); CHECK(g_ngone == 37, "%d images went", g_ngone); check_ids(3);
    } else { fprintf(stderr, "unknown case %s\n", c); return 1; }
    return 0;
}
'''


class EvictOneWalk(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cc = shutil.which('cc')
        if not cc:
            raise unittest.SkipTest('no C compiler')
        desc = (VK / 'vka_tex_desc.c').read_text(encoding='utf-8')
        tex = (VK / 'vka_tex.c').read_text(encoding='utf-8')
        cls.tmp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(cls.tmp.cleanup)
        src, cls.exe = Path(cls.tmp.name) / 't.c', Path(cls.tmp.name) / 't'
        src.write_text(''.join((
            PRELUDE,
            between(desc, 'static void dirty(', '// report the format actually bound'),
            function(desc, 'dirty'),
            function(tex, 'img_evict_locked'),
            between(tex, 'typedef struct { vka_img *im; uint64_t last; int gpu; } prune_ent;', '#include "vka_resscale.inc"'),
            function(tex, 'img_dead_sweep_locked'),
            MAIN)), encoding='utf-8')
        r = subprocess.run([cc, '-std=gnu11', '-O1', '-g', '-w', '-Werror=implicit-function-declaration', '-fsanitize=address,undefined', '-fno-sanitize-recover=all',
                            '-I', str(VK), str(src), '-o', str(cls.exe)], capture_output=True, text=True)
        if r.returncode:
            raise AssertionError(r.stderr)

    def case(self, name):
        r = subprocess.run([str(self.exe), name], capture_output=True, text=True, env={**os.environ, 'ASAN_OPTIONS': 'detect_leaks=0'})
        self.assertEqual(r.returncode, 0, r.stderr)

    def test_a_sweep_of_dead_images_walks_the_registry_once(self):
        self.case('sweep')

    def test_a_sweep_loses_no_id_without_memory_for_the_list(self):
        self.case('sweep_no_list')
        self.case('sweep_short_list')

    def test_an_image_evicted_alone(self):
        self.case('one')

    def test_a_prune_walks_the_registry_once_and_keeps_its_order(self):
        self.case('prune')

    def test_a_prune_with_a_budget_walks_once_a_frame(self):
        self.case('budget')

    def test_an_image_a_prune_left_goes_later_with_the_ids_it_has_then(self):
        self.case('stays')


if __name__ == '__main__':
    unittest.main()
