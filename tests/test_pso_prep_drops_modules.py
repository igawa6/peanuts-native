"""The preparing step (engine/gfx/vk_android/vka_pso.c pp_prepare) gives its shader modules back while it runs, and never one that a thread hands to the driver.

The step's own code and the shader modules' (vka_shader.c) run here over a driver made of counters: it adds up the SPIR-V of the live modules, and a compile looks
at every module it was given when it starts and when it ends, so one destroyed meanwhile is seen."""
from pathlib import Path
import re
import shutil
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
VK = ROOT / 'engine/gfx/vk_android'

HARNESS = r'''
#define VK_NO_PROTOTYPES
#include <vulkan/vulkan_core.h>
#include <pthread.h>
#include <sched.h>
#include <stdarg.h>
#include <stdatomic.h>
#include <stddef.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>
#include "vka_psogate.h"
#include "vka_psoguard.h"
#include "vka_pwquiesce.h"
#define pthread_setname_np(...) ((void)0)
#define MODULE_BYTES 75000   /* the mean of Super Mario Odyssey's modules */
#define FAIL(...) do { printf("FAIL: " __VA_ARGS__); printf("\n"); fflush(stdout); _Exit(3); } while (0)

/* ---- the driver: a module is alive or destroyed, and its bytes count while it is alive ---- */
typedef struct { int alive; size_t bytes; } module;
enum { MAXMOD = 400000 };
static module g_mod[MAXMOD]; static _Atomic uint32_t g_nmod; static _Atomic uint64_t g_live, g_peak;
static VkResult VKAPI_CALL make_module(VkDevice d, const VkShaderModuleCreateInfo *ci, const VkAllocationCallbacks *a, VkShaderModule *out) {
    (void)d; (void)a;
    uint32_t i = atomic_fetch_add(&g_nmod, 1); if (i >= MAXMOD) FAIL("too many modules");
    g_mod[i].alive = 1; g_mod[i].bytes = ci->codeSize;
    uint64_t now = atomic_fetch_add(&g_live, ci->codeSize) + ci->codeSize, p = atomic_load(&g_peak);
    while (now > p && !atomic_compare_exchange_weak(&g_peak, &p, now)) {}
    *out = (VkShaderModule)(uintptr_t)&g_mod[i]; return VK_SUCCESS;
}
static void VKAPI_CALL destroy_module(VkDevice d, VkShaderModule m, const VkAllocationCallbacks *a) {
    (void)d; (void)a; module *x = (module *)(uintptr_t)m;
    if (!x->alive) FAIL("a module destroyed twice");
    x->alive = 0; atomic_fetch_sub(&g_live, x->bytes);
}
static struct { PFN_vkCreateShaderModule vkCreateShaderModule; PFN_vkDestroyShaderModule vkDestroyShaderModule; } vk = {make_module, destroy_module};
static struct { VkDevice dev; int vin_dyn; } V;

/* ---- the clock: a poll of the step gives its threads the programs they compile until the next one (0: they run freely) ---- */
static pthread_mutex_t T = PTHREAD_MUTEX_INITIALIZER; static pthread_cond_t Tc = PTHREAD_COND_INITIALIZER;
static int t_per_poll, t_left, t_used, t_total, t_polls;
static void a_moment(long us) { struct timespec ts = {0, us * 1000}; nanosleep(&ts, NULL); }
static void poll_wait(unsigned us) {
    (void)us;
    if (!t_per_poll) { a_moment(20); return; }
    pthread_mutex_lock(&T);
    t_polls++; t_left = t_per_poll; pthread_cond_broadcast(&Tc);
    while (t_left > 0 && t_used < t_total) pthread_cond_wait(&Tc, &T);
    int over = t_used >= t_total;
    pthread_mutex_unlock(&T);
    if (over) a_moment(100);
}
#define usleep poll_wait
static void compile_time(void) {
    if (!t_per_poll) { sched_yield(); return; }
    pthread_mutex_lock(&T);
    while (!t_left) pthread_cond_wait(&Tc, &T);
    t_left--; t_used++; if (!t_left || t_used == t_total) pthread_cond_broadcast(&Tc);
    pthread_mutex_unlock(&T);
}

/* ---- what the step's code uses ---- */
static char g_log[512];
static void VLOG(const char *f, ...) { va_list ap; va_start(ap, f); vsnprintf(g_log, sizeof g_log, f, ap); va_end(ap); }
static void VRED(const char *f, ...) { va_list ap; va_start(ap, f); vprintf(f, ap); va_end(ap); FAIL("a red line"); }
#define VRED_ONCE VRED
static int VKA_ENV(const char *n, int def) { (void)n; return def; }
#define VKA_NSTAGE 8
enum { DMSH_VK_MOD_BASE = 0, DMSH_VK_MOD_UINT_MIXED = 2, VKA_MOD_CENTROID_INPUT = 9, VKA_FS_RETYPE = 100, GPL_SHADERS = 1 };
typedef struct { int unused; } vka_shlib;
typedef struct { int unused; } dmsh_vk_entry;
typedef struct { int variant; } dmsh_vk_module;
typedef struct vka_shader {
    uint64_t key; const dmsh_vk_entry *e; const vka_shlib *lib; VkShaderModule mods[VKA_MOD_CENTROID_INPUT + 1];
    void *vin, *fout, *img, *tex, *gslink; VkShaderModule gs_claim, frz[2]; int held;
} vka_shader;
static const dmsh_vk_module g_base = {DMSH_VK_MOD_BASE};
static const dmsh_vk_module *vka_shlib_module(const vka_shlib *L, const dmsh_vk_entry *e, int v) { (void)L; (void)e; (void)v; return &g_base; }
static uint32_t *lib_words(const vka_shlib *L, const dmsh_vk_entry *e, const dmsh_vk_module *m, size_t *nb, char *err, size_t n) {
    (void)L; (void)e; (void)m; (void)err; (void)n; *nb = MODULE_BYTES; return calloc(5, 4);
}
static int centroid_input(uint32_t **w, size_t *nb, uint32_t loc) { (void)w; (void)nb; (void)loc; return 0; }
static int vka_shader_centroid_loc(uint64_t key) { (void)key; return -1; }
static int vka_spv_fout_comps(const uint32_t *w, size_t n, uint8_t c[8]) { (void)w; (void)n; (void)c; return 0; }
static void prep_words(const dmsh_vk_entry *e, uint64_t key, uint32_t **w, size_t *nb) { (void)e; (void)key; (void)w; (void)nb; }

static _Atomic size_t g_mod_bytes;
#define g_mu shader_mu
static pthread_mutex_t shader_mu = PTHREAD_MUTEX_INITIALIZER;
@SHADERS@
/* as vka_shader_make: the module made without the lock, the shader put into the table with it */
static vka_shader *shader_get(uint32_t i) {
    pthread_mutex_lock(&g_mu); vka_shader *s = g_sh[i].sh; pthread_mutex_unlock(&g_mu);
    if (s) return s;
    static const dmsh_vk_entry e; static const vka_shlib L; const char *why = NULL; char err[256];
    s = calloc(1, sizeof *s); s->key = i + 1; s->e = &e; s->lib = &L; s->mods[0] = spv_module(&L, &e, &g_base, s->key, &why, err, sizeof err, NULL, DMSH_VK_MOD_BASE);
    pthread_mutex_lock(&g_mu);
    if (g_sh[i].sh) { vk.vkDestroyShaderModule(V.dev, s->mods[0], NULL); free(s); s = g_sh[i].sh; }
    else { g_sh[i].sh = s; g_sh[i].key = s->key; g_shn++; }
    pthread_mutex_unlock(&g_mu);
    return s;
}
#undef g_mu

typedef struct { uint8_t md[6][8]; uint8_t n, fs_variant, alpha_func, a2c, samples, depth_clamp, poly_mode, pad; uint32_t vin_u, vin_s; } prec;
typedef struct { prec p; uint64_t tex_u[5], tex_s[5]; } lrec;
typedef struct { uint8_t fs_variant, alpha_func, a2c, samples, depth_clamp, poly_mode, gl_depth, topo, vin_static, patch_cp; uint32_t vin_u, vin_s; uint64_t tex_u[5], tex_s[5]; } vka_gkey;
typedef struct { int unused; } vka_layout;
typedef struct { VkShaderModule m[VKA_NSTAGE]; } pstate;
static lrec *g_pairs, *g_learn; static size_t g_npairs, g_nlearn; static _Atomic uint32_t g_pairs_done, g_learn_done;
static uint32_t md_get(const uint8_t *m) { return (uint32_t)m[0] | (uint32_t)m[1] << 8 | (uint32_t)m[2] << 16; }
static void md_put(uint8_t *m, uint32_t v) { m[0] = (uint8_t)v; m[1] = (uint8_t)(v >> 8); m[2] = (uint8_t)(v >> 16); }
static int vka_shaders_by_keys(const uint8_t md[6][8], unsigned n, vka_shader *sh[VKA_NSTAGE]) { for (unsigned i = 0; i < n; i++) sh[i] = shader_get(md_get(md[i])); return 1; }
static int vka_layout_of(vka_shader *const sh[VKA_NSTAGE], int compute, vka_layout *o) { (void)sh; (void)compute; o->unused = 0; return 1; }
static int pstate_fill(pstate *P, vka_shader *const sh[VKA_NSTAGE], const vka_layout *l, const vka_gkey *k) {
    (void)l; (void)k; memset(P, 0, sizeof *P);
    for (int i = 0; i < VKA_NSTAGE; i++) if (sh[i] && !(P->m[i] = vka_shader_module((vka_shader *)sh[i], DMSH_VK_MOD_BASE))) return 0;
    return 1;
}
static void modules_alive(const pstate *P, const char *when) { for (int i = 0; i < VKA_NSTAGE; i++) if (P->m[i] && !((module *)(uintptr_t)P->m[i])->alive) FAIL("the driver has a destroyed module at the %s of a compile", when); }
static VkPipeline gpl_link(pstate *P, const vka_gkey *k, int how) { (void)k; (void)how; modules_alive(P, "start"); compile_time(); modules_alive(P, "end"); return (VkPipeline)(uintptr_t)1; }

static _Atomic int g_prep_depth_zero, g_pp_skip, g_pg_lowmem, g_pw_processed, g_pw_start_total; static vka_pwq g_pw_quiesce = VKA_PWQ_INIT;
static void *g_pcl = &g_pcl; static char g_pcl_path[8] = "parts"; static pthread_mutex_t g_save_mu = PTHREAD_MUTEX_INITIALIZER, g_mu = PTHREAD_MUTEX_INITIALIZER;
static struct { int n; } g_lib[4]; enum { L_PRE = 1, L_FS = 2, L_PREFS = 3 };
static _Atomic uint64_t g_pp_made, g_pp_quick, g_pp_none, g_pp_ns; static _Atomic uint32_t g_pg_skipped;
static uint64_t g_pg_skip[VKPG_SKIP_MAX]; static size_t g_pg_nskip; static uint64_t g_pg_floor;
static void pg_slot(int me, uint64_t h) { (void)me; (void)h; }
static void pg_open(void) {}
static void pc_open(void) {}
static void pcl_save(int force) { (void)force; }
static int gpl_on(void) { return 1; }
static int vka_init(void) { return 1; }
static int vka_classic_rp(void) { return 0; }
static void vka_fp_host(const char *n) { (void)n; }
static uint64_t now_ns(void) { return 0; }
static uint64_t mem_avail_mb(void) { return 100000; }
static int plat_maps_count(int *mx) { *mx = 0; return -1; }
static uint64_t lrec_hash(const lrec *r) { return md_get(r->p.md[0]); }
@STEP@

/* a prewarm thread inside a build when the step starts: it holds nothing, so no module may go until it is out */
static _Atomic int b_in; static int b_gone;
static void *prewarm_thread(void *a) {
    (void)a; pstate P = {{0}}; vka_pwq_worker_enter(&g_pw_quiesce, NULL);
    P.m[0] = vka_shader_module(shader_get(0), DMSH_VK_MOD_BASE); atomic_store(&b_in, 1);
    pthread_mutex_lock(&T); while (t_polls < 20) { pthread_mutex_unlock(&T); a_moment(100); pthread_mutex_lock(&T); } pthread_mutex_unlock(&T);
    modules_alive(&P, "end");
    pthread_mutex_lock(&shader_mu); for (size_t i = 0; i < g_shcap; i++) if (g_sh[i].sh && !g_sh[i].sh->mods[DMSH_VK_MOD_BASE]) b_gone++; pthread_mutex_unlock(&shader_mu);
    vka_pwq_worker_leave(&g_pw_quiesce); return NULL;
}

int main(int argc, char **argv) {
    if (argc != 5) return 2;
    uint32_t n = (uint32_t)atoi(argv[1]); t_per_poll = atoi(argv[2]); t_total = (int)n;
    int prewarm = !strcmp(argv[3], "prewarm"), kept = !strcmp(argv[3], "kept"); uint32_t shared = (uint32_t)atoi(argv[4]);
    /* each vertex shader in 3 programs that follow each other and each pixel shader in 2; shared: all from that many of each, so the threads meet at the same ones */
    uint32_t nv = shared ? shared : n / 3 + 1, nf = shared ? shared : n / 2 + 1;
    g_shcap = nv + nf; g_sh = calloc(g_shcap, sizeof *g_sh); g_npairs = n; g_pairs = calloc(n, sizeof *g_pairs);
    for (uint32_t i = 0; i < n; i++) { g_pairs[i].p.n = 2; md_put(g_pairs[i].p.md[0], (i / 3) % nv); md_put(g_pairs[i].p.md[1], nv + (i / 2) % nf); }
    if (kept) g_lib[L_FS].n = 1;
    pthread_t b; if (prewarm) { pthread_create(&b, NULL, prewarm_thread, NULL); while (!atomic_load(&b_in)) a_moment(100); }
    pp_prepare();
    if (prewarm) { pthread_join(b, NULL); if (b_gone) FAIL("%d modules dropped while a prewarm thread was in a build", b_gone); }
    const char *w = strstr(g_log, "refused;"); unsigned long long dropped = 0; if (!w || !(w = strrchr(g_log, ';')) || sscanf(w, "; %llu shader modules", &dropped) != 1) FAIL("log: %s", g_log);
    printf("made %llu of %u programs, %zu shaders; modules: peak %llu MiB, %llu left, %llu dropped\n", (unsigned long long)atomic_load(&g_pp_made), n, g_shn,
           (unsigned long long)(atomic_load(&g_peak) >> 20), (unsigned long long)(atomic_load(&g_live) / MODULE_BYTES), dropped);
    return atomic_load(&g_pp_made) == n ? 0 : 4;
}
'''


