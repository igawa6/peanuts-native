// Unreal console variables found by their registered names: the texture streaming pool the profile's ue_texture_pool raises, and Unreal's native dynamic resolution
// (r.DynamicRes.*, the profile's all-zero drs_ctl sentinel row; probe.c drs_install). The rewriter finds each TAutoConsoleVariable the host may write in main
// (packer/ue_cvar.py: its static constructor's registration, in any Unreal 4 / 5 build) and names it in main's fixups (UE_CVAR:<name>); the object holds at +0x10
// the pointer to the variable's value, the game thread's copy, then the render thread's. Called on every present (nvn_present.c)
#include "hle.h"
#include <stdatomic.h>

static int rd(uint64_t a, void *out, size_t n) { return a >= 0x1000 && !plat_mem_read(a, out, n); }

// main's offset of the TAutoConsoleVariable registered under `name`, 0 if the rewriter found none (not an Unreal main, not one of ue_cvar.py's NAMES, or registered at two objects)
uint64_t dm_ue_cvar(const char *name) {
    for (int i = 0; i < g_nmod; i++) if (!strcmp(g_mod[i].name, "main"))
        for (int k = 0; k < g_mod[i].n_ue_cvar; k++) if (!strcmp(g_mod[i].ue_cvar[k].name, name)) return g_mod[i].ue_cvar[k].off;
    return 0;
}

static uint8_t *main_base(void) {
    for (int i = 0; i < g_nmod; i++) if (!strcmp(g_mod[i].name, "main")) return g_mod[i].base;
    return NULL;
}

// ue_texture_pool: r.Streaming.PoolSize, the megabytes Unreal's texture streamer keeps resident; past it the streamer drops the top mips of the textures in view. The game's
// device profile sets it (DRAGON QUEST VII Reimagined: 200 on the Switch, 1000 on Windows) and the streaming manager reads it again whenever it changes. The host raises a smaller
// value the game sets to the target, whenever the game sets it back; a larger one, or -1 (no pool size: the engine sizes its pool otherwise), stays. The profile key sets the
// target; DM_UE_TEXTURE_POOL overrides it, and DM_UE_TEXTURE_POOL=0 leaves the game's value
static void ue_texture_pool_tick(void) {
    static int state = -1, target, nlog; static uint64_t obj_off; static const char *src;
    if (!state) return;
    if (state < 0) {
        state = 0;
        const char *e = getenv("DM_UE_TEXTURE_POOL");
        target = e ? atoi(e) : DM_GAME_UE_TEXTURE_POOL; src = e ? "DM_UE_TEXTURE_POOL" : "game profile ue_texture_pool";
        if (target <= 0) { if (DM_GAME_UE_TEXTURE_POOL) LOG("main: Unreal r.Streaming.PoolSize left as the game sets it (%s)", src); return; }
        obj_off = dm_ue_cvar("r.Streaming.PoolSize");
        if (!obj_off) { LOG("[RED] main: Unreal r.Streaming.PoolSize not found in main by the rewriter (ue_cvar.py; %s %d MB not applied)", src, target); return; }
        LOG("main: Unreal r.Streaming.PoolSize at main+%#llx, raised to %d MB (%s)", (unsigned long long)obj_off, target, src);
        state = 1;
    }
    uint8_t *base = main_base();
    uint64_t val;
    if (!base || !rd((uint64_t)(uintptr_t)(base + obj_off + 0x10), &val, sizeof val) || !val) return;   // not created yet
    for (int c = 0; c < 2; c++) {
        int32_t cur, *p = (int32_t *)(uintptr_t)(val + 4 * (uint64_t)c);
        if (!rd((uint64_t)(uintptr_t)p, &cur, sizeof cur) || cur <= 0 || cur >= target) continue;
        dm_guest_write_prepare(p, sizeof *p); __atomic_store_n(p, target, __ATOMIC_RELAXED);
        if (nlog < 8) { nlog++; LOG("main: Unreal r.Streaming.PoolSize (%s thread) %d → %d MB (%s)", c ? "render" : "game", cur, target, src); }
    }
}

