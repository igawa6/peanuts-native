// nn::mem::StandardAllocator::Allocate(size): large blocks start on a 64 KB boundary, where a memory pool's GPU address is on hardware (hle_os.c h_mem_SAAllocate).
// The policy and its counters, apart from the hook so a host test can check them (engine/host/tests/t_sa_align.c).
//
// On the Switch a memory pool's storage is the game's (4 KB aligned, NVN's rule), and NVN maps it at a GPU address of its own, aligned to the GPU's big page (64 KB).
// The host has no GPU address space of its own: a pool's GPU address is its CPU address (nvn_pool.c nvnMemoryPoolGetBufferAddress). An engine that cuts a pool at 64 KB
// alignment relative to the pool's GPU address loses up to 60 KB at the front when the storage is only 4 KB aligned (Vanillaware's ring heaps: 13 Sentinels, Unicorn Overlord,
// peanuts-docs/reference/nvn-objects.md). A block of 64 KB or more from the SDK's allocator therefore starts on a 64 KB boundary, so storage taken from it lands where hardware
// would put the pool's GPU address.
//
// What it costs (the SDK's allocator, nlibsdk TlsHeapCentral: blocks above 0xbf0 bytes are whole 4 KB pages; an alignment above 4 KB goes to AllocPagesWithBigAlign_, which
// searches a free span of the size plus the alignment and leaves the pages before and after the block as free spans): no committed memory at the allocation, the block takes
// the same pages; the pages left before a block (0 to 60 KB) are free for any later allocation that fits them, so the most it can hold unused is 60 KB per live aligned block.
// A heap with a free span big enough for the block but not for the block plus 60 KB refuses the aligned request; the hook then asks again without the alignment, as hardware
// would have been asked (a fallback, counted and logged).
//
// A small heap keeps the SDK's alignment: up to 60 KB lost per block is nothing to a heap a game takes GPU pools from, and most of what is left in a 2 MB malloc heap. The Outer
// Worlds' libpng asks such a heap, 0.3 MB of it free, for the four 64 KB blocks of a deflate stream: they fit side by side, but not each on a boundary, and the second was refused.
// Its save thumbnail then held a PNG header alone, and the save list that reads it jumped through an error handler that was never set (memory.md). A heap counts as small until
// 8 MB of it have been seen free at one of these requests (sa_heap_big), so a large heap that fills up later keeps the alignment.
#ifndef DM_SA_ALIGN_H
#define DM_SA_ALIGN_H
#include <stdatomic.h>
#include <stddef.h>
#include <stdint.h>
#include <stdlib.h>

#define SA_BIG_ALIGN 0x10000u          // the GPU's big page: a pool's GPU address on hardware is aligned to it
#define SA_PAGE 0x1000u                // NVN's pool storage alignment and size granularity
#define SA_SMALL_HEAP 0x800000u        // a heap never seen with this much free keeps the SDK's alignment
#define SA_HEAPS 32                    // large heaps remembered; past them a heap is asked for its free space each time
#define SA_PAD_MAX (SA_BIG_ALIGN - SA_PAGE)   // the most an aligned block can leave unused before it (whole pages, see above)

// Whether large blocks are aligned: DM_ALLOC_BIG_ALIGN (0 / 1, one run) wins, else on for every game. The profile key alloc_big_align on forces it as before and is now the
// default; it stays readable so the five profiles that set it keep working while the rows wait for the phone runs. *why names the source for the log line
static inline int sa_align_mode(const char *env, int profile_on, const char **why) {
    if (env && *env) { *why = "DM_ALLOC_BIG_ALIGN"; return atoi(env) != 0; }
    *why = profile_on ? "game profile alloc_big_align on, also the default" : "the default for every game";
    return 1;
}
// Whether the alignment holds in small heaps too: asked for by name, for one run or by the profile
static inline int sa_align_forced(const char *env, int profile_on) { return env && *env ? atoi(env) != 0 : profile_on; }

typedef struct { _Atomic(const void *) big[SA_HEAPS]; } sa_heaps;
// Whether a heap has room for the alignment. free_size is the SDK's GetTotalFreeSize (NULL in an SDK without it: every heap counts as large, as before)
static inline int sa_heap_big(sa_heaps *h, const void *heap, size_t (*free_size)(const void *)) {
    if (!free_size) return 1;
    int i = 0;
    for (; i < SA_HEAPS; i++) {
        const void *p = atomic_load_explicit(&h->big[i], memory_order_relaxed);
        if (p == heap) return 1;
        if (!p) break;
    }
    if (free_size(heap) < SA_SMALL_HEAP) return 0;
    for (; i < SA_HEAPS; i++) {
        const void *none = NULL;
        if (atomic_compare_exchange_strong_explicit(&h->big[i], &none, heap, memory_order_relaxed, memory_order_relaxed) || none == heap) break;
    }
    return 1;
}
// The alignment Allocate(size) asks for: 64 KB for 64 KB and more while on, else 0 (the SDK's own Allocate(size))
static inline size_t sa_align_for(size_t size, int on) { return on && size >= SA_BIG_ALIGN ? SA_BIG_ALIGN : 0; }

typedef struct {
    _Atomic uint64_t n;          // aligned requests (64 KB and more while on)
    _Atomic uint64_t bytes;      // their sizes summed
    _Atomic uint64_t pool_shape; // of them, sizes that are a whole number of 4 KB pages (what a memory pool's storage must be)
    _Atomic uint64_t fallback;   // refused aligned and taken without the alignment
    _Atomic uint64_t failed;     // refused both ways (the SDK's own answer, null, goes back to the game)
} sa_stats;

// Count one aligned request: result 1 = the aligned call returned a block, 2 = it fell back and the plain call did, 0 = both failed. Returns whether this request should
// be logged: the 1st, 2nd, 4th, 8th … aligned request (a power of two), and every fallback or failure among the first 8 of each
static inline int sa_note(sa_stats *s, size_t size, int result) {
    uint64_t k = atomic_fetch_add_explicit(&s->n, 1, memory_order_relaxed) + 1;
    atomic_fetch_add_explicit(&s->bytes, size, memory_order_relaxed);
    if (!(size % SA_PAGE)) atomic_fetch_add_explicit(&s->pool_shape, 1, memory_order_relaxed);
    if (result == 2 && atomic_fetch_add_explicit(&s->fallback, 1, memory_order_relaxed) < 8) return 1;
    if (result == 0 && atomic_fetch_add_explicit(&s->failed, 1, memory_order_relaxed) < 8) return 1;
    return !(k & (k - 1));
}
// The most address space the aligned blocks counted so far can leave unused before them (an upper bound: freed blocks and gaps reused by later allocations count too)
static inline uint64_t sa_pad_bound(const sa_stats *s) { return atomic_load_explicit(&s->n, memory_order_relaxed) * SA_PAD_MAX; }
#endif