def cut(text, start, end):
    at = text.index(start)
    return text[at:text.index(end, at) + (len(end) if end == '\n}\n' else 0)]


def harness(budget_mb=None, hold=True):
    pso, shader = (VK / 'vka_pso.c').read_text(encoding='utf-8'), (VK / 'vka_shader.c').read_text(encoding='utf-8')
    shaders = [cut(shader, 'typedef struct { uint64_t key; vka_shader *sh; const vka_shlib *lib; } shent;', 'static size_t hslot('),
               cut(shader, 'static VkShaderModule spv_module(', '\n}\n'),
               cut(shader, 'VkShaderModule vka_shader_module(vka_shader *s, int variant) {', '\n}\n')]
    parts = cut(pso, 'static int prog_parts(const lrec *lr) {', '\n}\n')
    if not hold:
        parts = re.sub(r'(?m)^\s*vka_shader_hold\(.*\n', '', parts)
    step = [parts, cut(pso, '#define PP_MAXT 8', '// The guard (vka_psoguard.h)'),
            cut(pso, 'static void *pp_main(void *a) {', '// The programs the game sets (nvnProgramSetShaders)')]
    text = '\n'.join(step)
    if budget_mb is not None:
        text = re.sub(r'PP_MODS_MB = \d+', f'PP_MODS_MB = {budget_mb}', text)
    return HARNESS.replace('@SHADERS@', '\n'.join(shaders)).replace('@STEP@', text)


