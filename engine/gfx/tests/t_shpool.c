// Exercise the production pool table without a renderer, game profile or guest memory.
// The fixture supplies only the NVN/host contracts this translation unit uses.
#include <assert.h>
#include <stdint.h>
#include <stddef.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <pthread.h>
#include <stdatomic.h>
#include <sched.h>
#include <stdarg.h>
#include "../nvn/nvn_shpcache.h"

#ifdef NDEBUG
#error "These tests require assertions"
#endif
#define NVN_INTERNAL_H
typedef struct { uint32_t flags; uint8_t *mem; uint64_t size; } pool_t;
enum { SHK_ADDR, SHK_BUFOBJ, SHK_TEX, SHK_MAP, SHK_VBUF, SHK_IBUF, SHK_UBO, SHK_SSBO,
       SHK_IND, SHK_COPY, SHK_UPDATE, SHK_CLEAR, SHK_REPORT, SHK_XFB, SHK_COND, SHK_N };
static unsigned overflow_logs, placements;
static uint64_t placed_address, placed_bytes;
static int unmapped;
static void test_log(const char *fmt, ...) {
    if (strstr(fmt, "[RED] [nvn] shader-code pools: more than")) overflow_logs++;
}
#define LOG(...) test_log(__VA_ARGS__)
static int dm_guest_unmapped(uintptr_t a, uint64_t n) { (void)a; (void)n; return unmapped; }
static void gpb_pool_need(const void *p, uint64_t n, const char *why) {
    (void)why; placements++; placed_address = (uintptr_t)p; placed_bytes = n;
}
#include "../nvn/nvn_shpool.c"