// Unreal's own dynamic resolution (r.DynamicRes.*), used by profiles whose drs_ctl row is the all-zero sentinel. DM_DRS=<min %>,<max %> / nxhost_drs_set:
//   min < 100 (e.g. 40,100): OperationMode 2 (on regardless of the game's GameUserSettings), MinScreenPercentage min, MaxScreenPercentage max,
//                            FrameTimeBudget = 1000 / the current frame-limit cap (ms), re-applied whenever the game rewrites the variables.
//   min >= 100 (100,100):    OperationMode 0: dynamic resolution off, the game renders its native screen percentage run (the launcher's "off / native size").
//   min = 0 (DM_DRS unset/0):    leaves the game's own dynamic resolution alone.
// A TAutoConsoleVariable's value pointer at +0x10 holds two int32/float copies (game thread, render thread); both are written, as hle_fpslock.c and the pool above do.
static int g_ue_drs_ready;
static uint64_t g_ue_drs_op, g_ue_drs_min, g_ue_drs_max, g_ue_drs_budget;
static _Atomic uint32_t g_ue_drs_want;   // 0: no host control; else (min << 16) | max (min 10..100, max >= min)
int nxhost_fps_limit_get(void) __attribute__((weak));

int dm_ue_drs_install(void) {
    if (g_ue_drs_ready) return 1;
    g_ue_drs_op = dm_ue_cvar("r.DynamicRes.OperationMode");
    g_ue_drs_min = dm_ue_cvar("r.DynamicRes.MinScreenPercentage");
    g_ue_drs_max = dm_ue_cvar("r.DynamicRes.MaxScreenPercentage");
    g_ue_drs_budget = dm_ue_cvar("r.DynamicRes.FrameTimeBudget");
    if (!g_ue_drs_op || !g_ue_drs_min || !g_ue_drs_max || !g_ue_drs_budget) {
        LOG("[RED] dynamic resolution: Unreal r.DynamicRes.* not all in main's fixups (OperationMode %#llx, MinScreenPercentage %#llx, MaxScreenPercentage %#llx, FrameTimeBudget %#llx): prepare this game again with this app",
            (unsigned long long)g_ue_drs_op, (unsigned long long)g_ue_drs_min, (unsigned long long)g_ue_drs_max, (unsigned long long)g_ue_drs_budget);
        return 0;
    }
    g_ue_drs_ready = 1;
    LOG("dynamic resolution: Unreal native r.DynamicRes.* ready (OperationMode main+%#llx, MinScreenPercentage main+%#llx, MaxScreenPercentage main+%#llx, FrameTimeBudget main+%#llx)",
        (unsigned long long)g_ue_drs_op, (unsigned long long)g_ue_drs_min, (unsigned long long)g_ue_drs_max, (unsigned long long)g_ue_drs_budget);
    return 1;
}

int dm_ue_drs_set(int min_pct, int max_pct) {
    if (!g_ue_drs_ready) return 0;
    if (min_pct < 10) min_pct = 0;
    if (max_pct > 100) max_pct = 100;
    if (min_pct > max_pct) min_pct = max_pct;
    uint32_t w = min_pct > 0 ? (uint32_t)min_pct << 16 | (uint32_t)max_pct : 0;
    atomic_store(&g_ue_drs_want, w);
    return 1;
}

static int ue_drs_cap(void) {
    int c = &nxhost_fps_limit_get ? nxhost_fps_limit_get() : 0;
    if (c <= 0) { const char *e = getenv("DM_FPS_LIMIT"); if (!e || atoi(e) <= 0) e = getenv("DM_FPS_TARGET"); c = e ? atoi(e) : 0; }
    if (c <= 0) c = 60;
    if (c < 20) c = 20;
    if (c > 240) c = 240;
    return c;
}

static int ue_val_ptr(uint8_t *base, uint64_t obj_off, uint64_t *val) {
    *val = 0;
    return base && rd((uint64_t)(uintptr_t)(base + obj_off + 0x10), val, sizeof *val) && *val;
}

static int ue_read_bits(uint8_t *base, uint64_t obj_off, int copy, uint32_t *out) {
    uint64_t val;
    return ue_val_ptr(base, obj_off, &val) && rd(val + 4 * (uint64_t)copy, out, sizeof *out);
}