@unittest.skipUnless(shutil.which('cc'), 'C compiler required')
class PrepDropsModules(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(prefix='peanuts-prep-modules-')
        self.addCleanup(self.tmp.cleanup)
        self.dir = Path(self.tmp.name)

    def build(self, name, text, *flags):
        src, exe = self.dir / f'{name}.c', self.dir / name
        src.write_text(text, encoding='utf-8')
        r = subprocess.run(['cc', '-std=gnu11', '-O1', '-g', '-Wall', '-Wno-unused-function', '-Wno-unused-variable', '-Wno-parentheses', '-I' + str(VK),
                            '-I' + str(ROOT / 'third_party/vulkan-headers/include'), *flags, str(src), '-o', str(exe), '-pthread'], capture_output=True, text=True)
        return exe if r.returncode == 0 else self.fail(r.stderr[-4000:])

    def run_step(self, exe, programs, per_poll, mode='step', shared=0):
        r = subprocess.run([str(exe), str(programs), str(per_poll), mode, str(shared)], capture_output=True, text=True, timeout=300)
        out = r.stdout + r.stderr
        return r.returncode, out, [int(x) for x in re.findall(r'\d+', out)] if r.returncode == 0 else []

    def test_live_modules_stay_within_a_budget(self):
        # 20,000 programs of 16,667 shaders, 267 programs a poll (3 ms each on 4 threads): 1.2 GiB of modules if all are kept
        rc, out, v = self.run_step(self.build('step', harness()), 20000, 267)
        self.assertEqual(rc, 0, out)
        made, _, shaders, peak, left, dropped = v
        self.assertEqual((made, shaders, left), (20000, 16667, 0), out)
        self.assertGreaterEqual(dropped, shaders, out)
        self.assertLess(peak, 256 + 32, out)   # the budget and what is made between two polls

    def test_no_drop_while_a_module_is_in_use_elsewhere(self):
        exe = self.build('small', harness(budget_mb=1), '-fsanitize=address,undefined')
        rc, out, v = self.run_step(exe, 3000, 32, 'prewarm')   # (the harness fails when one goes while the thread is in its build)
        self.assertEqual(rc, 0, out)
        self.assertEqual(v[4], 0, out)
        rc, out, v = self.run_step(exe, 3000, 32, 'kept')      # a pipeline library is found by its modules' handles: none may be used again for another
        self.assertEqual(rc, 0, out)
        self.assertEqual(v[5], 0, out)

    def test_a_module_the_driver_has_is_not_dropped(self):
        # a drop at every poll, each with the threads inside a compile
        exe = self.build('hold', harness(budget_mb=1), '-fsanitize=address,undefined')
        for shared in (0, 40):
            rc, out, v = self.run_step(exe, 3000, 32, shared=shared)
            self.assertEqual((rc, v[4:5]), (0, [0]), out)
            self.assertLess(v[3], 16, out)
        self.assertGreater(v[5], v[2], out)   # (the 80 shared shaders: dropped and made again)
        rc, out, _ = self.run_step(self.build('nohold', harness(budget_mb=1, hold=False)), 3000, 32)
        self.assertEqual(rc, 3, 'the check itself: without the hold a destroyed module must be seen\n' + out)
        self.assertIn('destroyed module', out)

    def test_threads(self):
        probe = self.dir / 'probe.c'
        probe.write_text('int main(void) { return 0; }\n')
        ok = subprocess.run(['cc', '-fsanitize=thread', str(probe), '-o', str(self.dir / 'probe')], capture_output=True).returncode == 0
        if not ok or subprocess.run([str(self.dir / 'probe')], capture_output=True).returncode:
            self.skipTest('no ThreadSanitizer here')
        exe = self.build('tsan', harness(budget_mb=1), '-fsanitize=thread')
        for per_poll, shared in ((32, 0), (32, 40), (0, 40)):   # 0: the threads and the drops run freely
            rc, out, v = self.run_step(exe, 3000, per_poll, shared=shared)
            self.assertNotIn('ThreadSanitizer', out)
            self.assertEqual((rc, v[4:5]), (0, [0]), out)


if __name__ == '__main__':
    unittest.main()
