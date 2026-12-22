"""A whole WriteTexels over storage the GPU drew into through another texture object (issue #2708): the drawn image is out of date and is uploaded from the storage.
vka_img_replaced (vka_tex.c) and gpb_tex_write_region (vka_tex_sync.c) as they are, without a Vulkan device; the takeover and the prepare are reduced to their rules."""
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

VK = Path(__file__).resolve().parents[2] / 'engine/gfx/vk_android'

PRELUDE = r'''
#include <assert.h>
#include <pthread.h>
#include <stdatomic.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include "nvn_tex.h"

enum { ST_ZERO = 0, ST_FILL = 1, ST_TRACK = 2 };
enum { NVN_TEXTURE_FLAGS_LINEAR = 8, NVN_TEXTURE_FLAGS_LINEAR_RENDER_TARGET = 16, T2D = 1, T2DARR = 3, RGBA8 = 0x25, SRGB8 = 0x38, SIZE = 64 };
#define VLOG(...) ((void)0)

typedef struct { uint8_t kind, bw, bh, bpb; } vka_fmt;
typedef struct vka_img {
    uint64_t serial; const uint8_t *mem; nvn_texdesc d; nvn_texlayout L; vka_fmt f;
    struct { int z; } m;
    uint32_t w, h, levels, layers;
    int refs, gpu_owned, cpu_dirty, track, mode, is_video, rsc, base, pdead, from_mem, wt, wb_pending;
    uint8_t gl_ahb, tf, tf_key, sb_ok; uint32_t nkids, rw_pend; uint64_t linger;
    const void *vpool, *rs;
    struct vka_img *par, *next;
    uint32_t *px;   // what the image holds
} vka_img;
typedef struct { uint64_t serial; uint8_t *mem; nvn_texdesc d; nvn_texlayout L; } tex_t;
typedef struct { int32_t xoffset, yoffset, zoffset, width, height, depth; } NVNcopyRegion;
typedef struct { uint64_t serial; vka_img *im; } smap_ent;

static pthread_mutex_t g_tmu = PTHREAD_MUTEX_INITIALIZER;
static smap_ent g_smap[16];
static vka_img *g_all;   // the live images
static uint64_t g_cpuw;  // the one texture whose storage the CPU wrote before it had an image
static smap_ent *map_get(uint64_t s) { for (int i = 0; i < 16; i++) if (g_smap[i].serial == s) return &g_smap[i]; return NULL; }
static void map_put(uint64_t s, vka_img *im) { smap_ent *e = map_get(s); if (!e) e = map_get(0); assert(e); *e = (smap_ent){s, im}; }
static vka_img *live_from(vka_img *o, const uint8_t *mem) { while (o && o->mem != mem) o = o->next; return o; }
static vka_img *live_first(const uint8_t *mem, int *k) { *k = 0; return live_from(g_all, mem); }
static vka_img *live_next(const vka_img *o, const uint8_t *mem, int *k) { (void)k; return live_from(o->next, mem); }
static int cpuw_take(uint64_t s, int add) { if (add) { g_cpuw = s; return 0; } int r = g_cpuw == s; if (r) g_cpuw = 0; return r; }
static void tf_mark_mode0(uint64_t s) { (void)s; }
static void tf_img_mode0(vka_img *im) { im->tf = 0; }
static void tf_img_untracked(vka_img *im) { im->tf = im->tf_key = 0; }
static int img_pool_dead(const vka_img *im) { return im->pdead; }
static void unref_locked(vka_img *im) { assert(im->refs > 1); im->refs--; }
vka_img *vka_img_replaced(const tex_t *t, const vka_img *own, unsigned level, unsigned layer0, const NVNcopyRegion *r);
'''