static pool_t pools[8194];
static uint64_t address(unsigned i) { return UINT64_C(0x10000000) + (uint64_t)i * 8192; }
static void reset(void) {
    atomic_store(&g_shp_n, 0); atomic_store(&g_shp_seq, 0);
    memset(g_shp, 0, sizeof g_shp); memset(t_shp, 0, sizeof t_shp);
    memset(g_shk_n, 0, sizeof g_shk_n); memset(g_shk_b, 0, sizeof g_shk_b);
    g_shp_over = 0; g_shp_place = 0; g_shp_log = 0;
    overflow_logs = placements = 0; unmapped = 0;
    for (unsigned i = 0; i < sizeof pools / sizeof *pools; i++)
        pools[i] = (pool_t){.mem = (uint8_t *)(uintptr_t)address(i), .size = 4096};
}
static int find(uint64_t a) { uint64_t lo, hi; return shp_find(a, 1, &lo, &hi); }
static void sorted(void) {
    int n = atomic_load(&g_shp_n);
    for (int i = 0; i < n; i++) {
        assert(atomic_load(&g_shp_lo[i]) == (uintptr_t)g_shp[i].p->mem);
        assert(atomic_load(&g_shp_hi[i]) == (uintptr_t)g_shp[i].p->mem + g_shp[i].p->size);
        if (i) assert(atomic_load(&g_shp_hi[i - 1]) <= atomic_load(&g_shp_lo[i]));
    }
    assert(!(atomic_load(&g_shp_seq) & 1));
}
static void above_old_limit(void) {
    reset();
    // Descending insertion crosses 1,024 while exercising the sorted shifts.
    for (int i = 3072; i >= 0; i--) shp_add(&pools[i], (uint64_t)i);
    assert(atomic_load(&g_shp_n) == 3073);
    assert(!g_shp_over && !overflow_logs); sorted();
    for (unsigned i = 0; i < 3073; i++) {
        uint64_t lo = 0, hi = 0;
        assert(shp_find(address(i) + 32, 16, &lo, &hi));
        assert(lo == address(i) && hi == address(i) + 4096);
        assert(!find(address(i) + 4096));
    }
}
static void full_table_and_fallback(void) {
    reset();
    for (int i = 0; i < SHP_MAX; i++) shp_add(&pools[i], (uint64_t)i);
    assert(atomic_load(&g_shp_n) == SHP_MAX); sorted();
    shp_add(&pools[SHP_MAX], 1); shp_add(&pools[SHP_MAX + 1], 2);
    assert(atomic_load(&g_shp_n) == SHP_MAX && g_shp_over == 2 && overflow_logs == 1);
    assert(!find(address(SHP_MAX))); // Remember a miss, then free and reuse a slot.
    assert(shp_use(SHK_VBUF, address(SHP_MAX), 16, NULL, NULL) == 0);
    assert(!shp_skip(SHK_ADDR, address(SHP_MAX), 16));
    shp_del(&pools[SHP_MAX / 2]);
    shp_add(&pools[SHP_MAX], 3);
    assert(atomic_load(&g_shp_n) == SHP_MAX && find(address(SHP_MAX)));
    assert(!find(address(SHP_MAX / 2))); sorted();
}
static void reinitialize_when_full(void) {
    reset();
    for (int i = 0; i < SHP_MAX; i++) shp_add(&pools[i], (uint64_t)i);
    unsigned k = SHP_MAX / 2;
    assert(find(address(k)));
    pools[k].mem = (uint8_t *)(uintptr_t)address(SHP_MAX + 1);
    shp_add(&pools[k], 12345);
    assert(atomic_load(&g_shp_n) == SHP_MAX && !g_shp_over);
    assert(!find(address(k)) && find(address(SHP_MAX + 1)));
    assert(g_shp[SHP_MAX - 1].gen == 12345); sorted();
}
static void remove_and_reuse(void) {
    reset();
    for (unsigned i = 0; i < 3073; i++) shp_add(&pools[i], i);
    unsigned removed[] = {0, 1536, 3072};
    for (unsigned i = 0; i < 3; i++) {
        unsigned k = removed[i]; assert(find(address(k))); shp_del(&pools[k]);
        assert(!find(address(k))); shp_del(&pools[k]); sorted();
    }
    assert(atomic_load(&g_shp_n) == 3070);
    for (unsigned i = 0; i < 3; i++) shp_add(&pools[removed[i]], 99);
    assert(atomic_load(&g_shp_n) == 3073); sorted();
    for (unsigned i = 0; i < 3073; i++) assert(find(address(i)));
}
static void overlap_and_adjacent(void) {
    reset(); shp_add(&pools[1], 1);
    pools[0].mem = (uint8_t *)(uintptr_t)(address(1) - 16); pools[0].size = 32;
    shp_add(&pools[0], 2); // Overlap from before the existing pool.
    pools[2].mem = (uint8_t *)(uintptr_t)(address(1) + 16); shp_add(&pools[2], 3);
    assert(atomic_load(&g_shp_n) == 1);
    pools[3].mem = (uint8_t *)(uintptr_t)(address(1) + 4096); shp_add(&pools[3], 4);
    assert(atomic_load(&g_shp_n) == 2); sorted();
    assert(find(address(1) + 4096));
}
static void program_and_data_uses(void) {
    reset(); shp_add(&pools[0], 1);
    uint64_t a = address(0) + 32, lo = 0, n = 0;
    assert(shp_use(SHK_ADDR, a, 16, &lo, &n) == 1 && lo == a && n == 16);
    assert(shp_skip(SHK_BUFOBJ, a, 16));
    shp_bind_slow(SHK_ADDR, a, 16); assert(!placements);
    shp_bind_slow(SHK_VBUF, a, 16);
    assert(placements == 1 && placed_address == a && placed_bytes == 16);
    g_shp_place = 1;
    assert(!nvn_shader_pools_deferred() && !shp_skip(SHK_ADDR, a, 16));
    shp_bind_slow(SHK_VBUF, a, 16); assert(placements == 1);
    g_shp_log = 1;
    assert(shp_use(SHK_VBUF, a, 16, &lo, &n) == 2);
    assert(g_shp[0].nuse == 1 && g_shk_n[SHK_VBUF] == 1);
}
static void readable_ranges(void) {
    reset(); shp_add(&pools[0], 1);
    uint64_t a = address(0);
    assert(nvn_shader_code_readable(a, 4096));
    assert(!nvn_shader_code_readable(a, 0));
    assert(!nvn_shader_code_readable(a - 1, 2));
    assert(!nvn_shader_code_readable(a + 4095, 2));
    unmapped = 1; assert(!nvn_shader_code_readable(a, 16));
    unmapped = 0; shp_del(&pools[0]); assert(!nvn_shader_code_readable(a, 16));
}
int main(void) {
    above_old_limit(); full_table_and_fallback(); reinitialize_when_full();
    remove_and_reuse(); overlap_and_adjacent(); program_and_data_uses(); readable_ranges();
    puts("t_shpool: 7 scenarios passed");
    return 0;
}