static int ue_write_bits(uint8_t *base, uint64_t obj_off, int copy, uint32_t bits, uint32_t *old) {
    uint64_t val;
    if (!ue_val_ptr(base, obj_off, &val)) return 0;
    uint32_t *p = (uint32_t *)(uintptr_t)(val + 4 * (uint64_t)copy);
    if (!rd((uint64_t)(uintptr_t)p, old, sizeof *old) || *old == bits) return 0;
    dm_guest_write_prepare(p, sizeof *p);
    __atomic_store_n(p, bits, __ATOMIC_RELAXED);
    return 1;
}

static uint32_t f32_bits(float f) { uint32_t u; memcpy(&u, &f, sizeof u); return u; }
static float bits_f32(uint32_t u) { float f; memcpy(&f, &u, sizeof f); return f; }

static void ue_drs_tick(void) {
    if (!g_ue_drs_ready) return;
    uint8_t *base = main_base();
    uint32_t op0, min0, max0, bud0;
    if (!base || !ue_read_bits(base, g_ue_drs_op, 0, &op0) || !ue_read_bits(base, g_ue_drs_min, 0, &min0)
        || !ue_read_bits(base, g_ue_drs_max, 0, &max0) || !ue_read_bits(base, g_ue_drs_budget, 0, &bud0)) return;   // variables not created yet
    static int inited, last_lo = -1, last_hi = -1, last_cap = -1, nlog;
    if (!inited) {
        inited = 1;
        LOG("dynamic resolution: Unreal initial values: OperationMode %d, MinScreenPercentage %.1f %%, MaxScreenPercentage %.1f %%, FrameTimeBudget %.2f ms",
            (int)op0, bits_f32(min0), bits_f32(max0), bits_f32(bud0));
    }
    uint32_t w = atomic_load(&g_ue_drs_want);
    if (!w) return;   // DM_DRS unset/0: the game's own configuration stays
    int lo = (int)(w >> 16), hi = (int)(w & 0xffff);
    if (lo >= 100) {   // off / native size: dynamic resolution off
        static int was_on, off_nlog;
        uint32_t old; int ch = 0;
        for (int c = 0; c < 2; c++) ch |= ue_write_bits(base, g_ue_drs_op, c, 0, &old);
        if (was_on || (ch && off_nlog < 12)) {
            if (was_on) was_on = 0, off_nlog = 0;
            if (off_nlog++ < 12) LOG("dynamic resolution: Unreal DRS off (OperationMode %d → 0, native screen percentage); Min/Max stay %.1f-%.1f %%, budget %.2f ms",
                                    (int)op0, bits_f32(min0), bits_f32(max0), bits_f32(bud0));
        }
        return;
    }
    int cap = ue_drs_cap();
    float budget = 1000.0f / (float)cap;
    uint32_t old; int ch = 0;
    for (int c = 0; c < 2; c++) {
        ch |= ue_write_bits(base, g_ue_drs_min, c, f32_bits((float)lo), &old);
        ch |= ue_write_bits(base, g_ue_drs_max, c, f32_bits((float)hi), &old);
        ch |= ue_write_bits(base, g_ue_drs_budget, c, f32_bits(budget), &old);
    }
    for (int c = 0; c < 2; c++) ch |= ue_write_bits(base, g_ue_drs_op, c, 2, &old);
    static int was_on;
    if (!was_on || lo != last_lo || hi != last_hi || cap != last_cap) {
        was_on = 1; last_lo = lo; last_hi = hi; last_cap = cap;
        LOG("dynamic resolution: Unreal DRS on: OperationMode 2, screen %d-%d %%, GPU budget %.2f ms (%d fps cap)", lo, hi, budget, cap);
    } else if (ch && nlog < 24) {
        nlog++;
        LOG("dynamic resolution: Unreal r.DynamicRes.* re-applied (was OperationMode %d, %.1f-%.1f %%, budget %.2f ms, %d fps cap)", (int)op0, bits_f32(min0), bits_f32(max0), bits_f32(bud0), cap);
    }
}

void dm_ue_cvar_tick(void) {
    ue_texture_pool_tick();
    ue_drs_tick();
}