MAIN = r'''
static uint8_t g_mem[SIZE * SIZE * 4 * 2];
static tex_t texture(uint64_t serial, int format) {   // (linear bytes stand in for the block-linear ones: the storage's layout is not looked at here)
    tex_t t = {serial, g_mem, {T2D, format, 0, 0, SIZE, SIZE, 1, 1, 0, 0}, {SIZE * SIZE * 4, SIZE * SIZE * 4, 512, 1, 4, 3, 0}};
    return t;
}
static vka_img *image(const tex_t *t, int mode) {
    vka_img *im = calloc(1, sizeof *im);
    *im = (vka_img){.serial = t->serial, .mem = t->mem, .d = t->d, .L = t->L, .f = {0, 1, 1, 4}, .w = SIZE, .h = SIZE, .levels = 1, .layers = 1, .refs = 1, .mode = mode, .next = g_all};
    im->px = calloc(SIZE * SIZE, 4); g_all = im; map_put(t->serial, im);
    return im;
}
static vka_img *get(const tex_t *t) {   // vka_tex_get: the texture's image, a live one of the same storage and shape, or a new one filled from storage the CPU wrote
    smap_ent *e = map_get(t->serial); if (e) return e->im;
    int k; for (vka_img *o = live_first(t->mem, &k); o; o = live_next(o, t->mem, &k))
        if (o->d.width == t->d.width && o->d.height == t->d.height && o->d.format == t->d.format && (!img_pool_dead(o) || o->gpu_owned)) { o->refs++; o->pdead = 0; map_put(t->serial, o); return o; }
    int cw = cpuw_take(t->serial, 0); vka_img *im = image(t, cw ? ST_TRACK : ST_ZERO);
    if (cw) memcpy(im->px, t->mem, SIZE * SIZE * 4);
    return im;
}
static void draw(const tex_t *t, uint32_t c) { vka_img *im = get(t); for (int i = 0; i < SIZE * SIZE; i++) im->px[i] = c; im->gpu_owned = 1; }
static void prepare(void) {   // vka_tex_prepare: the whole uploads, then the region copies
    for (int i = 0; i < g_nredo; i++) {
        vka_img *im = g_redo[i]; if (!im || !im->cpu_dirty) continue;
        im->cpu_dirty = 0; if (im->gpu_owned || img_pool_dead(im)) continue;
        memcpy(im->px, im->mem, SIZE * SIZE * 4);
    }
    g_nredo = 0;
    for (int i = 0; i < g_nreg_writes; i++) {
        tex_region_write_t *w = &g_reg_writes[i]; vka_img *im = w->im; if (!im) continue;
        im->rw_pend--;
        if (!im->gpu_owned && !img_pool_dead(im)) for (uint32_t y = 0; y < w->h; y++) memcpy(im->px + (size_t)(w->y + (int)y) * SIZE + w->x, w->data + y * w->w * 4, w->w * 4);
        free(w->data); unref_locked(im);
    }
    g_nreg_writes = 0;
}
static void write_texels(const tex_t *t, int x, int y, int w, int h, uint32_t c) {   // nvn_texture.c: the storage, then the image
    uint32_t *src = malloc((size_t)w * h * 4); for (int i = 0; i < w * h; i++) src[i] = c;
    for (int j = 0; j < h; j++) memcpy(t->mem + ((size_t)(y + j) * SIZE + x) * 4, src + (size_t)j * w, (size_t)w * 4);
    NVNcopyRegion r = {x, y, 0, w, h, 1};
    gpb_tex_write_region(t, 0, 0, &r, (const uint8_t *)src, 0, 0); free(src);
}
static int holds(const vka_img *im, uint32_t c) { for (int i = 0; i < SIZE * SIZE; i++) if (im->px[i] != c) return 0; return 1; }
static void reset(void) {
    prepare(); while (g_all) { vka_img *n = g_all->next; free(g_all->px); free(g_all); g_all = n; }
    memset(g_smap, 0, sizeof g_smap); memset(g_mem, 0, sizeof g_mem); g_cpuw = 0;
}

int main(void) {
    tex_t a = texture(1, RGBA8), b = texture(2, RGBA8);
    // the game drew into the storage, then makes a texture there and fills it: it shows what was written
    draw(&a, 0xAAAAAAAA); write_texels(&b, 0, 0, SIZE, SIZE, 0xBBBBBBBB); prepare();
    assert(get(&b) == get(&a) && holds(get(&b), 0xBBBBBBBB) && !get(&b)->gpu_owned && !get(&b)->track);
    write_texels(&b, 4, 4, 2, 2, 0xCCCCCCCC); prepare();   // and further writes reach it
    assert(get(&b)->px[4 * SIZE + 4] == 0xCCCCCCCC && get(&b)->px[0] == 0xBBBBBBBB);
    draw(&a, 0xDDDDDDDD); prepare(); assert(holds(get(&b), 0xDDDDDDDD));   // a later draw is the GPU's again
    reset();
    // the draw after the write wins, also when the upload has not run yet
    draw(&a, 1); write_texels(&b, 0, 0, SIZE, SIZE, 2); draw(&a, 3); prepare(); assert(holds(get(&b), 3)); reset();
    // a region written before the draw is not copied over the new content
    get(&a); write_texels(&a, 0, 0, 8, 8, 5); draw(&a, 6); write_texels(&b, 0, 0, SIZE, SIZE, 7); prepare(); assert(holds(get(&b), 7) && get(&a)->refs == 2); reset();
    // an image of a finalized pool: not kept for its drawing, the new texture's image is filled from the storage
    { draw(&a, 1); vka_img *old = get(&a); old->pdead = 1; write_texels(&b, 0, 0, SIZE, SIZE, 2); prepare(); assert(get(&b) != old && holds(get(&b), 2)); } reset();
    // the drawn image has another format of the same size: it takes the bytes too, beside the written texture's own image
    { tex_t s = texture(3, SRGB8); draw(&s, 1); get(&b); write_texels(&b, 0, 0, SIZE, SIZE, 2); prepare(); assert(get(&s) != get(&b) && holds(get(&s), 2) && holds(get(&b), 2)); } reset();
    // a part of the texture: the rest is only in the drawn image, which is left as it is
    draw(&a, 1); write_texels(&b, 0, 0, SIZE, SIZE - 1, 2); prepare(); assert(holds(get(&a), 1) && get(&a)->gpu_owned); reset();
    // storage that is not the same bytes in the same places, and images whose content is not simply the storage's
    #define LEFT(set) do { draw(&a, 1); vka_img *o = get(&a); set; write_texels(&b, 0, 0, SIZE, SIZE, 2); prepare(); assert(o->gpu_owned && holds(o, 1)); reset(); } while (0)
    static vka_img other;
    LEFT(o->L.tileH = 2); LEFT(o->L.size *= 2); LEFT(o->d.flags = NVN_TEXTURE_FLAGS_LINEAR); LEFT(o->d.levels = 2); LEFT(o->d.depth = 2); LEFT(o->d.samples = 4);
    LEFT(o->d.target = T2DARR); LEFT(o->d.width /= 2); LEFT(o->f.kind = 3); LEFT(o->nkids = 1); LEFT(o->par = &other); LEFT(o->is_video = 1); LEFT(o->gl_ahb = 1); LEFT(o->wb_pending = 1);
    LEFT(o->vpool = g_mem); LEFT(o->rs = g_mem);
    // a written texture of several levels or layers: one write is not all of its storage
    #define PART(set) do { tex_t p = texture(4, RGBA8); set; draw(&a, 1); write_texels(&p, 0, 0, SIZE, SIZE, 2); prepare(); assert(get(&a)->gpu_owned && holds(get(&a), 1)); reset(); } while (0)
    PART(p.d.levels = 2); PART(p.d.depth = 2); PART(p.d.samples = 4);
    free(g_reg_writes); free(g_redo);
    return 0;
}
'''


