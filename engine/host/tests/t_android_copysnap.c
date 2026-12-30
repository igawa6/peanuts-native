// t_android_copysnap: a buffer -> texture copy's source kept as it was at the game's submit (vka_copysnap.h), on real command records. What is kept (strides, layers, jumps and
// calls, a list run twice), what is left (a source the GPU still writes, also through what an earlier submission bound, an unknown writer, a wait, the limit), when it is freed; then a game that writes one staging block again
// right after each submit against a replay that comes later: every copy gets the bytes of its own submission.
#include "../../gfx/vk_android/vka_copysnap.h"
#include <assert.h>
#include <sched.h>
#include <signal.h>
#include <stdio.h>
#include <unistd.h>

uint64_t dm_guest_unmapped(uintptr_t a, size_t n) { (void)a; (void)n; return 0; }
int nvn_fmt_bpb(int f, int *bw, int *bh) { int bc = f == 0x48; if (bw) *bw = bc ? 4 : 1; if (bh) *bh = bc ? 4 : 1; return bc ? 16 : f == 0x25 ? 4 : 0; }   // BC3 sRGB, RGBA8
static int g_reads, g_unread;
static int rd(uint64_t a, uint64_t n, void *out) { if (g_unread) return 0; g_reads++; memcpy(out, (const void *)(uintptr_t)a, n); return 1; }

static uint8_t *rec(uint8_t *p, uint32_t op, const void *a, size_t n) { op_hdr h = {op, (uint32_t)((8 + n + 7) & ~(size_t)7)}; memcpy(p, &h, 8); if (n) memcpy(p + 8, a, n); return p + h.size; }
static uint8_t *copy(uint8_t *p, uint32_t op, const void *buf, const tex_t *t, int w, int h, int d) {
    p_copy_b2t c; memset(&c, 0, sizeof c); c.src = (uint64_t)(uintptr_t)buf; c.tex = t; c.r.width = w; c.r.height = h; c.r.depth = d; return rec(p, op, &c, sizeof c); }
static uint8_t *stride(uint8_t *p, int64_t s, int image) { p_copy_stride c; memset(&c, 0, sizeof c); c.stride = s; c.image = image; return rec(p, OP_COPY_STRIDE, &c, sizeof c); }
static uint8_t *end(uint8_t *p) { return rec(p, OP_END, NULL, 0); }
#define A(x) ((uint64_t)(uintptr_t)(x))
static _Alignas(8) uint8_t L[4096], L2[1024], L3[1024]; static uint8_t S[8192]; static tex_t bc3, rgba, odd;
static void fill(int v) { for (size_t i = 0; i < sizeof S; i++) S[i] = (uint8_t)(i * 7 + (size_t)v); }
static void walk(vka_cps *c, uint64_t fence, uint64_t done) { const uint8_t *h[] = {L}; vka_cps_walk(c, 77, h, 1, fence, done, rd); }
static void walk_q(vka_cps *c, uint64_t q, uint64_t fence, uint64_t done) { const uint8_t *h[] = {L}; vka_cps_walk(c, q, h, 1, fence, done, rd); }
static int same(const uint8_t *d, size_t at, size_t n, int v) { for (size_t i = 0; i < n; i++) if (d[i] != (uint8_t)((at + i) * 7 + (size_t)v)) return 0; return 1; }
static uint64_t len;
// The copy at record r gets n bytes, those the staging had with fill(v), from S + at / gets none
#define GOT(c, r, f, at, n, v) do { const uint8_t *d_ = vka_cps_get(c, (r) + 8, f, A(S + (at)), &len); assert(d_ && len == (n) && same(d_, at, n, v)); } while (0)
#define NONE(c, r, f, src) do { assert(!vka_cps_get(c, (r) + 8, f, src, &len) && !len); } while (0)
static void over(vka_cps *c) { vka_cps_prune(c, UINT64_MAX); assert(!c->subs && !c->bytes && !c->nw && !c->opaque); free(c->w); c->w = NULL; c->wcap = 0; }

