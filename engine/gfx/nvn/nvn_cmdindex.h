// The records of a finished recording that a submit has to read (vk_android/vka_worker.c fence_syncs): its fences, waits, signals and CALLs, by position
// A submit gives every sync fenced inside its command lists the submission's fence before it returns, so it used to read every record of every list it reaches to find
// them. Pokémon Legends: Z-A fences once a frame inside a list, and its submitting thread spent about 1 ms a frame reading draws to find that one record. The recorder knows
// where those records are: it notes them while it records (nvn_cmdmem.c cmd_index_note) and files them under the list's handle at EndRecording.
// The table is a cache, never the only source: a list it does not hold (recorded before the first fence or wait, put out by another list of the same slot, decoded from a
// capture) is read record by record as before. A handle recorded again files again under the same handle, in the same slot, so an entry is never older than its list: a filing
// that finds the slot being written is dropped, and the write under way replaces what the slot held. The records themselves are read at the submit, in place; a CALLed list is
// looked up at the submit too, as the game may record it again after the list that calls it.
// Free of NVN, so engine/host/tests/t_nvn_cmdindex.c can check it.
#ifndef NVN_CMDINDEX_H
#define NVN_CMDINDEX_H
#include <stdatomic.h>
#include <stdint.h>

#define NVN_CIX_N 14       // positions an entry holds; a list with more is read on from the last of them
#define NVN_CIX_BITS 14    // 16,384 entries of 128 bytes, and as many handles of empty lists
typedef struct nvn_cix { uint32_t n, more, w0; const uint8_t *at[NVN_CIX_N]; } nvn_cix;   // more: records past at[n - 1] were left out, so the list is read on from there; w0: a wait or signal is among them
typedef struct { _Atomic uint32_t seq, n; _Atomic uintptr_t key; _Atomic uintptr_t at[NVN_CIX_N]; } nvn_cix_ent;   // seq: odd while written; n: the count, bit 31 = more
_Static_assert(sizeof(nvn_cix_ent) == 128, "two cache lines an entry");
// Most lists a submit reaches have no such record at all (Pokémon Legends: Z-A: 2,900 of 4,300 a frame). Those are kept apart, by handle alone, eight to a cache line, so the submit
// passes over them without a look at the entries, and they put no list with records out of its slot. A handle has one of two places there
typedef struct { nvn_cix_ent ent[1 << NVN_CIX_BITS]; _Alignas(64) _Atomic uintptr_t empty[1 << NVN_CIX_BITS]; _Alignas(64) _Atomic uint32_t turn; } nvn_cix_tab;

static inline void nvn_cix_add(nvn_cix *x, const uint8_t *rec) { if (x->n < NVN_CIX_N) x->at[x->n++] = rec; else x->more = 1; }
static inline uint64_t nvn_cix_hash(const uint8_t *h) { return (uint64_t)(uintptr_t)h * 0x9E3779B97F4A7C15ull; }
static inline nvn_cix_ent *nvn_cix_slot(nvn_cix_tab *t, const uint8_t *h) { return &t->ent[nvn_cix_hash(h) >> (64 - NVN_CIX_BITS)]; }
static inline _Atomic uintptr_t *nvn_cix_pair(nvn_cix_tab *t, const uint8_t *h) { return &t->empty[(nvn_cix_hash(h) >> (65 - NVN_CIX_BITS)) * 2]; }
static inline int nvn_cix_empty(nvn_cix_tab *t, const uint8_t *h) {
    _Atomic uintptr_t *w = nvn_cix_pair(t, h);
    return atomic_load_explicit(&w[0], memory_order_relaxed) == (uintptr_t)h || atomic_load_explicit(&w[1], memory_order_relaxed) == (uintptr_t)h;
}
// Takes the entry for writing; 0: another thread is writing it, and what it writes replaces what the slot held
static inline int nvn_cix_take(nvn_cix_ent *e, uint32_t *s) {
    *s = atomic_load_explicit(&e->seq, memory_order_relaxed);
    if ((*s & 1) || !atomic_compare_exchange_strong_explicit(&e->seq, s, *s + 1, memory_order_acquire, memory_order_relaxed)) return 0;
    atomic_thread_fence(memory_order_release);   // seq is odd before any field changes
    return 1;
}
// A handle is in one of the two parts at most: filing it in one takes it out of the other first. A thread only ever writes the handle it files (or 0) to a place of the empty part,
// so none can bring back a handle that another thread has just taken out
static inline void nvn_cix_put(nvn_cix_tab *t, const uint8_t *h, const nvn_cix *x) {
    nvn_cix_ent *e = nvn_cix_slot(t, h); _Atomic uintptr_t *w = nvn_cix_pair(t, h); uint32_t s;
    if (!x->n) {
        if (nvn_cix_empty(t, h)) return;
        if (atomic_load_explicit(&e->key, memory_order_relaxed) == (uintptr_t)h && nvn_cix_take(e, &s)) {
            atomic_store_explicit(&e->key, 0, memory_order_relaxed);
            atomic_store_explicit(&e->seq, s + 2, memory_order_release);
        }
        uint32_t v = atomic_load_explicit(&t->turn, memory_order_relaxed);   // which of two taken places: by turns, so handles no longer in use give way
        int i = !atomic_load_explicit(&w[0], memory_order_relaxed) ? 0 : !atomic_load_explicit(&w[1], memory_order_relaxed) ? 1 : (atomic_store_explicit(&t->turn, v + 1, memory_order_relaxed), (int)(v & 1));
        atomic_store_explicit(&w[i], (uintptr_t)h, memory_order_relaxed);
        return;
    }
    for (int i = 0; i < 2; i++) if (atomic_load_explicit(&w[i], memory_order_relaxed) == (uintptr_t)h) atomic_store_explicit(&w[i], 0, memory_order_relaxed);
    if (!nvn_cix_take(e, &s)) return;
    atomic_store_explicit(&e->key, (uintptr_t)h, memory_order_relaxed);
    atomic_store_explicit(&e->n, x->n | (x->more ? 1u << 31 : 0), memory_order_relaxed);
    for (uint32_t i = 0; i < x->n; i++) atomic_store_explicit(&e->at[i], (uintptr_t)x->at[i], memory_order_relaxed);
    atomic_store_explicit(&e->seq, s + 2, memory_order_release);
}
// 1: the list's positions are in x (none: the list has no such record); 0: not held (or being written), the caller reads the list itself
static inline int nvn_cix_get(nvn_cix_tab *t, const uint8_t *h, nvn_cix *x) {
    x->n = x->more = x->w0 = 0;
    if (nvn_cix_empty(t, h)) return 1;
    nvn_cix_ent *e = nvn_cix_slot(t, h);
    uint32_t s = atomic_load_explicit(&e->seq, memory_order_acquire);
    if ((s & 1) || atomic_load_explicit(&e->key, memory_order_relaxed) != (uintptr_t)h) return 0;
    uint32_t n = atomic_load_explicit(&e->n, memory_order_relaxed);
    x->more = n >> 31; x->n = n & 0x7fffffff;
    if (x->n > NVN_CIX_N) return 0;   // (a torn read; seq would say so below)
    for (uint32_t i = 0; i < x->n; i++) x->at[i] = (const uint8_t *)atomic_load_explicit(&e->at[i], memory_order_relaxed);
    atomic_thread_fence(memory_order_acquire);
    return atomic_load_explicit(&e->seq, memory_order_relaxed) == s;
}
#endif
