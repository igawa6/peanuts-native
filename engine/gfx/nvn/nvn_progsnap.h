// A program as nvnCommandBufferBindProgram saw it, copied into the BindProgram record (nvn_record.c), with the stage keys nvnProgramSetShaders made. NVN reads a program
// object only when it is bound: the game may finalize it, free it and reuse its memory as soon as the bind is recorded. The Vulkan replay runs on its own thread up
// to a frame behind the game, and it read the program object itself at its BindProgram record: Assassin's Creed Brotherhood finalized programs during play and its
// heap reused their memory before the replay got there, so the replay read a nonsense stage list (a NULL control section, then one at 0x4000000003) and crashed
// hashing it (keys_hash). The record now holds its own copy, as records with textures do (nvn_record.c tex_snap). Free of locks, so engine/host/tests/t_nvn_progsnap.c can check it.
// The record's copy is compact (PROG_REC_MAGIC): the program's header and only the stages it has, then the keys of those stages. A whole prog_snap_t made the record
// 192 bytes where it had been 24, and Unreal 4.18 records its pipeline states into command memory sized for the hardware's commands: DRAGON QUEST XI S ran out of it
// and stopped on its own assertion "PSO CommandMemory OOM Event" (NVNPipeline.cpp). A queue expands the copy into its own prog_snap_t when it binds it (nvn_prog_own)
#pragma once
#include "nvn_obj.h"

#define PROG_MAGIC MAGIC('P', 'R', 'O', 'G')        // nvnProgramInitialize
#define PROG_SNAP_MAGIC MAGIC('P', 'R', 'G', 'S')   // a queue's own copy (nvn_prog_own)
#define PROG_REC_MAGIC MAGIC('P', 'R', 'G', 'R')    // a BindProgram record's compact copy (nvn_prog_snap)
typedef struct { prog_t p; uint8_t key[6][8]; uint8_t ok; } prog_snap_t;   // ok: bit i = key[i] was made at SetShaders
// A record's compact copy of a program with n stages: the prog_t up to its n stages (serial comes before them, nvn_obj.h), then ok in an 8-byte slot, then n keys
#define PROG_REC_HDR 16u
static inline unsigned nvn_prog_rec_stages(const prog_t *p) { return p->nstage < 6 ? p->nstage : 6; }
static inline size_t nvn_prog_rec_size(unsigned n) { return PROG_REC_HDR + 16u * n + 8u + 8u * n; }
static inline uint8_t *nvn_prog_rec_ok(const prog_t *r) { return (uint8_t *)r + PROG_REC_HDR + 16u * r->nstage; }
static inline uint8_t *nvn_prog_rec_key(const prog_t *r, unsigned st) { return nvn_prog_rec_ok(r) + 8u + 8u * st; }