static void kept(void) {   // the bytes of the submit, whatever is written after it; the lengths of the replay's own arithmetic
    vka_cps c = VKA_CPS_INIT; fill(1);
    uint8_t *a = L, *b = copy(a, OP_COPY_B2T, S, &bc3, 32, 32, 1), *s = copy(b, OP_COPY_B2T, S + 1024, &bc3, 1, 1, 1), *d = stride(s, 64, 0), *e = copy(d, OP_COPY_B2T, S + 2048, &rgba, 4, 4, 1);
    uint8_t *g = stride(e, 512, 1), *k = copy(g, OP_COPY_B2T, S + 3072, &rgba, 4, 4, 3); end(k);
    walk(&c, 1, 0); assert(c.n_kept == 4 && c.n_bytes == 1024 + 16 + (3 * 64 + 16) + (2 * 512 + 3 * 64 + 16)); fill(9);
    NONE(&c, a, 2, A(S)); NONE(&c, a, 0, A(S)); NONE(&c, L + 4000, 1, A(S));   // another submission, the inline replay (no fence), a record that is no copy
    GOT(&c, a, 1, 0, 1024, 1); GOT(&c, b, 1, 1024, 16, 1); GOT(&c, d, 1, 2048, 208, 1); NONE(&c, g, 1, A(S)); NONE(&c, g, 1, A(S + 3072));   // the last one asked for with another source; taken once
    fill(1); walk(&c, 2, 1); fill(9); GOT(&c, d, 2, 2048, 208, 1); GOT(&c, g, 2, 3072, 1232, 1);   // copies the replay left out before it
    assert(c.bytes == 1024 + 16 + 208 + 1232); vka_cps_prune(&c, 1); assert(c.subs); vka_cps_prune(&c, 2); assert(!c.subs && !c.bytes); over(&c);
}
static void lists(void) {   // a jump and a call are followed; an unknown format and a source that cannot be read are left
    vka_cps c = VKA_CPS_INIT; fill(2); uint64_t t1 = A(L), t2 = A(L2), t3 = A(L3);
    uint8_t *a = rec(L, OP_CALL, &t2, 8), *o; rec(a, OP_JUMP, &t3, 8); end(copy(L2, OP_COPY_B2T, S, &bc3, 8, 8, 1)); o = copy(L3, OP_COPY_B2T, S + 64, &bc3, 4, 4, 1); end(copy(o, OP_COPY_B2T, S, &odd, 4, 4, 1));
    walk(&c, 1, 0); assert(c.n_kept == 2 && c.n_len == 1); GOT(&c, L2, 1, 0, 64, 2); GOT(&c, L3, 1, 64, 16, 2); NONE(&c, o, 1, A(S));
    g_unread = 1; walk(&c, 2, 1); g_unread = 0; assert(c.n_kept == 2 && c.n_len == 4 && !c.subs && !c.bytes);
    // A list run twice, its source written by the GPU in between: the first run has the bytes, the second reads the memory
    struct { uint64_t s, d, n; } bb = {A(S + 4096), A(S), 16}; a = rec(L, OP_CALL, &t2, 8); a = rec(a, OP_COPY_B2B, &bb, 24); end(rec(a, OP_CALL, &t2, 8));
    walk(&c, 3, 2); GOT(&c, L2, 3, 0, 64, 2); NONE(&c, L2, 3, A(S)); assert(c.n_gpu == 1);
    end(rec(rec(L, OP_CALL, &t2, 8), OP_CALL, &t2, 8)); walk(&c, 4, 3); GOT(&c, L2, 4, 0, 64, 2); GOT(&c, L2, 4, 0, 64, 2); NONE(&c, L2, 4, A(S));   // (nothing in between: both)
    a = copy(L, OP_COPY_B2T, S, &bc3, 4, 4, 1); end(rec(a, OP_CALL, &t1, 8)); walk(&c, 5, 4); assert(!c.subs && c.opaque == 5); over(&c);   // calls deeper than the walk goes: nothing is kept
}
static void gpu(void) {   // what the GPU still writes is not read early, in the submission of the write and until it is done
    vka_cps c = VKA_CPS_INIT; fill(3); struct { uint64_t s, d, n; } bb = {A(S + 4096), A(S + 100), 50}; p_clear_buf cb = {A(S + 2048), 64, 0, 0}; uint64_t ub[3] = {0x100000, 8, 0};
    uint8_t *p = copy(L, OP_COPY_B2T, S, &bc3, 32, 32, 1); p = rec(p, OP_COPY_B2B, &bb, 24); p = copy(p, OP_COPY_B2T, S, &bc3, 32, 32, 1); p = copy(p, OP_COPY_B2T, S + 1024, &bc3, 32, 32, 1);
    p = rec(p, OP_CLEAR_BUF, &cb, sizeof cb); p = rec(p, OP_UPDATE_UB, ub, 24); p = copy(p, OP_COPY_T2B, S + 3072, &rgba, 8, 8, 1); end(p);
    walk(&c, 5, 4); assert(c.n_kept == 2 && c.n_gpu == 1 && c.nw == 4);   // before the write: kept; over it: left; beside it: kept
    end(copy(copy(copy(L, OP_COPY_B2T, S + 2100, &bc3, 4, 4, 1), OP_COPY_B2T, S + 3320, &bc3, 4, 4, 1), OP_COPY_B2T, S + 3328, &bc3, 4, 4, 1));
    walk(&c, 6, 4); assert(c.n_kept == 3 && c.n_gpu == 3); walk(&c, 7, 5); assert(c.n_kept == 6 && c.n_gpu == 3 && !c.nw);
    // The storage of a texture the GPU writes: a copy's destination (after the copy itself), a copy between textures, a clear, a render target, a depth target
    tex_t t = rgba; t.mem = S + 512; t.L.size = 256; p_copy_t2t tt; memset(&tt, 0, sizeof tt); tt.dst = &t; p_clear_tex ct; memset(&ct, 0, sizeof ct); ct.tex = &t;
    p_set_rt rt; memset(&rt, 0, sizeof rt); rt.n = 2; rt.color[1] = &t; p_set_rt rz; memset(&rz, 0, sizeof rz); rz.depth = &t; uint64_t f = 10;
    for (int i = 0; i < 5; i++, f += 2) {
        uint64_t k = c.n_kept + !i, u = c.n_gpu;
        switch (i) {
        case 0: p = copy(L, OP_COPY_B2T, S + 512, &t, 4, 4, 1); break;
        case 1: p = rec(L, OP_COPY_T2T, &tt, sizeof tt); break;
        case 2: p = rec(L, OP_CLEAR_TEX, &ct, sizeof ct); break;
        case 3: p = rec(L, OP_SET_RT, &rt, sizeof rt); break;
        default: p = rec(L, OP_SET_RT, &rz, sizeof rz); break;
        }
        end(copy(copy(p, OP_COPY_B2T, S + 760, &rgba, 4, 1, 1), OP_COPY_B2T, S + 768, &rgba, 4, 1, 1)); walk(&c, f, f - 1); assert(c.n_kept == k + 1 && c.n_gpu == u + 1 && c.nw == 1);
    }
    // A writer whose range the records do not say, and a wait: nothing after it is read early, nor in the next submission until it is done
    static const uint32_t U[] = {OP_DISPATCH, OP_TF_BIND, OP_TF_STATE, OP_BIND_SSBO, OP_BIND_IMG, OP_DLSS, OP_WAIT_EVENT, OP_WAIT_SYNC}; uint64_t z[32]; for (int i = 0; i < 32; i++) z[i] = 64;
    for (int i = 0; i < 8; i++, f += 3) {
        uint64_t k = c.n_kept; end(copy(rec(copy(L, OP_COPY_B2T, S, &bc3, 4, 4, 1), U[i], z, sizeof z), OP_COPY_B2T, S, &bc3, 4, 4, 1)); walk(&c, f, f - 1); assert(c.n_kept == k + 1);
        end(copy(L, OP_COPY_B2T, S, &bc3, 4, 4, 1)); walk(&c, f + 1, f - 1); assert(c.n_kept == k + 1); walk(&c, f + 2, f); assert(c.n_kept == k + 2 && c.n_opaque == 2 * (uint64_t)(i + 1));
    }
    p_bind_buf sb = {0, 0, A(S), 0}; end(copy(rec(L, OP_BIND_SSBO, &sb, sizeof sb), OP_COPY_B2T, S, &bc3, 4, 4, 1)); { uint64_t k = c.n_kept; walk(&c, f, f - 1); assert(c.n_kept == k + 1); }   // an empty binding is no writer
    for (uint64_t q = f + 1, i = 0; !c.opaque; q++) {   // more ranges than fit: nothing is known until it is done
        for (p = L; p + 64 < L + sizeof L; i++) { cb.addr = 0x100000 + i * 128; p = rec(p, OP_CLEAR_BUF, &cb, sizeof cb); }
        end(p); walk(&c, q, f); assert(i < VKA_CPS_NW + 200 && (c.opaque ? i > VKA_CPS_NW : c.nw == (int)i));
    }
    over(&c);
}
static void again(void) {   // what a queue has bound stays bound: a later submission that draws writes it, though it binds nothing
    static _Alignas(4096) uint8_t pages[3 * 4096]; enum { q1 = 1, q2 }; uint64_t draw[4] = {0}, k;
    tex_t t = rgba; t.mem = S + 512; t.L.size = 256; p_set_rt rt; memset(&rt, 0, sizeof rt); rt.n = 1; rt.color[0] = &t; p_set_rt no; memset(&no, 0, sizeof no); p_bind_buf sb = {4, 2, A(S + 512), 256}, off = {4, 2, 0, 0};
    for (int i = 0; i < 2; i++) {
        vka_cps c = VKA_CPS_INIT; fill(4); end(i ? rec(L, OP_BIND_SSBO, &sb, sizeof sb) : rec(L, OP_SET_RT, &rt, sizeof rt)); walk_q(&c, q1, 1, 0);
        end(copy(L, OP_COPY_B2T, S + 512, &rgba, 4, 4, 1)); walk_q(&c, q1, 2, 1); assert(c.n_kept == 1 && !c.nw);                                                        // no work before the copy: kept
        uint8_t *p = rec(L, OP_DRAW, draw, sizeof draw); end(copy(copy(p, OP_COPY_B2T, S + 512, &rgba, 4, 4, 1), OP_COPY_B2T, S, &rgba, 4, 4, 1));
        walk_q(&c, q2, 3, 2); assert(c.n_kept == 3 && !c.n_gpu);                                                                                                      // another queue has bound nothing
        walk_q(&c, q1, 4, 3); assert(c.n_kept == 4 && c.n_gpu == 1);                                                                                                  // the queue that did: only the copy beside it
        p = i ? rec(L, OP_BIND_SSBO, &off, sizeof off) : rec(L, OP_SET_RT, &no, sizeof no); p = rec(p, OP_DRAW, draw, sizeof draw); end(copy(p, OP_COPY_B2T, S + 512, &rgba, 4, 4, 1));
        k = c.n_kept; walk_q(&c, q1, 5, 4); assert(c.n_kept == k + 1); over(&c);                                                                                      // taken off again
    }
    vka_cps c = VKA_CPS_INIT; uint64_t u[3] = {A(pages + 4096 + 100), 8, 0}; uint8_t *p = L; for (int i = 0; i < 60; i++, u[0] += 64) p = rec(p, OP_UPDATE_UB, u, 24);   // small updates apart from each other: one page
    end(copy(copy(p, OP_COPY_B2T, pages, &rgba, 4, 4, 1), OP_COPY_B2T, pages + 4096, &rgba, 4, 4, 1)); walk(&c, 1, 0); assert(c.nw == 1 && c.n_kept == 1 && c.n_gpu == 1); over(&c);
    vka_cps m = VKA_CPS_INIT; end(copy(L, OP_COPY_B2T, S, &rgba, 4, 4, 1)); for (uint64_t i = 0; i <= VKA_CPS_NQ; i++) walk_q(&m, 10 + i, i + 1, i);   // one queue more than remembered: its first submission's copies are left
    assert(m.nq == VKA_CPS_NQ && m.n_kept == VKA_CPS_NQ && m.n_opaque == 1 && m.q[0].q == 10 + VKA_CPS_NQ); walk_q(&m, 10 + VKA_CPS_NQ, 20, 19); assert(m.n_kept == 1 + VKA_CPS_NQ); over(&m);
}
static void limit(void) {   // at the limit a copy reads the memory
    vka_cps c = VKA_CPS_INIT; enum { W = 4096 }; size_t n = (size_t)W * W * 4; uint8_t *big = calloc(1, n); assert(big);
    end(copy(copy(copy(L, OP_COPY_B2T, big, &rgba, W, W, 1), OP_COPY_B2T, big, &rgba, W, W, 1), OP_COPY_B2T, big, &rgba, W, W, 1));
    walk(&c, 1, 0); assert(c.n_kept == 2 && c.n_full == 1 && c.bytes == 2 * n); walk(&c, 2, 0); assert(c.n_full == 4); walk(&c, 3, 2); assert(c.n_kept == 4); over(&c); free(big);
}

