// Unreal console variables named in main's fixups (dm_ue_cvar: the rewriter's ue_cvar.py finds them; packer/tests/test_ue_cvar.py tests the search), the texture pool raise
// (dm_ue_cvar_tick), and Unreal's native dynamic resolution (dm_ue_drs_*): the values the host raises, keeps and leaves, and a main without the variable
#include "../hle_uecvar.c"
#include <assert.h>
#include <sys/mman.h>
#include <sys/wait.h>
#include <unistd.h>

static module_t test_modules[1];
module_t *g_mod = test_modules;
int g_nmod;
static int writes;
void dm_guest_write_prepare(void *p, size_t n) { (void)p; assert(n == 4); writes++; }
int nxhost_fps_limit_get(void) { return 60; }   // the host's frame-limit cap in the test: 60 fps -> budget 16.67 ms

enum { SIZE = 0x30000 };
static void cvar(const char *name, uint64_t off) { strcpy(g_mod[0].ue_cvar[g_mod[0].n_ue_cvar].name, name); g_mod[0].ue_cvar[g_mod[0].n_ue_cvar++].off = off; }

static void check(int which) {
    uint8_t *base = mmap(NULL, SIZE, PROT_READ | PROT_WRITE, MAP_PRIVATE | MAP_ANON, -1, 0); assert(base != MAP_FAILED);
    g_nmod = 1; strcpy(g_mod[0].name, "main"); g_mod[0].base = base; g_mod[0].size = SIZE;
    uint64_t obj = 0x205c8;
    cvar("t.MaxFPS", 0x20100);
    if (which != 1) cvar("r.Streaming.PoolSize", obj);                  // 1: the rewriter found no such variable (not registered, or registered twice)
    int32_t vals[2] = {200, 200};
    *(uintptr_t *)(base + obj + 0x10) = (uintptr_t)vals;
    setenv("DM_UE_TEXTURE_POOL", which == 2 ? "0" : "1000", 1);
    if (which == 1) { assert(!dm_ue_cvar("r.Streaming.PoolSize")); dm_ue_cvar_tick(); assert(vals[0] == 200 && writes == 0); return; }
    if (which == 2) { dm_ue_cvar_tick(); assert(vals[0] == 200 && vals[1] == 200 && writes == 0); return; }
    assert(dm_ue_cvar("r.Streaming.PoolSize") == obj && dm_ue_cvar("t.MaxFPS") == 0x20100);
    assert(!dm_ue_cvar("r.Streaming.LimitPoolSizeToVRAM"));            // not named
    dm_ue_cvar_tick(); assert(vals[0] == 1000 && vals[1] == 1000 && writes == 2);
    dm_ue_cvar_tick(); assert(writes == 2);                            // already raised
    vals[0] = vals[1] = 200; dm_ue_cvar_tick(); assert(vals[0] == 1000 && writes == 4);   // the game set its device profile again
    vals[0] = 2000; vals[1] = -1; dm_ue_cvar_tick(); assert(vals[0] == 2000 && vals[1] == -1 && writes == 4);   // a larger pool and no pool size stay
    munmap(base, SIZE);
}

static void check_drs(int missing) {
    uint8_t *base = mmap(NULL, SIZE, PROT_READ | PROT_WRITE, MAP_PRIVATE | MAP_ANON, -1, 0); assert(base != MAP_FAILED);
    g_nmod = 1; strcpy(g_mod[0].name, "main"); g_mod[0].base = base; g_mod[0].size = SIZE; g_mod[0].n_ue_cvar = 0; writes = 0;
    enum { OP = 0x21000, MIN = 0x21100, MAX = 0x21200, BUD = 0x21300 };
    cvar("r.DynamicRes.OperationMode", OP);
    if (!missing) { cvar("r.DynamicRes.MinScreenPercentage", MIN); cvar("r.DynamicRes.MaxScreenPercentage", MAX); cvar("r.DynamicRes.FrameTimeBudget", BUD); }
    int32_t op[2] = {0, 0}; float mn[2] = {50, 50}, mx[2] = {100, 100}, bd[2] = {33.33f, 33.33f};
    *(uintptr_t *)(base + OP + 0x10) = (uintptr_t)op;
    *(uintptr_t *)(base + MIN + 0x10) = (uintptr_t)mn; *(uintptr_t *)(base + MAX + 0x10) = (uintptr_t)mx; *(uintptr_t *)(base + BUD + 0x10) = (uintptr_t)bd;
    setenv("DM_UE_TEXTURE_POOL", "0", 1);
    if (missing) { assert(!dm_ue_drs_install()); assert(!dm_ue_drs_set(40, 100)); dm_ue_cvar_tick(); assert(op[0] == 0 && writes == 0); return; }
    assert(dm_ue_drs_install() && dm_ue_drs_set(40, 100));
    dm_ue_cvar_tick();
    assert(op[0] == 2 && op[1] == 2 && mn[0] == 40 && mn[1] == 40 && mx[0] == 100 && mx[1] == 100);
    assert(bd[0] > 16.6f && bd[0] < 16.7f && bd[1] == bd[0]);   // 1000 / 60 ms, both thread copies
    int w = writes; dm_ue_cvar_tick(); assert(writes == w);     // already applied
    op[0] = op[1] = 0; mn[0] = mn[1] = 100; dm_ue_cvar_tick();  // the game reset its own values: applied again
    assert(op[0] == 2 && op[1] == 2 && mn[0] == 40 && mn[1] == 40);
    assert(dm_ue_drs_set(100, 100)); dm_ue_cvar_tick(); assert(op[0] == 0 && op[1] == 0);   // off / native size
    assert(dm_ue_drs_set(0, 0)); op[0] = op[1] = 2; dm_ue_cvar_tick(); assert(op[0] == 2 && op[1] == 2);   // DM_DRS unset: the game's own state is left alone
    munmap(base, SIZE);
}

int main(void) {
    // Each process starts the one-time lookup with fresh state
    for (int i = 0; i < 3; i++) {
        pid_t p = fork(); assert(p >= 0);
        if (!p) { check(i); _exit(0); }
        int status; assert(waitpid(p, &status, 0) == p); assert(WIFEXITED(status) && WEXITSTATUS(status) == 0);
    }
    for (int missing = 0; missing < 2; missing++) {
        pid_t p = fork(); assert(p >= 0);
        if (!p) { check_drs(missing); _exit(0); }
        int status; assert(waitpid(p, &status, 0) == p); assert(WIFEXITED(status) && WEXITSTATUS(status) == 0);
    }
    puts("Unreal console variables: named by the rewriter, the texture pool raised, kept and left as set, a missing variable left alone; native dynamic resolution applied, re-applied, switched off and left alone");
}
