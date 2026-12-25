// The ranges prep_write keeps per thread (nvn_dirty.c): whatever pools come and go between two calls, every tracked page a call covers must be writable afterwards.
// Random pool creations, retirements, protections and host writes over 64 MiB, checked after each write against the tracker's own page states and by writing to the pages (a page left
// read-only ends the test with SIGSEGV: no fault hook is installed here); then the same from 8 threads, whose pools lie side by side in the same windows and share the kept answers' stamps.
#include "../../host/dm.h"
#ifdef __x86_64__
#undef __aarch64__   // PN_ASIF's (dm.h asks for it): the fault counter reads arm64 registers from the signal context, which an x86 Linux has not
#endif
#include "../nvn/nvn_dirty.c"

module_t *g_mod;
int g_nmod;
module_t *module_of(const void *p) { (void)p; return NULL; }
void dm_fault_hook_register(int (*fn)(void *, int, void *)) { (void)fn; }
void dm_fault_explain_register(void (*fn)(void *addr)) { (void)fn; }
uint64_t plat_abs_time(void) { struct timespec t; clock_gettime(CLOCK_MONOTONIC, &t); return (uint64_t)t.tv_sec * 1000000000ull + (uint64_t)t.tv_nsec; }
void plat_timebase(plat_timebase_t *tb) { tb->numer = tb->denom = 1; }
static void (*g_prep)(void *, size_t);
void dm_guest_write_prep_register(void (*fn)(void *, size_t)) { g_prep = fn; }

enum { MB = 1 << 20, ARENA = 64 * MB, NPOOL = 96, NTHREAD = 8 };
static uint8_t *g_arena;
static _Atomic int g_fail;
typedef struct { uint32_t seed; uint8_t *lo; size_t len, pools; int steps, writes; } job_t;
static uint32_t rnd(uint32_t *s) { *s ^= *s << 13; *s ^= *s >> 17; *s ^= *s << 5; return *s; }

// Every page of [a, a+len) the pools of this job cover: not protected, and written to
static void check(uint8_t *a, size_t len, uint8_t *const *pool, const size_t *size, size_t n) {
    for (size_t i = 0; i < n; i++) {
        if (!pool[i]) continue;
        uint8_t *lo = a > pool[i] ? a : pool[i], *hi = a + len < pool[i] + size[i] ? a + len : pool[i] + size[i];
        for (uint8_t *p = lo; p < hi; p += g_pg) {
            range_t *r = find_span((uintptr_t)p, 1);
            if (!r || atomic_load(&r->state[((uintptr_t)p - r->base) >> g_shift]) != PG_NONE) {
                if (!atomic_fetch_add(&g_fail, 1)) printf("a page at arena+0x%zx is still protected after the write check\n", (size_t)(p - g_arena));
                return;
            }
            *(volatile uint8_t *)p = 1;
        }
    }
}
static void *run_job(void *arg) {
    job_t *j = arg; uint8_t *pool[NPOOL] = {0}; size_t size[NPOOL] = {0}, pages = j->len / g_pg;
    for (int s = 0; s < j->steps && !atomic_load(&g_fail); s++) {
        uint32_t op = rnd(&j->seed) % 16; size_t i = rnd(&j->seed) % j->pools;
        if (op < 2) {   // a pool goes, or another comes in its place: often the same slot of the table at another address
            if (pool[i]) { nvn_dirty_remove_range(pool[i]); pool[i] = NULL; }
            else {
                size_t at = rnd(&j->seed) % pages, np = 1 + rnd(&j->seed) % (op ? 16 : 1024); if (np > pages - at) np = pages - at;
                uint8_t *p = j->lo + at * g_pg; int dup = 0;
                for (size_t k = 0; k < j->pools; k++) dup |= pool[k] == p;   // (a pool is told by its start)
                if (!dup) { nvn_dirty_add_range(p, np * g_pg); pool[i] = p; size[i] = np * g_pg; }
            }
        } else if (op < 8) {
            if (pool[i]) nvn_dirty_protect(pool[i], size[i]);
        } else {   // a few start addresses again and again, as command memory is asked for, or any
            size_t at = op < 14 ? (rnd(&j->seed) % 8) * (pages / 8) : rnd(&j->seed) % pages, len = (size_t)1 << (rnd(&j->seed) % 24); if (len > j->len - at * g_pg) len = j->len - at * g_pg;
            uint8_t *a = j->lo + at * g_pg;
            g_prep(a, len); j->writes++;
            check(a, len, pool, size, j->pools);
        }
    }
    for (size_t i = 0; i < j->pools; i++) if (pool[i]) nvn_dirty_remove_range(pool[i]);
    return NULL;
}
int main(void) {
    g_arena = mmap(NULL, ARENA, PROT_READ | PROT_WRITE, MAP_PRIVATE | MAP_ANON, -1, 0);
    if (g_arena == MAP_FAILED) { perror("mmap"); return 2; }
    nvn_dirty_add_range(g_arena, 1); nvn_dirty_remove_range(g_arena);   // sets the tracker up
    job_t one = {.seed = 1, .lo = g_arena, .len = ARENA, .pools = NPOOL, .steps = 20000};
    run_job(&one);
    printf("one thread: %d host writes checked, %d failed\n", one.writes, atomic_load(&g_fail));
    pthread_t t[NTHREAD]; job_t j[NTHREAD]; int writes = 0;
    for (int i = 0; i < NTHREAD; i++) {
        j[i] = (job_t){.seed = 100 + i, .lo = g_arena + i * MB, .len = MB, .pools = NPOOL / NTHREAD, .steps = 20000};
        pthread_create(&t[i], NULL, run_job, &j[i]);
    }
    for (int i = 0; i < NTHREAD; i++) { pthread_join(t[i], NULL); writes += j[i].writes; }
    printf("%d threads: %d host writes checked, %d failed\n", NTHREAD, writes, atomic_load(&g_fail));
    return atomic_load(&g_fail) != 0;
}
