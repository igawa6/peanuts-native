// Transform feedback captures that share one render pass (vka_tf.c, DM_VK_TF_BATCH), the part with no Vulkan in it (engine/host/tests/t_android_tfbatch.c).
// A capture's pass used to end at its EndTransformFeedback, so what it wrote was behind a barrier for everything after it. In a shared pass nothing orders one capture
// against another: a capture may join only when that cannot be seen, and the game's control buffers are written after the pass. So a batch keeps the ranges its captures
// write and read, and a new capture ends it first when it
// - reads what an earlier one writes, or writes what an earlier one writes or reads;
// - reads or writes a control buffer whose value waits for the pass end;
// - reads memory whose ranges are not known (the caller says so).
#ifndef VKA_TF_BATCH_H
#define VKA_TF_BATCH_H
#include <stdint.h>
#include <string.h>
typedef struct { uint64_t lo, hi; } tfb_rg;   // [lo, hi) in guest addresses
enum { TFB_NOUT = 1024, TFB_NIN = 4096, TFB_NCTL = 256, TFB_DIN = 48, TFB_CTL = 32 };   // TFB_DIN: the ranges one capture reads at most; TFB_CTL: a control buffer's bytes
enum { TFB_OK, TFB_READS_OUT, TFB_WRITES_OUT, TFB_WRITES_IN, TFB_ON_CTL, TFB_FULL, TFB_BLIND, TFB_NWHY };   // why a capture does not join
typedef struct { int n; tfb_rg hull; } tfb_set;
typedef struct {
    int n;   // captures in the batch
    tfb_set out, in, cs; tfb_rg outr[TFB_NOUT], inr[TFB_NIN], csr[TFB_NCTL];
    int nctl; struct { uint64_t addr; uint32_t st[8]; } ctl[TFB_NCTL];
} tfb;
static inline void vka_tfb_reset(tfb *b) { b->n = b->nctl = b->out.n = b->in.n = b->cs.n = 0; }
static inline int vka_tfb_hits(const tfb_set *s, const tfb_rg *r, tfb_rg q) {
    if (!s->n || q.lo >= q.hi || q.lo >= s->hull.hi || q.hi <= s->hull.lo) return 0;
    int hit = 0;
    for (int i = 0; i < s->n; i++) hit |= (r[i].lo < q.hi) & (q.lo < r[i].hi);
    return hit;
}
static inline void vka_tfb_put(tfb_set *s, tfb_rg *r, tfb_rg q) {   // the caller made sure of the room
    if (q.lo >= q.hi) return;
    if (!s->n) s->hull = q;
    if (q.lo < s->hull.lo) s->hull.lo = q.lo;
    if (q.hi > s->hull.hi) s->hull.hi = q.hi;
    for (int i = s->n - 1; i >= 0 && i >= s->n - 8; i--) if (r[i].lo <= q.hi && q.lo <= r[i].hi) {   // touches one of the last few (the next piece of the same buffer): one range
        if (q.lo < r[i].lo) r[i].lo = q.lo;
        if (q.hi > r[i].hi) r[i].hi = q.hi;
        return;
    }
    r[s->n++] = q;
}
// May the capture with these ranges join? TFB_OK, or why not
static inline int vka_tfb_why(const tfb *b, const tfb_rg *out, int nout, const tfb_rg *in, int nin) {
    if (b->out.n + nout > TFB_NOUT || b->in.n + nin > TFB_NIN) return TFB_FULL;
    for (int i = 0; i < nin; i++) { if (vka_tfb_hits(&b->out, b->outr, in[i])) return TFB_READS_OUT; if (vka_tfb_hits(&b->cs, b->csr, in[i])) return TFB_ON_CTL; }
    for (int i = 0; i < nout; i++) {
        if (vka_tfb_hits(&b->out, b->outr, out[i])) return TFB_WRITES_OUT;
        if (vka_tfb_hits(&b->in, b->inr, out[i])) return TFB_WRITES_IN;
        if (vka_tfb_hits(&b->cs, b->csr, out[i])) return TFB_ON_CTL;
    }
    return TFB_OK;
}
static inline void vka_tfb_add(tfb *b, const tfb_rg *out, int nout, const tfb_rg *in, int nin) {
    for (int i = 0; i < nout; i++) vka_tfb_put(&b->out, b->outr, out[i]);
    for (int i = 0; i < nin; i++) vka_tfb_put(&b->in, b->inr, in[i]);
    b->n++;
}
// The control buffer at addr gets st after the pass (a second value for the same buffer replaces the first: only a capture could have read it in between, and none may).
// 0: no room, or it covers a part of another one, whose order would count; the caller ends the pass and writes it itself
static inline int vka_tfb_ctl(tfb *b, uint64_t addr, const uint32_t st[8]) {
    for (int i = 0; i < b->nctl; i++) if (b->ctl[i].addr == addr) { memcpy(b->ctl[i].st, st, TFB_CTL); return 1; }
    tfb_rg q = {addr, addr + TFB_CTL};
    if (b->nctl == TFB_NCTL || q.hi < q.lo || vka_tfb_hits(&b->cs, b->csr, q)) return 0;
    vka_tfb_put(&b->cs, b->csr, q);
    b->ctl[b->nctl].addr = addr; memcpy(b->ctl[b->nctl++].st, st, TFB_CTL);
    return 1;
}
#endif
