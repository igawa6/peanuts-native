// The protection shadow of the guest block (vka_mem.c prot_runs, DM_VK_PROT_SHADOW), free of Vulkan so the unit test (engine/host/tests/t_android_protshadow.c) can check it.
// One byte a 4 KiB page: 0 not known, 1 unmapped, 2 + prot (PROT_READ | PROT_WRITE | PROT_EXEC). The memory calls set the pages they change; a read answers only when
// every page of its range is known; runs read from the snapshot or the text fill it, except the blocks whose generation moved past the read's start. Atomics only: the
// setter runs in the dirty tracker's fault handler
#ifndef VKA_PROTSHADOW_H
#define VKA_PROTSHADOW_H
#include <stdatomic.h>
#include <stddef.h>
#include <stdint.h>

typedef struct { uintptr_t lo, hi; int prot; } vkps_run;   // prot -1: not mapped
enum { VKPS_UNKNOWN = 0, VKPS_UNMAPPED = 1 };
static inline uint8_t vka_protshadow_code(int prot) { return (uint8_t)(prot < 0 ? VKPS_UNMAPPED : 2 + (prot & 7)); }
// The pages [a, a + n) touches inside [base, top) to v (base page aligned)
static inline void vka_protshadow_set(_Atomic uint8_t *sh, uintptr_t base, uintptr_t top, uintptr_t a, size_t n, uint8_t v) {
    if (!sh || !n || a >= top || a + n <= base) return;
    uintptr_t lo = a > base ? a : base, hi = a + n < top ? a + n : top;
    for (uintptr_t i = (lo - base) >> 12, e = (hi - base + 4095) >> 12; i < e; i++) atomic_store_explicit(&sh[i], v, memory_order_relaxed);
}
// [lo, hi) from the shadow: n runs, 0 = more than max, -1 = a page not known (or outside [base, top))
static inline int vka_protshadow_runs(_Atomic uint8_t *sh, uintptr_t base, uintptr_t top, uintptr_t lo, uintptr_t hi, vkps_run *out, int max) {
    if (!sh || lo < base || hi > top || lo >= hi) return -1;
    int n = 0;
    for (uintptr_t x = lo; x < hi;) {
        uint8_t v = atomic_load_explicit(&sh[(x - base) >> 12], memory_order_relaxed); if (v == VKPS_UNKNOWN) return -1;
        int p = v == VKPS_UNMAPPED ? -1 : v - 2; uintptr_t e = ((x >> 12) + 1) << 12; if (e > hi) e = hi;
        if (n && out[n - 1].prot == p && out[n - 1].hi == x) out[n - 1].hi = e; else { if (n == max) return 0; out[n++] = (vkps_run){x, e, p}; }
        x = e;
    }
    return n;
}
// Runs read after generation g0 into the shadow; then the blocks (1 << bshift bytes, base aligned to one) whose generation in blk passed g0 back to not known, since a
// change that raced the read may not be in the runs
static inline void vka_protshadow_fill(_Atomic uint8_t *sh, uintptr_t base, uintptr_t top, const vkps_run *r, int n, _Atomic uint64_t *blk, int bshift, uint64_t g0) {
    if (!sh || n <= 0) return;
    for (int i = 0; i < n; i++) vka_protshadow_set(sh, base, top, r[i].lo, r[i].hi - r[i].lo, vka_protshadow_code(r[i].prot));
    if (!blk) return;
    uintptr_t lo = r[0].lo > base ? r[0].lo : base, hi = r[n - 1].hi < top ? r[n - 1].hi : top;
    for (uintptr_t x = lo; x < hi; x = ((x >> bshift) + 1) << bshift)
        if (atomic_load_explicit(&blk[(x - base) >> bshift], memory_order_acquire) > g0) { uintptr_t e = ((x >> bshift) + 1) << bshift; vka_protshadow_set(sh, base, top, x, (e < hi ? e : hi) - x, VKPS_UNKNOWN); }
}
#endif