class WriteReplacesDrawnImage(unittest.TestCase):
    def test_a_whole_write_replaces_what_the_gpu_drew(self) -> None:
        cc = shutil.which('cc')
        if not cc:
            self.skipTest('needs a C compiler')
        sync, tex = (VK / 'vka_tex_sync.c').read_text(encoding='utf-8'), (VK / 'vka_tex.c').read_text(encoding='utf-8')
        part = lambda s, a, b: s[s.index(a):s.index(b, s.index(a))]
        code = part(sync, 'static vka_img **g_redo;', '// Unreal grows a texture') + part(sync, 'static int reg_write_overlap(', 'void vka_tex_prepare(VkCommandBuffer cb, uint64_t fence) {')
        code += part(tex, 'vka_img *vka_img_replaced(', '// Texture follow (vka_texfollow.h): an image the GPU wrote')
        with tempfile.TemporaryDirectory() as tmp:
            src, out = Path(tmp) / 'replaces.c', Path(tmp) / 'replaces'
            src.write_text(PRELUDE + code + MAIN, encoding='utf-8')
            build = subprocess.run([cc, '-std=c11', '-O1', '-Wall', '-Wextra', '-Werror', '-Wno-unused-function', '-fsanitize=address,undefined', '-fno-sanitize-recover=all', '-pthread',
                                    '-I', str(VK.parent / 'nvn'), str(src), '-o', str(out)], capture_output=True, text=True)
            self.assertEqual(build.returncode, 0, build.stderr)
            run = subprocess.run([str(out)], capture_output=True, text=True)
            self.assertEqual(run.returncode, 0, run.stderr)


if __name__ == '__main__':
    unittest.main()