// The bytes a record needs after its p_bind_program for p's copy: none when p is not an initialized program (the record then names p itself)
static inline size_t nvn_prog_snap_size(const prog_t *p) { return p && p->magic == PROG_MAGIC ? nvn_prog_rec_size(nvn_prog_rec_stages(p)) : 0; }
// What the record binds: the compact copy at dst (nvn_prog_snap_size(p) bytes, 8-aligned) of the game's program p with the keys made at SetShaders (key may be NULL
// with ok 0: none made), or p itself when p is not an initialized program at record time (the replay checks it again: nvn_prog_is_program)
static inline const prog_t *nvn_prog_snap(void *dst, const prog_t *p, const uint8_t (*key)[8], uint8_t ok) {
    if (!p || p->magic != PROG_MAGIC) return p;
    unsigned n = nvn_prog_rec_stages(p); prog_t *r = (prog_t *)dst;
    memcpy(r, p, PROG_REC_HDR + 16u * n); r->magic = PROG_REC_MAGIC; r->nstage = n;
    uint8_t *o = nvn_prog_rec_ok(r); memset(o, 0, 8u + 8u * n);
    if (key) { o[0] = (uint8_t)(ok & ((1u << n) - 1)); memcpy(o + 8, key, 8u * n); }
    return r;
}
// The key of stage st from a record's copy: 1 when the copy carries it; 0 when p is no copy or SetShaders did not make that key (prog_key then makes it as before)
static inline int nvn_prog_snap_key(const prog_t *p, unsigned st, uint8_t out[8]) {
    if (st >= p->nstage || st >= 6) return 0;
    if (p->magic == PROG_REC_MAGIC) { if (!(nvn_prog_rec_ok(p)[0] >> st & 1)) return 0; memcpy(out, nvn_prog_rec_key(p, st), 8); return 1; }
    if (p->magic != PROG_SNAP_MAGIC) return 0;
    const prog_snap_t *s = (const prog_snap_t *)p;
    if (!(s->ok >> st & 1)) return 0;
    memcpy(out, s->key[st], 8); return 1;
}
// Whether the replay may read p's stages: an initialized program object, a record's copy or a queue's. Anything else is memory the game finalized or reused
static inline int nvn_prog_is_program(const prog_t *p) { return p && (p->magic == PROG_MAGIC || p->magic == PROG_SNAP_MAGIC || p->magic == PROG_REC_MAGIC); }
// A copy that stands for a serial, not for a program object: a record's or a queue's (the capture keys these by serial)
static inline int nvn_prog_is_copy(const prog_t *p) { return p && (p->magic == PROG_SNAP_MAGIC || p->magic == PROG_REC_MAGIC); }
// A queue's own copy of a record's program (vka_dstate.pown; vka_draw.c vka_state_op OP_BIND_PROGRAM). A record lives in the game's command memory, which the game
// reuses once the submission's fence has passed, while a queue's bindings last into later submissions that draw without binding again: so the queue binds a copy it
// owns, expanded to a whole prog_snap_t. refs: the queue's n bindings; pool: npool > n slots, so one is always free (a slot no binding names). One copy per bind, shared
// by the stages that bind binds. p that is no copy (the program object itself, which a finalize unbinds, or NULL) is bound as it is
static inline const prog_t *nvn_prog_own(prog_snap_t *pool, unsigned npool, const prog_t *const *refs, unsigned n, const prog_t *p) {
    if (!nvn_prog_is_copy(p)) return p;
    for (unsigned k = 0; k < npool; k++) {
        unsigned i = 0; while (i < n && refs[i] != &pool[k].p) i++;
        if (i == n) {
            prog_snap_t *s = &pool[k];
            if (p->magic == PROG_SNAP_MAGIC) { memcpy(s, (const prog_snap_t *)p, sizeof *s); return &s->p; }
            unsigned ns = p->nstage < 6 ? p->nstage : 6; memset(s, 0, sizeof *s);
            memcpy(&s->p, p, PROG_REC_HDR + 16u * ns); s->p.magic = PROG_SNAP_MAGIC; s->p.nstage = ns;
            s->ok = nvn_prog_rec_ok(p)[0]; memcpy(s->key, nvn_prog_rec_key(p, 0), 8u * ns);
            return &s->p;
        }
    }
    return p;   // (npool > n: not reached)
}
// A binding b of a queue state that was copied whole from one whose pool is from: the same slot in the copy's own pool to (vka_exec.c, after each struct copy)
static inline const prog_t *nvn_prog_moved(const prog_t *b, const prog_snap_t *from, prog_snap_t *to, unsigned npool) {
    uintptr_t a = (uintptr_t)b, lo = (uintptr_t)from, hi = (uintptr_t)(from + npool);
    return a >= lo && a < hi ? &to[(a - lo) / sizeof *from].p : b;
}
// Whether a queue's binding b goes when the program object fin is finalized (vka_exec.c prog_unbind): a binding of that object, or a record's copy of the serial the
// finalize retires (serial: fin's serial when fin owns its keys, nvn_pk_may_drop; 0 for a copy of the object, whose owner may still draw with the binding)
static inline int nvn_prog_bound_gone(const prog_t *b, const prog_t *fin, uint64_t serial) {
    return b && (b == fin || (serial && nvn_prog_is_copy(b) && b->serial == serial));
}