enum { N = 20000, K = 8 };
static vka_cps g = VKA_CPS_INIT; static _Atomic uint64_t g_sub, g_done; static _Alignas(8) uint8_t g_l[K][256]; static _Atomic int g_bad;
static void *replay(void *x) {   // one submission after another, late
    (void)x;
    for (uint64_t f = 1; f <= N; f++) {
        while (g_sub < f) sched_yield();
        if (!(f & 7)) usleep(20);
        uint64_t n; const uint8_t *d = vka_cps_get(&g, g_l[f % K] + 8, f, A(S), &n);
        if (!d || n != 1024 || !same(d, 0, 1024, (int)(f & 255))) g_bad++;
        g_done = f;
    }
    return NULL;
}
static void race(void) {
    pthread_t t; assert(!pthread_create(&t, NULL, replay, NULL));
    for (uint64_t f = 1; f <= N; f++) {
        while (f > g_done + K - 1) sched_yield();   // the command memory comes round again only when it is free, as a game's does; the staging block does not wait
        fill((int)(f & 255)); end(copy(g_l[f % K], OP_COPY_B2T, S, &bc3, 32, 32, 1)); const uint8_t *h[] = {g_l[f % K]}; vka_cps_walk(&g, 1, h, 1, f, g_done, rd); g_sub = f;
    }
    pthread_join(t, NULL); assert(!g_bad && g.n_kept == N); over(&g);
}
int main(void) {
    alarm(120); bc3.d.format = 0x48; rgba.d.format = 0x25; odd.d.format = 0x7F;
    kept(); lists(); gpu(); again(); limit(); race(); printf("t_android_copysnap: OK (%d reads)\n", g_reads); return 0;
}
