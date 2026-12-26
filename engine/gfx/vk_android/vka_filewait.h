// The pools that wait before they are moved to the file (vka_mem.c "File-backed pools"): a list of guest ranges with the time each is due, and the slices the mover takes from
// it. Plain C with no system calls and no lock, so the unit test (tests/test_fileback_wait.py) runs it on any host: vka_mem.c calls it under g_fbmu.
// Why a pool waits: Unreal Engine games make a small SHADER_CODE pool, give the GPU a range of it and finalize it, several times a frame; the pools live
// 0.1 to 2.4 s. Moved to the file at Initialize, each was copied, written to flash and copied back out for its placement: 45 to 57 ms a frame (#3145). A pool that holds shader
// code lives half a minute to over half an hour in players' logs, so a few seconds tell the two apart
#ifndef VKA_FILEWAIT_H
#define VKA_FILEWAIT_H
#include <stdint.h>
#include <stdlib.h>
#include <string.h>

typedef struct { uintptr_t lo, hi; uint64_t due; int moved; } vkfw_ent;   // moved: a slice of this pool went to the file already
typedef struct { vkfw_ent *p; unsigned n, cap; } vkfw_tab;   // n entries, room for cap: counts, never below 0

// [lo, hi) no longer waits: placed, finalized, released, or moved. An edge or the middle of a pool leaves the rest waiting. Returns the pools it took out whole that never had
// a slice moved. (No memory for the second half of a pool cut in the middle: that half stops waiting too and stays anonymous memory)
static inline int vkfw_cut(vkfw_tab *t, uintptr_t lo, uintptr_t hi) {
    int never = 0;
    for (int i = 0; i < t->n && lo < hi; i++) {
        vkfw_ent e = t->p[i]; if (e.hi <= lo || e.lo >= hi) continue;
        if (e.lo < lo && e.hi > hi) {
            t->p[i].hi = lo;
            if (t->n == t->cap) { unsigned c = 2 * t->cap; void *q = realloc(t->p, (size_t)c * sizeof *t->p); if (!q) continue; t->p = q; t->cap = c; }
            t->p[t->n++] = (vkfw_ent){hi, e.hi, e.due, e.moved};
        } else if (e.lo < lo) t->p[i].hi = lo;
        else if (e.hi > hi) t->p[i].lo = hi;
        else { never += !e.moved; memmove(&t->p[i], &t->p[i + 1], (size_t)(t->n - i - 1) * sizeof *t->p); t->n--; i--; }
    }
    return never;
}
// A new pool waits until due; what waited over its range before (a pool made again there without a Finalize) goes, counted in *never. 0 = no memory: it does not wait
static inline int vkfw_add(vkfw_tab *t, uintptr_t lo, uintptr_t hi, uint64_t due, int *never) {
    *never = vkfw_cut(t, lo, hi);
    if (t->n == t->cap) { unsigned c = t->cap ? 2 * t->cap : 16; void *q = realloc(t->p, (size_t)c * sizeof *t->p); if (!q) return 0; t->p = q; t->cap = c; }
    t->p[t->n++] = (vkfw_ent){lo, hi, due, 0}; return 1;
}
static inline int vkfw_first(const vkfw_tab *t) { int b = -1; for (int i = 0; i < t->n; i++) if (b < 0 || t->p[i].due < t->p[b].due) b = i; return b; }   // the pool due first, -1 none
// The next slice to move at time now: at most max bytes from the start of the pool due first. It stays in the list until vkfw_done. 0 = nothing is due
static inline int vkfw_slice(const vkfw_tab *t, uint64_t now, size_t max, uintptr_t *lo, uintptr_t *hi) {
    int b = vkfw_first(t); if (b < 0 || t->p[b].due > now) return 0;
    *lo = t->p[b].lo; *hi = t->p[b].hi - *lo > max ? *lo + max : t->p[b].hi; return 1;
}
// The slice went to the file. 1 = it is the first of its pool
static inline int vkfw_done(vkfw_tab *t, uintptr_t lo, uintptr_t hi) {
    int first = 0;
    for (int i = 0; i < t->n; i++) if (t->p[i].lo < hi && lo < t->p[i].hi) { first |= !t->p[i].moved; t->p[i].moved = 1; }
    vkfw_cut(t, lo, hi); return first;
}
// What waits over [lo, hi) is due no earlier than due
static inline void vkfw_later(vkfw_tab *t, uintptr_t lo, uintptr_t hi, uint64_t due) { for (int i = 0; i < t->n; i++) if (t->p[i].lo < hi && lo < t->p[i].hi && t->p[i].due < due) t->p[i].due = due; }
#endif
