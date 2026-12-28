// StandardAllocator blocks of 64 KB and more aligned to 64 KB for every game (sa_align.h, hle_os.c h_mem_SAAllocate): the switch, the threshold and the counters
#include "../sa_align.h"
#include <assert.h>
#include <stdio.h>
#include <string.h>

static size_t g_free; static int g_asked;
static size_t free_now(const void *h) { (void)h; g_asked++; return g_free; }

int main(void) {
    const char *why;
    // On for every game; the profile key forces what is now the default; DM_ALLOC_BIG_ALIGN decides one run either way
    assert(sa_align_mode(NULL, 0, &why) == 1 && strstr(why, "default for every game"));
    assert(sa_align_mode(NULL, 1, &why) == 1 && strstr(why, "alloc_big_align"));
    assert(sa_align_mode("", 0, &why) == 1);
    assert(sa_align_mode("0", 1, &why) == 0 && !strcmp(why, "DM_ALLOC_BIG_ALIGN"));
    assert(sa_align_mode("0", 0, &why) == 0);
    assert(sa_align_mode("1", 0, &why) == 1 && !strcmp(why, "DM_ALLOC_BIG_ALIGN"));

    // 64 KB and more: the GPU's big page; smaller blocks keep the SDK's own Allocate(size)
    assert(sa_align_for(0xffff, 1) == 0);
    assert(sa_align_for(0x10000, 1) == 0x10000);
    assert(sa_align_for(0x1000000, 1) == 0x10000);
    assert(sa_align_for(0x10000, 0) == 0);
    assert(sa_align_for(0, 1) == 0);

    // The alignment in small heaps too only when asked for by name
    assert(sa_align_forced(NULL, 0) == 0 && sa_align_forced("", 0) == 0 && sa_align_forced(NULL, 1) == 1 && sa_align_forced("1", 0) == 1 && sa_align_forced("0", 1) == 0);
    // A 2 MB heap is small however often it is asked; a heap once seen with 8 MB free stays large when it fills up, and is not asked again
    static sa_heaps h; static char heap[SA_HEAPS + 8];
    g_free = 0x1f0000; assert(!sa_heap_big(&h, &heap[0], free_now) && !sa_heap_big(&h, &heap[0], free_now) && g_asked == 2);
    g_free = SA_SMALL_HEAP; assert(sa_heap_big(&h, &heap[1], free_now) && g_asked == 3);
    g_free = 0x10000; assert(sa_heap_big(&h, &heap[1], free_now) && g_asked == 3 && !sa_heap_big(&h, &heap[0], free_now));
    // More large heaps than remembered: judged by their free space each time. An SDK without the call: large, as before
    g_free = 1u << 30; for (int i = 0; i < SA_HEAPS + 8; i++) assert(sa_heap_big(&h, &heap[i], free_now));
    g_free = 0; assert(sa_heap_big(&h, &heap[2], free_now) && !sa_heap_big(&h, &heap[SA_HEAPS + 7], free_now));
    assert(sa_heap_big(&h, &heap[SA_HEAPS + 7], NULL));

    // Counters: requests, bytes, pool-shaped sizes (whole 4 KB pages), fallbacks, failures; logged at powers of two and at the first 8 fallbacks / failures
    sa_stats s; memset(&s, 0, sizeof s);
    assert(sa_note(&s, 0x10000, 1) == 1);          // 1st
    assert(sa_note(&s, 0x10001, 1) == 1);          // 2nd
    assert(sa_note(&s, 0x20000, 1) == 0);          // 3rd: quiet
    assert(sa_note(&s, 0x30000, 1) == 1);          // 4th
    assert(s.n == 4 && s.bytes == 0x10000 + 0x10001 + 0x20000 + 0x30000 && s.pool_shape == 3 && !s.fallback && !s.failed);
    assert(sa_note(&s, 0x40000, 2) == 1 && s.fallback == 1);   // a fallback is always logged among the first 8
    assert(sa_note(&s, 0x40000, 0) == 1 && s.failed == 1);
    for (int i = 0; i < 7; i++) sa_note(&s, 0x40000, 2);
    assert(s.fallback == 8);
    assert(s.n == 13 && sa_note(&s, 0x40000, 2) == 0);   // the 9th fallback, 14th request: quiet (logged again only on a power of two)
    // The bound: 60 KB (15 pages) per aligned block counted
    memset(&s, 0, sizeof s);
    for (int i = 0; i < 1000; i++) sa_note(&s, 0x100000, 1);
    assert(sa_pad_bound(&s) == 1000ull * 0xf000);
    printf("t_sa_align: ok\n");
    return 0;
}
