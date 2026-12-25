// the Unreal 4.27 allocator's page alignment outside the small pools (hle_uemalloc.c align_of, #236)
// Run with section garbage collection: only the allocator alignment policy is needed, not the guest loader.
#include <stdbool.h>
#include "../hle_uemalloc.c"
#include <assert.h>
#include <pthread.h>

// one thread's allocations: 64 bytes left in use a round (6.4 MB a thread)
static void *churn(void *arg) { (void)arg; for (int k = 0; k < 100000; k++) { used(65536); used(64 - 65536); } return 0; }

int main(void) {
    ue4_page_allocations = true;
    assert(align_of(0xf000, 64) == 4096);
    assert(align_of(128 * 1024, 16) == 16);
    assert(align_of(128 * 1024 + 1, 0) == 4096);
    assert(align_of(64, 8192) == 8192);
    ue4_page_allocations = false;
    assert(align_of(0xf000, 64) == 64);
    assert(align_of(128 * 1024 + 1, 0) == 16);
    // the in-use count in shards (used, used_total): the sum of every change, whichever shard a change lands on, from several threads
    { int64_t want = 0; for (int k = 0; k < 1000; k++) { int64_t d = (k % 3 == 2) ? -(int64_t)(k * 97) : (int64_t)(k * 131 + 4096); used(d); want += d; }
      assert(used_total() == want); used(-want); assert(used_total() == 0); }
    { pthread_t t[8]; for (int k = 0; k < 8; k++) assert(!pthread_create(&t[k], 0, churn, 0)); for (int k = 0; k < 8; k++) pthread_join(t[k], 0);
      assert(used_total() == 8 * 100000ll * 64); assert(atomic_load(&g_peak) > used_total() - USED_SHARDS * 1048576ll); used(-used_total()); }
    // page-aligned blocks of 64 KB and more get 64 KB in every layout (Wwise's rpmalloc spans, LEGO Horizon Adventures)
    assert(align_of(0x400000, 4096) == 65536 && align_of(0x10000, 4096) == 65536 && align_of(0x10000, 16384) == 65536);
    assert(align_of(0xf000, 4096) == 4096 && align_of(0x400000, 2048) == 2048 && align_of(0x400000, 131072) == 131072);
    ue4_page_allocations = true;
    assert(align_of(0x400000, 4096) == 65536 && align_of(0x400000, 0) == 4096);
    ue4_page_allocations = false;
    // #455. A 16-aligned block below 16 bytes asks malloc for 16: jemalloc's 8-byte class is 8-aligned (PhysX refuses it, Tetris Effect: Connected, #455)
    assert(malloc16_size(0) == 16 && malloc16_size(1) == 16 && malloc16_size(8) == 16);
    assert(malloc16_size(16) == 16 && malloc16_size(17) == 17 && malloc16_size(4096) == 4096);
    return 0;
}
