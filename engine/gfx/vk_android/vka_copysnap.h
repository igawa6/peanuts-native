// The bytes a buffer -> texture copy reads, kept as they were when the game submitted the copy (DM_VK_COPY_SNAP, live, off by default).
//
// The Switch's GPU runs a submission's copies about as soon as nvnQueueSubmitCommands returns. The replay runs them later: its thread first records what came before (at a game's
// boot, tens of MB of first uploads), then the GPU gets them. A game that writes its next texture into the same staging block without waiting for a fence is safe on the Switch
// and loses the race here: BioShock Infinite copies the 36 pictures of its button prompts at boot, 34 of them came out as pieces of the textures loaded next. Metal's replay met
// the same in Catherine: Full Body (rendering.md, "A segment committed after a buffer -> texture copy").
//
// So the submission's lists are walked on the game's thread when it submits (vka_cps_walk), the source of each copy is read there, and the replay copies from those bytes.
//
// Only bytes the CPU has written by then can be read there. A copy is left to read the memory, as without the switch, when its source
// - is still to be written by the GPU, in this submission or in one that is not done yet: by a copy, a clear or an inline update, or as the storage of a texture that is a
//   copy's destination, cleared or a render target. A queue keeps its targets and storage buffers from one submission to the next, so those count again in each that has work;
// - may be, by something whose range the records do not say: a dispatch, a storage image, a storage buffer binding, transform feedback, DLSS;
// - comes after a wait for an event or a sync: what the wait is for may write it;
// - has a length the walk does not compute as the replay does (a stride an earlier submission of the queue set): the replay asks for its own length.
// Counter reports and event words are not followed (nothing copies those into a texture).
//
// Threads: the walk and vka_cps_prune on the game's thread, one submission at a time (the host's submit lock); vka_cps_get on the replay thread. A submission's bytes are freed
// once its fence is done, which is after its replay (vka_qsched.h: fences are signalled in order), so what vka_cps_get returned stays good while the submission is replayed.
// Tested by engine/host/tests/t_android_copysnap.c
#ifndef VKA_COPYSNAP_H
#define VKA_COPYSNAP_H
#include <pthread.h>
#include <stdint.h>
#include <stdlib.h>
#include <string.h>
#include "../nvn/nvn_obj.h"
#include "vka_cmdhandle.h"

enum { VKA_CPS_NW = 4096, VKA_CPS_DEPTH = 16 };         // GPU-written ranges remembered at most; nested CALLs followed
#define VKA_CPS_MAX ((size_t)128 << 20)                 // bytes kept at once, all submissions: past it a copy reads the memory

typedef struct { const void *rec; uint64_t src, len; size_t off; } vka_cps_ent;   // rec: the copy's payload in the command list; len 0: not kept
typedef struct vka_cps_sub { struct vka_cps_sub *next; uint64_t fence; vka_cps_ent *e; int n, cap, at, kept, bad; uint8_t *d; size_t size, room; } vka_cps_sub;   // e: every copy of the submission, in replay order
typedef struct { uint64_t lo, hi, fence; } vka_cps_wr;
enum { VKA_CPS_NQ = 8, VKA_CPS_STAGES = 6, VKA_CPS_SSBOS = 16, VKA_CPS_NB = 9 + VKA_CPS_STAGES * VKA_CPS_SSBOS };
typedef struct { uint64_t q, last, fence; struct { uint64_t a, n; } b[VKA_CPS_NB]; } vka_cps_q;   // what a queue has bound that draws write: 8 colour targets, depth, storage buffers; last: its last submission; fence: the one they were last counted for
typedef struct {
    pthread_mutex_t mu; vka_cps_sub *subs; size_t bytes;                  // under mu: the submissions with kept bytes, their sum
    vka_cps_wr *w; int nw, wcap;                                          // the game's thread: ranges the GPU writes, and the submission that does
    vka_cps_q q[VKA_CPS_NQ]; int nq;                                      // the game's thread too
    uint64_t opaque;                                                      // the last submission whose writes are not known
    _Atomic uint64_t n_kept, n_bytes, n_gpu, n_opaque, n_full, n_len;     // copies kept, their bytes; left: a known GPU write, an unknown one, the limit, no length or not readable
} vka_cps;
#define VKA_CPS_INIT { .mu = PTHREAD_MUTEX_INITIALIZER }
typedef int (*vka_cps_read)(uint64_t addr, uint64_t n, void *out);        // guest bytes as the CPU sees them (1 = read): vka_cpu_read_gpu

