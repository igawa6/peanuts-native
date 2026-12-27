"""Exercise production pp_main() heavy-shader serialization and cancellation in engine/gfx/vk_android/vka_pso.c."""
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]

HARNESS = r'''
#include <assert.h>
#include <pthread.h>
#include <stdatomic.h>
#include <stdarg.h>
#include <stddef.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <unistd.h>
#include "vka_psogate.h"
#include "vka_psoguard.h"
#include "vka_pwquiesce.h"
#include "vka_ppgate.h"

#define PP_MAXT 8
#ifdef __APPLE__
static int pp_setname_stub(pthread_t t, const char *n) { (void)t; (void)n; return 0; }
#define pthread_setname_np pp_setname_stub
#endif

typedef struct { uint8_t md[6][8]; uint8_t n, fs_variant, alpha_func, a2c, samples, depth_clamp, poly_mode, pad; uint32_t vin_u, vin_s; } prec;
typedef struct { prec p; uint64_t tex_u[5], tex_s[5]; } lrec;

static lrec g_recs[16];
static uint32_t g_rec_bytes[16];
static uint32_t g_pp_total;
static _Atomic uint32_t g_pp_next, g_pp_left = UINT32_MAX, g_pp_cur[PP_MAXT];
static _Atomic int g_pp_skip, g_pg_lowmem, g_pp_gate_on;
static _Atomic uint32_t g_pg_skipped, g_pp_heavy;
static _Atomic uint64_t g_pp_made, g_pp_none, g_pp_quick, g_pp_ns;
static _Atomic int g_pw_processed;
static uint64_t g_pg_skip[VKPG_SKIP_MAX];
static size_t g_pg_nskip;
static uint64_t g_pg_floor = 1024;
static vka_pwq g_pw_quiesce = VKA_PWQ_INIT;
static vka_ppgate g_pp_gate = VKA_PPGATE_INIT;

static _Atomic uint64_t g_mem_avail = 8192;
static _Atomic int g_maps_cur = 1000, g_maps_max = 65530;
static _Atomic int g_cancel_in_maps = 0;
static _Atomic int g_active = 0, g_max_active = 0, g_heavy_overlap = 0;
static _Atomic int g_prog_calls = 0;
static _Atomic uint64_t g_slot_val[PP_MAXT];
static _Atomic int g_slot_order_bad = 0;

static void vka_fp_host(const char *s) { (void)s; }
static void VLOG(const char *fmt, ...) { (void)fmt; }
static uint64_t now_ns(void) { return 10000000ull; }
static uint64_t mem_avail_mb(void) { return atomic_load(&g_mem_avail); }
static int plat_maps_count(int *mx) {
    *mx = atomic_load(&g_maps_max);
    if (atomic_load(&g_cancel_in_maps)) atomic_store(&g_pp_skip, 1);
    return atomic_load(&g_maps_cur);
}
static const lrec *pp_rec(uint32_t i) { return &g_recs[i]; }
static uint64_t lrec_hash(const lrec *r) { return (uint64_t)(r - g_recs) + 100u; }
static uint32_t vka_shader_max_base_bytes(const uint8_t md[6][8], unsigned n) {
    (void)n;
    return g_rec_bytes[md[0][0]];
}
static void pg_slot(int me, uint64_t h) {
    if (h != 0) {
        /* Slot must only be populated after gate admission (busy >= 1 when gated). */
        pthread_mutex_lock(&g_pp_gate.mu);
        if (atomic_load(&g_pp_gate_on) && g_pp_gate.st.busy < 1) atomic_fetch_add(&g_slot_order_bad, 1);
        pthread_mutex_unlock(&g_pp_gate.mu);
    } else {
        /* Slot must be cleared BEFORE releasing the gate (busy still >= 1 when gated). */
        pthread_mutex_lock(&g_pp_gate.mu);
        if (atomic_load(&g_pp_gate_on) && g_pp_gate.st.busy < 1) atomic_fetch_add(&g_slot_order_bad, 1);
        pthread_mutex_unlock(&g_pp_gate.mu);
    }
    atomic_store(&g_slot_val[me], h);
}
static int prog_parts(const lrec *r) {
    uint32_t idx = (uint32_t)(r - g_recs);
    int heavy = g_rec_bytes[idx] >= VKPG_PREP_HEAVY_BYTES;
    int cur = atomic_fetch_add(&g_active, 1) + 1;
    int m = atomic_load(&g_max_active);
    while (cur > m && !atomic_compare_exchange_weak(&g_max_active, &m, cur)) {}
    if (heavy && cur != 1) atomic_fetch_add(&g_heavy_overlap, 1);
    usleep(heavy ? 20000 : 10000);
    if (heavy && atomic_load(&g_active) != 1) atomic_fetch_add(&g_heavy_overlap, 1);
    atomic_fetch_sub(&g_active, 1);
    atomic_fetch_add(&g_prog_calls, 1);
    return 1;
}

PP_MAIN

static void reset_state(uint32_t total, int slots, int gate_on) {
    memset(g_recs, 0, sizeof g_recs);
    for (uint32_t i = 0; i < total; i++) { g_recs[i].p.n = 1; g_recs[i].p.md[0][0] = (uint8_t)i; g_rec_bytes[i] = 32768; }
    g_pp_total = total;
    atomic_store(&g_pp_next, 0);
    atomic_store(&g_pp_left, UINT32_MAX);
    atomic_store(&g_pp_skip, 0);
    atomic_store(&g_pg_lowmem, 0);
    atomic_store(&g_pp_gate_on, gate_on);
    atomic_store(&g_pp_heavy, 0);
    atomic_store(&g_pp_made, 0);
    atomic_store(&g_prog_calls, 0);
    atomic_store(&g_active, 0);
    atomic_store(&g_max_active, 0);
    atomic_store(&g_heavy_overlap, 0);
    atomic_store(&g_slot_order_bad, 0);
    atomic_store(&g_mem_avail, 8192);
    atomic_store(&g_maps_cur, 1000);
    atomic_store(&g_cancel_in_maps, 0);
    vka_ppgate_reset(&g_pp_gate, slots);
    for (int i = 0; i < PP_MAXT; i++) { atomic_store(&g_pp_cur[i], UINT32_MAX); atomic_store(&g_slot_val[i], 0); }
}

int main(void) {
    /* 1. Production pp_main runs normal programs concurrently and heavy programs exclusively with proper pg_slot order */
    reset_state(8, 4, 1);
    g_rec_bytes[2] = 3301024;
    g_rec_bytes[5] = 2030816;
    pthread_t th[4];
    for (int i = 0; i < 4; i++) pthread_create(&th[i], NULL, pp_main, (void *)(intptr_t)i);
    for (int i = 0; i < 4; i++) pthread_join(th[i], NULL);
    assert(atomic_load(&g_prog_calls) == 8);
    assert(atomic_load(&g_pp_heavy) == 2);
    assert(atomic_load(&g_heavy_overlap) == 0);
    assert(atomic_load(&g_slot_order_bad) == 0);
    assert(atomic_load(&g_pp_left) == UINT32_MAX);

    /* 2. Cancellation arriving during plat_maps_count() stops before pg_slot / prog_parts and records g_pp_left */
    reset_state(2, 4, 1);
    g_rec_bytes[0] = 3301024;
    atomic_store(&g_cancel_in_maps, 1);
    pthread_create(&th[0], NULL, pp_main, (void *)(intptr_t)0);
    pthread_join(th[0], NULL);
    assert(atomic_load(&g_prog_calls) == 0);
    assert(atomic_load(&g_pp_left) == 0);
    assert(atomic_load(&g_slot_val[0]) == 0);
    assert(g_pp_gate.st.busy == 0 && g_pp_gate.st.heavy_busy == 0);

    /* 3. Maps over 75% budget stops before heavy compile and records g_pp_left */
    reset_state(2, 4, 1);
    g_rec_bytes[0] = 3301024;
    atomic_store(&g_maps_cur, 50000);
    pthread_create(&th[0], NULL, pp_main, (void *)(intptr_t)0);
    pthread_join(th[0], NULL);
    assert(atomic_load(&g_prog_calls) == 0);
    assert(atomic_load(&g_pg_lowmem) == 1);
    assert(atomic_load(&g_pp_left) == 0);
    assert(g_pp_gate.st.busy == 0 && g_pp_gate.st.heavy_busy == 0);

    /* 4. Cancellation during detached-prewarm quiescence wait stops cleanly before prog_parts */
    reset_state(2, 4, 1);
    g_rec_bytes[0] = 3301024;
    vka_pwq_pause(&g_pw_quiesce);
    g_pw_quiesce.in_build = 1;
    pthread_create(&th[0], NULL, pp_main, (void *)(intptr_t)0);
    usleep(15000);
    atomic_store(&g_pp_skip, 1);
    vka_pwq_wake(&g_pw_quiesce);
    pthread_join(th[0], NULL);
    g_pw_quiesce.in_build = 0;
    vka_pwq_resume(&g_pw_quiesce);
    assert(atomic_load(&g_prog_calls) == 0);
    assert(atomic_load(&g_pp_left) == 0);
    assert(g_pp_gate.st.busy == 0 && g_pp_gate.st.heavy_busy == 0);

    return 0;
}
'''


class PsoPrepHeavyGateTests(unittest.TestCase):
    def test_pp_main_heavy_serialization_and_cancellation(self):
        cc = shutil.which("clang") or shutil.which("cc")
        if not cc:
            self.skipTest("no C compiler")
        source = (ROOT / "engine/gfx/vk_android/vka_pso.c").read_text(encoding="utf-8")
        p0 = source.index("static void *pp_main(void *a) {")
        p1 = source.index("static void pp_mark(uint32_t upto)", p0)
        pp_main = source[p0:p1]
        with tempfile.TemporaryDirectory() as td:
            cpath = Path(td) / "test_pp_main.c"
            epath = Path(td) / "test_pp_main"
            cpath.write_text(HARNESS.replace("PP_MAIN", pp_main), encoding="utf-8")
            inc = str(ROOT / "engine/gfx/vk_android")
            subprocess.run(
                [cc, "-O1", "-g", "-Wall", "-Werror", "-Wno-unused-function",
                 "-fsanitize=address,undefined", f"-I{inc}", str(cpath), "-o", str(epath), "-lpthread"],
                check=True,
            )
            subprocess.run([str(epath)], check=True)


if __name__ == "__main__":
    unittest.main()
