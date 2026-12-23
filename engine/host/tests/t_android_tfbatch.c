// the Android replay's shared passes for transform feedback captures, the part with no Vulkan in it (engine/gfx/vk_android/vka_tf_batch.h): which captures may share a pass.
// A small memory is run two ways over the same random captures and control buffer writes. One by one, as the game recorded them; and in batches, where the captures of a
// batch run in a random order (nothing orders them on the GPU) and the control buffers are written after them. The memories must match after every batch
#include "../../gfx/vk_android/vka_tf_batch.h"
#include <stdio.h>
#include <stdlib.h>

static int g_fail;
#define CHECK(c, ...) do { if (!(c)) { g_fail++; printf("FAIL %s:%d: ", __FILE__, __LINE__); printf(__VA_ARGS__); printf("\n"); } } while (0)
static uint64_t g_x = 88172645463325252ull;
static uint32_t rnd(uint32_t n) { g_x ^= g_x << 13; g_x ^= g_x >> 7; g_x ^= g_x << 17; return (uint32_t)(g_x >> 20) % n; }

typedef struct { tfb_rg out[4], in[6]; int no, ni; uint32_t salt; } cap;
static void run(uint8_t *m, const cap *c) {   // writes a mix of everything it reads
    uint32_t h = c->salt;
    for (int i = 0; i < c->ni; i++) for (uint64_t a = c->in[i].lo; a < c->in[i].hi; a++) h = (h ^ m[a]) * 16777619u;
    for (int i = 0; i < c->no; i++) for (uint64_t a = c->out[i].lo; a < c->out[i].hi; a++) { h = h * 1103515245u + 12345u; m[a] = (uint8_t)(h >> 16); }
}
enum { MEM = 65536, NPEND = 4096 };
static tfb B; static cap g_c[NPEND]; static int g_nc;
static uint8_t g_a[MEM], g_b[MEM];
static uint64_t g_joined, g_passes, g_why[TFB_NWHY];
static void flush(void) {
    for (int i = g_nc - 1; i > 0; i--) { int j = (int)rnd((uint32_t)i + 1); cap t = g_c[i]; g_c[i] = g_c[j]; g_c[j] = t; }
    for (int i = 0; i < g_nc; i++) run(g_b, &g_c[i]);
    for (int i = B.nctl - 1; i >= 0; i--) memcpy(g_b + B.ctl[i].addr, B.ctl[i].st, TFB_CTL);   // (in any order: none covers a part of another)
    g_passes += g_nc > 0; g_nc = 0; vka_tfb_reset(&B);
    CHECK(!memcmp(g_a, g_b, MEM), "after pass %llu the memories differ", (unsigned long long)g_passes);
}
static tfb_rg pick(uint32_t span, uint32_t len) { uint64_t lo = rnd(span - len) & ~3u; return (tfb_rg){lo, lo + 4 + (rnd(len) & ~3u)}; }
static void fuzz(int n, uint32_t span, uint32_t len, int seq) {   // seq: outputs follow each other, as a game's allocator hands them out
    uint64_t next = 0;
    for (uint32_t i = 0; i < MEM; i++) g_a[i] = g_b[i] = (uint8_t)rnd(256);
    for (int k = 0; k < n && !g_fail; k++) {
        cap c; c.no = 1 + (int)rnd(3); c.ni = (int)rnd(6); c.salt = rnd(1u << 30);
        for (int i = 0; i < c.no; i++) {
            c.out[i] = pick(span, len);
            if (seq) { uint64_t l = c.out[i].hi - c.out[i].lo; if (next + l > span) next = 0; c.out[i] = (tfb_rg){next, next + l}; next += l; }
        }
        for (int i = 0; i < c.ni; i++) c.in[i] = pick(seq ? MEM : span, len);
        int why = vka_tfb_why(&B, c.out, c.no, c.in, c.ni); g_why[why]++;
        if (why || g_nc == NPEND) flush(); else g_joined += g_nc > 0;
        run(g_a, &c);
        vka_tfb_add(&B, c.out, c.no, c.in, c.ni); g_c[g_nc++] = c;
        if (rnd(8)) {   // End writes a control buffer: mostly the same few
            uint32_t st[8]; for (int i = 0; i < 8; i++) st[i] = rnd(1u << 30);
            uint64_t at = rnd(4) ? span + 32 * rnd(4) : rnd(span) & ~3u; if (at + TFB_CTL > MEM) at = MEM - TFB_CTL;
            memcpy(g_a + at, st, TFB_CTL);
            if (!vka_tfb_ctl(&B, at, st)) { uint8_t keep[TFB_CTL]; memcpy(keep, g_a + at, TFB_CTL);   // the caller ends the pass, then writes it
                for (int i = g_nc - 1; i >= 0; i--) run(g_b, &g_c[i]);
                for (int i = 0; i < B.nctl; i++) memcpy(g_b + B.ctl[i].addr, B.ctl[i].st, TFB_CTL);
                g_nc = 0; vka_tfb_reset(&B); memcpy(g_b + at, keep, TFB_CTL); g_passes++;
                CHECK(!memcmp(g_a, g_b, MEM), "a control buffer that covers a part of another"); }
        }
    }
    flush();
}
static void rules(void) {
    tfb_rg o1 = {100, 200}, o2 = {200, 300}, i1 = {1000, 1100}, i2 = {1100, 1200}, x; uint32_t st[8] = {1}, s2[8] = {2};
    vka_tfb_reset(&B); CHECK(vka_tfb_why(&B, &o1, 1, &i1, 1) == TFB_OK, "an empty batch takes anything"); vka_tfb_add(&B, &o1, 1, &i1, 1);
    CHECK(vka_tfb_why(&B, &o2, 1, &i1, 1) == TFB_OK, "the next range, the same input");
    x = (tfb_rg){199, 201}; CHECK(vka_tfb_why(&B, &o2, 1, &x, 1) == TFB_READS_OUT, "reads an output"); CHECK(vka_tfb_why(&B, &x, 1, &i1, 1) == TFB_WRITES_OUT, "writes an output");
    x = (tfb_rg){1099, 1101}; CHECK(vka_tfb_why(&B, &x, 1, &i2, 1) == TFB_WRITES_IN, "writes an input");
    CHECK(vka_tfb_ctl(&B, 5000, st) && vka_tfb_ctl(&B, 5000, s2) && B.nctl == 1 && B.ctl[0].st[0] == 2, "the same control buffer again keeps the last value");
    CHECK(vka_tfb_ctl(&B, 5032, st) && B.nctl == 2, "the control buffer beside it"); CHECK(!vka_tfb_ctl(&B, 5016, st), "one that covers parts of others");
    x = (tfb_rg){5030, 5040}; CHECK(vka_tfb_why(&B, &o2, 1, &x, 1) == TFB_ON_CTL && vka_tfb_why(&B, &x, 1, &i1, 1) == TFB_ON_CTL, "meets a control buffer that waits");
    int full; tfb_rg far = {1u << 30, (1u << 30) + 64};   // ranges that touch nothing fill the lists: the batch says so before it writes past them
    vka_tfb_reset(&B); for (full = 0; full < TFB_NOUT + 8; full++) { tfb_rg o = {(uint64_t)full * 64, (uint64_t)full * 64 + 16}; if (vka_tfb_why(&B, &o, 1, &far, 1)) break; vka_tfb_add(&B, &o, 1, &far, 1); }
    CHECK(full == TFB_NOUT && vka_tfb_why(&B, &far, 1, &far, 0) == TFB_FULL, "outputs: full at %d", full);
    vka_tfb_reset(&B); for (full = 0; full < TFB_NIN + 8; full++) { tfb_rg in = {(uint64_t)full * 64, (uint64_t)full * 64 + 16}; if (vka_tfb_why(&B, &far, 0, &in, 1)) break; vka_tfb_add(&B, &far, 0, &in, 1); }
    CHECK(full == TFB_NIN, "inputs: full at %d", full);
    vka_tfb_reset(&B); for (full = 0; full < TFB_NCTL + 8; full++) if (!vka_tfb_ctl(&B, (uint64_t)full * 64, st)) break;
    CHECK(full == TFB_NCTL, "control buffers: full at %d", full);
    vka_tfb_reset(&B); for (int i = 0; i < 5000; i++) { tfb_rg o = {(uint64_t)i * 16, (uint64_t)i * 16 + 16}, in = {1u << 30, (1u << 30) + 64}; CHECK(!vka_tfb_why(&B, &o, 1, &in, 1), "ranges that follow each other never fill it"); vka_tfb_add(&B, &o, 1, &in, 1); }
    CHECK(B.out.n == 1 && B.in.n == 1, "they are one range");
    vka_tfb_reset(&B);
}
int main(int argc, char **argv) {
    int n = argc > 1 ? atoi(argv[1]) : 60000;
    rules();
    fuzz(n, 60000, 200, 0); fuzz(n, 4000, 300, 0); fuzz(n, 24000, 400, 1); fuzz(n / 4, 60000, 4, 1);
    printf("t_android_tfbatch: %s; %llu captures joined, %llu passes; ended by: reads an output %llu, writes one %llu, writes an input %llu, a control buffer %llu, full %llu\n", g_fail ? "FAILED" : "ok",
           (unsigned long long)g_joined, (unsigned long long)g_passes, (unsigned long long)g_why[1], (unsigned long long)g_why[2], (unsigned long long)g_why[3], (unsigned long long)g_why[4], (unsigned long long)g_why[5]);
    return g_fail != 0;
}