static inline void vka_cps_free(vka_cps_sub *s) { free(s->e); free(s->d); free(s); }
// The submissions the GPU is done with (their fence is at most done): their bytes freed, their writes forgotten
static inline void vka_cps_prune(vka_cps *c, uint64_t done) {
    pthread_mutex_lock(&c->mu);
    for (vka_cps_sub **p = &c->subs; *p;) {
        vka_cps_sub *s = *p;
        if (s->fence > done) { p = &s->next; continue; }
        *p = s->next; c->bytes -= s->size; vka_cps_free(s);
    }
    pthread_mutex_unlock(&c->mu);
    int k = 0; for (int i = 0; i < c->nw; i++) if (c->w[i].fence > done) c->w[k++] = c->w[i];
    c->nw = k; if (c->opaque <= done) c->opaque = 0;
}
static inline void vka_cps_wrote(vka_cps *c, uint64_t lo, uint64_t n, uint64_t fence) {
    if (!n || c->opaque == fence) return;
    for (int i = c->nw - 1; i >= 0; i--) {   // written before (a texture's levels, a target of every frame), or a run of writes back to back
        if (c->w[i].lo <= lo && lo + n <= c->w[i].hi) { c->w[i].fence = fence; return; }
        if (c->w[i].hi == lo && c->w[i].fence == fence) { c->w[i].hi = lo + n; return; }
    }
    if (c->nw == c->wcap) {
        int k = c->wcap ? 2 * c->wcap : 64; vka_cps_wr *w = k <= VKA_CPS_NW ? realloc(c->w, (size_t)k * sizeof *w) : NULL;
        if (!w) { c->opaque = fence; return; }
        c->w = w; c->wcap = k;
    }
    c->w[c->nw++] = (vka_cps_wr){lo, lo + n, fence};
}
static inline void vka_cps_tex(vka_cps *c, const tex_t *t, uint64_t fence) { if (t && t->mem) vka_cps_wrote(c, (uint64_t)(uintptr_t)t->mem, t->L.size, fence); }   // the storage of a texture the GPU writes
static inline int vka_cps_gpu_writes(const vka_cps *c, uint64_t lo, uint64_t n) {
    for (int i = 0; i < c->nw; i++) if (c->w[i].lo < lo + n && lo < c->w[i].hi) return 1;
    return 0;
}
// The bytes of a buffer <-> texture copy in its buffer, as vka_exec.c copy_bt computes them. 0: not known
static inline uint64_t vka_cps_span(const p_copy_b2t *o, int64_t row_stride, int64_t img_stride) {
    int bw = 1, bh = 1, bpb = o->tex ? nvn_fmt_bpb(o->tex->d.format, &bw, &bh) : 0;
    if (bpb <= 0 || bw <= 0 || bh <= 0 || o->r.width <= 0 || o->r.height <= 0 || row_stride < 0 || img_stride < 0) return 0;
    uint64_t wb = (uint64_t)((o->r.width + bw - 1) / bw) * (uint64_t)bpb, rows = (uint64_t)((o->r.height + bh - 1) / bh), nz = o->r.depth > 0 ? (uint64_t)o->r.depth : 1;
    uint64_t row = row_stride ? (uint64_t)row_stride : wb, img = img_stride ? (uint64_t)img_stride : row * rows;
    return img * (nz - 1) + row * (rows - 1) + wb;
}
// One copy of the submission s: an entry of its own, kept or not, so a list the submission runs twice finds the bytes of each run
static inline void vka_cps_keep(vka_cps *c, vka_cps_sub *s, const void *rec, uint64_t src, uint64_t n, vka_cps_read rd) {
    if (s->n == s->cap) { int k = s->cap ? 2 * s->cap : 64; vka_cps_ent *e = realloc(s->e, (size_t)k * sizeof *e); if (!e) { s->bad = 1; return; } s->e = e; s->cap = k; }
    vka_cps_ent *e = &s->e[s->n++]; *e = (vka_cps_ent){rec, src, 0, s->size};
    if (!n) { c->n_len++; return; }
    if (c->opaque) { c->n_opaque++; return; }
    if (vka_cps_gpu_writes(c, src, n)) { c->n_gpu++; return; }
    if (n > VKA_CPS_MAX || c->bytes + s->size + n > VKA_CPS_MAX) { c->n_full++; return; }   // (bytes: only this thread changes it)
    if (s->size + n > s->room) { size_t k = s->room ? s->room : 65536; while (k < s->size + n) k *= 2; uint8_t *d = realloc(s->d, k); if (!d) { c->n_full++; return; } s->d = d; s->room = k; }
    if (!rd(src, n, s->d + s->size)) { c->n_len++; return; }
    e->len = n; s->size += n; s->kept++; c->n_kept++; c->n_bytes += n;
}
typedef struct { vka_cps *c; vka_cps_sub *s; vka_cps_read rd; int64_t row, img; vka_cps_q *q; } vka_cps_w;
static inline void vka_cps_bind(vka_cps_w *w, int i, uint64_t a, uint64_t n) { w->q->b[i].a = a; w->q->b[i].n = n; }
static inline void vka_cps_target(vka_cps_w *w, int i, const tex_t *t) { int m = t && t->mem; vka_cps_bind(w, i, m ? (uint64_t)(uintptr_t)t->mem : 0, m ? t->L.size : 0); vka_cps_tex(w->c, t, w->s->fence); }
// Work, or anything else the walk does not know, in a submission: what the queue still has bound from the ones before may be written by it (once a submission)
static inline void vka_cps_again(vka_cps_w *w) {
    if (w->q->fence == w->s->fence) return;
    w->q->fence = w->s->fence;
    for (int i = 0; i < VKA_CPS_NB; i++) vka_cps_wrote(w->c, w->q->b[i].a, w->q->b[i].n, w->s->fence);
}
static inline void vka_cps_list(vka_cps_w *w, const uint8_t *p, int depth) {   // the lists walked as the replay walks them (jumps, calls), as vka_worker.c fence_syncs does
    vka_cps *c = w->c; uint64_t f = w->s->fence;
    for (;;) {
        op_hdr h; memcpy(&h, p, sizeof h); const void *a = p + 8; uint64_t v[3];
        switch (h.op) {
        case OP_END: return;
        case OP_JUMP: memcpy(&p, a, 8); if (vka_cmd_bad(p)) return; continue;
        case OP_CALL: memcpy(v, a, 8); if (vka_cmd_bad((const void *)(uintptr_t)v[0])) break;
            if (depth < VKA_CPS_DEPTH) vka_cps_list(w, (const uint8_t *)(uintptr_t)v[0], depth + 1); else { c->opaque = f; w->s->bad = 1; } break;
        case OP_COPY_STRIDE: { p_copy_stride t; memcpy(&t, a, sizeof t); if (t.image) w->img = t.stride; else w->row = t.stride; break; }
        case OP_COPY_B2T: { p_copy_b2t t; memcpy(&t, a, sizeof t); vka_cps_keep(c, w->s, a, t.src, vka_cps_span(&t, w->row, w->img), w->rd); vka_cps_tex(c, t.tex, f); break; }
        case OP_COPY_T2B: { p_copy_b2t t; memcpy(&t, a, sizeof t); uint64_t n = vka_cps_span(&t, w->row, w->img); if (n) vka_cps_wrote(c, t.src, n, f); else c->opaque = f; break; }
        case OP_COPY_T2T: { p_copy_t2t t; memcpy(&t, a, sizeof t); vka_cps_tex(c, t.dst, f); break; }
        case OP_COPY_B2B: memcpy(v, a, 24); vka_cps_wrote(c, v[1], v[2], f); break;                                              // src, dst, n
        case OP_UPDATE_UB: memcpy(v, a, 16);                                                                                     // dst, n, the bytes; in whole 4 KiB pages: a game can make thousands of small ones a frame
            if (v[1]) { uint64_t lo = v[0] & ~(uint64_t)4095; vka_cps_wrote(c, lo, ((v[0] + v[1] + 4095) & ~(uint64_t)4095) - lo, f); } break;
        case OP_CLEAR_BUF: { p_clear_buf t; memcpy(&t, a, sizeof t); vka_cps_wrote(c, t.addr, t.size, f); break; }
        case OP_CLEAR_TEX: { p_clear_tex t; memcpy(&t, a, sizeof t); vka_cps_tex(c, t.tex, f); break; }
        case OP_SET_RT: { p_set_rt t; memcpy(&t, a, sizeof t); for (int i = 0; i < 8; i++) vka_cps_target(w, i, i < t.n ? t.color[i] : NULL); vka_cps_target(w, 8, t.depth); break; }
        case OP_BIND_SSBO: { p_bind_buf t; memcpy(&t, a, sizeof t); if (t.size) c->opaque = f;
            if (t.stage >= 0 && t.stage < VKA_CPS_STAGES && t.index >= 0 && t.index < VKA_CPS_SSBOS) vka_cps_bind(w, 9 + t.stage * VKA_CPS_SSBOS + t.index, t.addr, t.size);
            break; }
        case OP_TF_BIND: { p_tf_bind t; memcpy(&t, a, sizeof t); if (t.size) c->opaque = f; break; }
        case OP_DISPATCH: case OP_TF_STATE: case OP_BIND_IMG: case OP_DLSS: case OP_WAIT_EVENT: case OP_WAIT_SYNC: c->opaque = f; break;
        default: vka_cps_again(w); break;
        }
        if (h.size < 8) return;
        p += h.size;
    }
}
// A submission of the game: the sources of its copies read now. fence: the one reserved for it, done: the last one the GPU has reached. Called for every submission while the
// switch is on, with or without copies: what the GPU writes in one decides about the next. q: the queue it goes to (its serial)
static inline void vka_cps_walk(vka_cps *c, uint64_t q, const uint8_t *const *h, int n, uint64_t fence, uint64_t done, vka_cps_read rd) {
    vka_cps_prune(c, done);
    int qi = 0; while (qi < c->nq && c->q[qi].q != q) qi++;
    if (qi == c->nq) {
        if (c->nq < VKA_CPS_NQ) c->nq++;
        else { qi = 0; for (int i = 1; i < VKA_CPS_NQ; i++) if (c->q[i].last < c->q[qi].last) qi = i; c->opaque = fence; }   // the one not used for longest goes; a queue that went before may have things bound
        memset(&c->q[qi], 0, sizeof c->q[qi]); c->q[qi].q = q;
    }
    c->q[qi].last = fence;
    vka_cps_sub *s = calloc(1, sizeof *s); if (!s) { c->opaque = fence; return; }
    s->fence = fence; vka_cps_w w = {.c = c, .s = s, .rd = rd, .q = &c->q[qi]};
    for (int i = 0; i < n; i++) vka_cps_list(&w, h[i], 0);
    if (!s->kept || s->bad) { vka_cps_free(s); return; }
    pthread_mutex_lock(&c->mu); s->next = c->subs; c->subs = s; c->bytes += s->size; pthread_mutex_unlock(&c->mu);
}
// The replay reached the copy at rec of the submission with that fence: the bytes kept for it and how many (*len), from src on. NULL: none, the copy reads the memory.
// Called for each copy, in the order of the replay, before anything can leave it out: the submission's entries are taken in that order
static inline const uint8_t *vka_cps_get(vka_cps *c, const void *rec, uint64_t fence, uint64_t src, uint64_t *len) {
    *len = 0; if (!fence) return NULL;
    pthread_mutex_lock(&c->mu); vka_cps_sub *s = c->subs; while (s && s->fence != fence) s = s->next; pthread_mutex_unlock(&c->mu);
    if (!s) return NULL;
    for (int i = s->at; i < s->n; i++) {
        if (s->e[i].rec != rec) continue;
        s->at = i + 1;
        if (!s->e[i].len || s->e[i].src != src) return NULL;
        *len = s->e[i].len; return s->d + s->e[i].off;
    }
    return NULL;
}
#endif
