"""Compute pipelines are made in the background on a phone with little free memory (engine/gfx/vk_android/vka_pso.c cq_main).

The whole of vka_pso.c is compiled as it is, with the real vka.h, and driven through the functions the replay calls: vka_cs_pipeline_frame, vka_gfx_pipeline and
vka_pso_waiting (and opt_queue, which the file calls for a linked pipeline). Its own threads do the work: the compute lane, the asynchronous threads, the optimizer.
The stand-ins are /proc/meminfo (its text, read by the real parser), the Vulkan driver (a pipeline takes as long as the test says, and counts the ones being made at
once) and the functions of other files that vka_pso.c calls.
"""
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CC = shutil.which('clang') or shutil.which('cc')   # (the app is built with clang)
# what no case reaches (the preparing step) is left out of the program, so a function only that calls needs no stand-in
DROP_UNUSED = '-Wl,-dead_strip' if sys.platform == 'darwin' else '-Wl,--gc-sections'

# engine/host/plat/plat.h builds on Android arm64 only: what vka_pso.c needs of it
PLAT_H = r'''
#pragma once
#include <pthread.h>
#include <signal.h>
#include <stddef.h>
#include <stdint.h>
#include <sys/types.h>
#include <time.h>
int plat_maps_count(int *max);
'''

VULKAN_ANDROID_H = r'''
#pragma once
typedef struct VkAndroidSurfaceCreateInfoKHR VkAndroidSurfaceCreateInfoKHR;
typedef VkResult (VKAPI_PTR *PFN_vkCreateAndroidSurfaceKHR)(VkInstance, const VkAndroidSurfaceCreateInfoKHR *, const VkAllocationCallbacks *, VkSurfaceKHR *);
'''

HARNESS = r'''
#ifndef _GNU_SOURCE
#define _GNU_SOURCE
#endif
#define _DARWIN_C_SOURCE
#include <pthread.h>
#include <stdatomic.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/types.h>
#include <time.h>
#include <unistd.h>
#ifdef __APPLE__
#define pthread_setname_np(t, n) ((void)0)
static inline pid_t gettid(void) { return (pid_t)pthread_mach_thread_np(pthread_self()); }
#endif

// /proc/meminfo as Linux writes it, MemAvailable the test's
static _Atomic int g_avail_mb;
static FILE *test_fopen(const char *path, const char *mode) {
    static _Thread_local char text[128];
    if (strcmp(path, "/proc/meminfo")) return fopen(path, mode);
    snprintf(text, sizeof text, "MemTotal:       11534336 kB\nMemFree:          204800 kB\nMemAvailable: %10d kB\nBuffers:            2048 kB\n", atomic_load(&g_avail_mb) * 1024);
    return fmemopen(text, strlen(text), "r");
}
#define fopen test_fopen
#ifndef __ANDROID__
#define __ANDROID__ 1   // (vka_tf.h declares what vka_pso.c calls for Android only)
#endif
#include "gfx/vk_android/vka_pso.c"
#undef fopen

// ---------- The rest of the host ----------
vka_dev V; vka_fns vk; _Atomic uint32_t vka_env_gen = 1; dm_game_profile_t g_profile; const uint8_t *dm_vk_prewarm_seed; size_t dm_vk_prewarm_seed_len;
double vka_env_slow(vka_envc *c, const char *key, double def) {
    const char *e = getenv(key); double v = e && *e ? strtod(e, NULL) : def;
    atomic_store(&c->v, v); atomic_store(&c->gen, atomic_load(&vka_env_gen)); return v;
}
double vka_env_opt_slow(vka_envc *c, const char *key, const char *opt, double def) { (void)c; (void)key; (void)opt; return def; }
uint64_t now_ns(void) { struct timespec t; clock_gettime(CLOCK_MONOTONIC, &t); return (uint64_t)t.tv_sec * 1000000000ull + (uint64_t)t.tv_nsec; }
int plat_maps_count(int *max) { *max = 65530; return 1000; }
void crash_set_wait_dump(void (*fn)(void)) { (void)fn; }
int vka_init(void) { return 1; }
uint64_t vka_fp_host(const char *who) { (void)who; return 0; }
int vka_fp_guest(void) { return 0; }
const char *vka_driver_tag(void) { return NULL; }
int vka_classic_rp(void) { return 0; }
VkRenderPass vka_rp_compat(const VkFormat *cf, uint32_t n, VkFormat df, VkFormat sf, uint32_t samples) { (void)cf; (void)n; (void)df; (void)sf; (void)samples; return VK_NULL_HANDLE; }
int vka_depth_zero(void) { return 0; }
VkDescriptorSetLayout vka_bindless_layout(void) { return VK_NULL_HANDLE; }
VkDescriptorSetLayout vka_pfb_layout(void) { return VK_NULL_HANDLE; }
void vka_tex_bindless_ready(void) {}
vka_shader *vka_inst_variant(vka_shader *s, uint32_t binding) { (void)s; (void)binding; return NULL; }
int vka_memu_vs_feeds(struct vka_shader *vs, struct vka_shader *fs) { (void)vs; (void)fs; return 1; }
int vka_tf_is_variant(const vka_shader *v) { (void)v; return 0; }
int vka_tf_layout_of(const vka_shader *v, vka_tf_layout *L) { (void)v; (void)L; return 0; }
vka_shader *vka_tf_learned(vka_shader *s, const vka_tf_layout *L) { (void)s; (void)L; return NULL; }
const dmsh_vk_module *vka_shlib_module(const vka_shlib *L, const dmsh_vk_entry *e, int variant) { (void)L; (void)e; (void)variant; return NULL; }
vka_shader *vka_shader_by_key(uint64_t key) { (void)key; return NULL; }
int vka_shaders_by_keys(const uint8_t md[6][8], unsigned n, vka_shader *sh[VKA_NSTAGE]) { (void)md; (void)n; (void)sh; return 0; }
uint64_t vka_shader_content(uint64_t key) { (void)key; return 0; }
uint64_t vka_shader_lib_id(void) { return 0; }
int vka_shader_lib_stage_keys(int stage, uint64_t *out, int max) { (void)stage; (void)out; (void)max; return -1; }
vka_pck_ent *vka_shader_made(size_t *n) { *n = 0; return NULL; }
int vka_shader_memu_key(uint64_t key) { (void)key; return 0; }
int vka_shader_variant_key(uint64_t key) { (void)key; return 0; }
size_t vka_shader_drop_modules(void) { return 0; }
int vka_shader_centroid_loc(uint64_t key) { (void)key; return -1; }
uint32_t vka_shader_sg_pin(int stage) { (void)stage; return 0; }
int vka_shader_tex_range(const vka_shader *s) { (void)s; return -1; }
// a shader's module: the test's shaders have one each
VkShaderModule vka_shader_module(vka_shader *s, int variant) { (void)variant; return (VkShaderModule)s; }
VkShaderModule vka_shader_cs_module(vka_shader *s) { return (VkShaderModule)s; }
VkShaderModule vka_shader_pfb_pick(VkShaderModule m, int a2c, int alpha_func) { (void)a2c; (void)alpha_func; return m; }
VkShaderModule vka_shader_img_module(vka_shader *s, uint64_t u, uint64_t i, uint64_t f, uint64_t h4, uint64_t h2) { (void)s; (void)u; (void)i; (void)f; (void)h4; (void)h2; return VK_NULL_HANDLE; }
VkShaderModule vka_shader_spec_module(vka_shader *s, int gl) { (void)s; (void)gl; return VK_NULL_HANDLE; }
VkShaderModule vka_shader_gs_module(vka_shader *s) { (void)s; return VK_NULL_HANDLE; }
VkShaderModule vka_shader_gs_link_module(vka_shader *gs, vka_shader *vs, vka_shader *fs, int claim) { (void)gs; (void)vs; (void)fs; (void)claim; return VK_NULL_HANDLE; }
VkShaderModule vka_shader_fout_module(vka_shader *s, uint32_t u, uint32_t i) { (void)s; (void)u; (void)i; return VK_NULL_HANDLE; }
VkShaderModule vka_shader_vin_module(vka_shader *s, uint32_t u, uint32_t i) { (void)s; (void)u; (void)i; return VK_NULL_HANDLE; }
VkShaderModule vka_shader_tex_module(vka_shader *s, const vka_texmod_key *k) { (void)s; (void)k; return VK_NULL_HANDLE; }

// ---------- The driver ----------
static const int DEADLINE_S = 20;   // for what takes well under a second
static pthread_mutex_t t_mu = PTHREAD_MUTEX_INITIALIZER; static pthread_cond_t t_cv = PTHREAD_COND_INITIALIZER;
static int t_open, t_most, t_made[2], t_hold, t_pair;   // builds being made, the most at once, those done (compute, graphics); t_hold: they stay open; t_pair: until two are
static void deadline(struct timespec *ts, int s) { clock_gettime(CLOCK_REALTIME, ts); ts->tv_sec += s; }
static VkResult compile(int graphics, VkPipelineCreateFlags fl, VkPipeline *out) {
    static _Atomic uintptr_t next = 1; *out = VK_NULL_HANDLE;
    if (fl & VK_PIPELINE_CREATE_FAIL_ON_PIPELINE_COMPILE_REQUIRED_BIT) return VK_PIPELINE_COMPILE_REQUIRED;   // the driver's cache holds nothing
    pthread_mutex_lock(&t_mu);
    if (++t_open > t_most) t_most = t_open;
    pthread_cond_broadcast(&t_cv);
    struct timespec ts; deadline(&ts, DEADLINE_S);
    while (t_hold || (t_pair && t_most < 2)) if (pthread_cond_timedwait(&t_cv, &t_mu, &ts)) break;
    pthread_mutex_unlock(&t_mu);
    usleep(50000);   // long enough for a second build to come in beside it
    pthread_mutex_lock(&t_mu); t_open--; t_made[graphics]++; pthread_cond_broadcast(&t_cv); pthread_mutex_unlock(&t_mu);
    *out = (VkPipeline)atomic_fetch_add(&next, 1); return VK_SUCCESS;
}
static VkResult d_compute(VkDevice d, VkPipelineCache c, uint32_t n, const VkComputePipelineCreateInfo *i, const VkAllocationCallbacks *a, VkPipeline *p) { (void)d; (void)c; (void)n; (void)a; return compile(0, i->flags, p); }
static VkResult d_graphics(VkDevice d, VkPipelineCache c, uint32_t n, const VkGraphicsPipelineCreateInfo *i, const VkAllocationCallbacks *a, VkPipeline *p) { (void)d; (void)c; (void)n; (void)a; return compile(1, i->flags, p); }
static VkResult d_cache(VkDevice d, const VkPipelineCacheCreateInfo *i, const VkAllocationCallbacks *a, VkPipelineCache *p) { (void)d; (void)i; (void)a; *p = (VkPipelineCache)&t_mu; return VK_SUCCESS; }

// ---------- The cases ----------
static dmsh_vk_entry t_ce = {.stage = DMSH_VK_STAGE_CS}, t_ve = {.stage = DMSH_VK_STAGE_VS}; static vka_shader t_cs[32], t_vs[32]; static vka_layout t_lay; static int t_ncs, t_nvs;
static void dispatches(int n) {   // n compute shaders no dispatch used before
    for (; n--; t_ncs++) { t_cs[t_ncs] = (vka_shader){.key = 0xc500 + (uint64_t)t_ncs, .e = &t_ce}; if (vka_cs_pipeline_frame(&t_cs[t_ncs], &t_lay, 1)) abort(); }
}
static void draws(int n) {   // n vertex shaders no draw used before
    for (; n--; t_nvs++) { vka_shader *sh[VKA_NSTAGE] = {&t_vs[t_nvs]}; vka_gkey k = {0}; t_vs[t_nvs] = (vka_shader){.key = 0x5500 + (uint64_t)t_nvs, .e = &t_ve}; if (vka_gfx_pipeline(sh, &t_lay, &k)) abort(); }
}
static void linked_draw(void) {   // a pipeline linked from parts, its optimized twin asked for
    static gval g = {.linked = 1}; vka_shader *sh[VKA_NSTAGE] = {&t_vs[31]}; vka_gkey k = {0};
    t_vs[31] = (vka_shader){.key = 0x55ff, .e = &t_ve}; g.p = (VkPipeline)&g; opt_queue(&g, sh, &t_lay, &k);
}
static void settle(int cs, int gfx) {   // until that many are done and nothing waits, or the deadline
    for (uint64_t t0 = now_ns(); now_ns() - t0 < (uint64_t)DEADLINE_S * 1000000000ull; usleep(2000)) {
        pthread_mutex_lock(&t_mu); int done = t_made[0] >= cs && t_made[1] >= gfx; pthread_mutex_unlock(&t_mu);
        if (done && !vka_pso_waiting() && !atomic_load(&g_opt_waiting)) return;
    }
}
static int g_bad;
static void expect(const char *what, int got, int want) { printf("  %-58s %d%s\n", what, got, got == want ? "" : "   WRONG"); if (got != want) { printf("  %-58s %d\n", "  expected", want); g_bad = 1; } }
static void mem(int mb) { atomic_store(&g_avail_mb, mb); printf("MemAvailable %d MiB\n", mb); }
static void open_now(int n) {   // until n builds are being made
    struct timespec ts; deadline(&ts, DEADLINE_S); pthread_mutex_lock(&t_mu); while (t_open < n) if (pthread_cond_timedwait(&t_cv, &t_mu, &ts)) break; pthread_mutex_unlock(&t_mu);
}
static void hold(int on, int pair) { pthread_mutex_lock(&t_mu); t_hold = on; t_pair = pair; t_most = t_open; pthread_cond_broadcast(&t_cv); pthread_mutex_unlock(&t_mu); }
static _Atomic int g_back; static _Atomic uintptr_t g_got;
static void *replay(void *a) { atomic_store(&g_got, (uintptr_t)vka_cs_pipeline_frame(a, &t_lay, 0)); atomic_store(&g_back, 1); return NULL; }

int main(int argc, char **argv) {
    const char *t = argc > 1 ? argv[1] : "";
    alarm(170); setvbuf(stdout, NULL, _IOLBF, 0);
    setenv("DM_VK_PSO_ASYNC", "2", 1); setenv("DM_VK_PCACHE", "0", 1); setenv("DM_VK_CS_WARM", "0", 1); setenv("DM_TEMP", "", 1); setenv("HOME", "", 1);   // no file kept
    V.cache_ctl = 1; V.driver_id = VK_DRIVER_ID_QUALCOMM_PROPRIETARY;   // (not Turnip, which has one slot whatever the memory)
    vk.vkCreateComputePipelines = d_compute; vk.vkCreateGraphicsPipelines = d_graphics; vk.vkCreatePipelineCache = d_cache;
    if (!strcmp(t, "enough")) {   // room for the lane: two compute builds at once
        mem(1500); hold(0, 1); dispatches(8); linked_draw(); settle(8, 1);
        expect("compute pipelines made, of 8", t_made[0], 8); expect("compute builds at once, at most", t_most, 2);
        expect("pipelines still waiting", vka_pso_waiting(), 0); expect("optimized twins made, of 1", t_made[1], 1);
    } else if (!strcmp(t, "low")) {   // under the lane's mark for the whole run, draws' pipelines missing too
        mem(996); dispatches(8); draws(4); linked_draw(); settle(8, 5);
        expect("compute pipelines made, of 8", t_made[0], 8); expect("draws' pipelines and optimized twins made, of 5", t_made[1], 5);
        expect("builds at once, compute and graphics, at most", t_most, 1); expect("pipelines still waiting", vka_pso_waiting(), 0);
    } else if (!strcmp(t, "wait")) {   // the replay waits for a pipeline the lane has
        mem(996); dispatches(1); pthread_t th; pthread_create(&th, NULL, replay, &t_cs[0]); pthread_detach(th);
        for (int i = 0; i < DEADLINE_S * 100 && !atomic_load(&g_back); i++) usleep(10000);
        expect("the dispatch that may not be skipped came back", atomic_load(&g_back), 1); expect("with its pipeline", atomic_load(&g_got) != 0, 1);
    } else if (!strcmp(t, "crossed")) {   // the mark crossed down while two builds are open, then up again
        mem(1500); hold(1, 0); dispatches(2); open_now(2); expect("compute builds open", t_open, 2);
        mem(996); dispatches(6); pthread_mutex_lock(&t_mu); t_hold = 0; pthread_cond_broadcast(&t_cv); while (t_made[0] < 2) pthread_cond_wait(&t_cv, &t_mu); t_most = t_open; pthread_mutex_unlock(&t_mu);
        settle(8, 0); expect("compute pipelines made, of 8", t_made[0], 8); expect("builds at once after the two, at most", t_most, 1); expect("pipelines still waiting", vka_pso_waiting(), 0);
        if (g_bad) return 1;
        mem(1500); hold(0, 1); dispatches(4); settle(12, 0);
        expect("compute pipelines made, of 12", t_made[0], 12); expect("compute builds at once, at most", t_most, 2); expect("pipelines still waiting", vka_pso_waiting(), 0);
    } else return 2;
    fflush(stdout);
    _exit(g_bad);   // (the file's threads run for the process's life)
}
'''


@unittest.skipUnless(CC, 'needs a C compiler')
class ComputeLaneLowMemoryTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        tmp = tempfile.TemporaryDirectory(prefix='compute-lane-')
        cls.addClassCleanup(tmp.cleanup)
        cls.dir = d = Path(tmp.name)
        # the sources where vka_pso.c's includes expect them, engine/host/plat/plat.h and Android's headers replaced
        for sub in ('gfx/vk_android', 'gfx/nvn', 'host', 'peanuts'):
            (d / sub).mkdir(parents=True)
            for h in (ROOT / 'engine' / sub).glob('*.h'):
                shutil.copy(h, d / sub)
        shutil.copy(ROOT / 'engine/gfx/vk_android/vka_pso.c', d / 'gfx/vk_android')
        for name, text in (('host/plat/plat.h', PLAT_H), ('include/android/native_window.h', 'typedef struct ANativeWindow ANativeWindow;\n'),
                           ('include/vulkan/vulkan_android.h', VULKAN_ANDROID_H), ('harness.c', HARNESS)):
            (d / name).parent.mkdir(parents=True, exist_ok=True)
            (d / name).write_text(text)
        shutil.copy(ROOT / 'engine/host/plat/plat_guestmap.h', d / 'host/plat')
        shutil.copy(ROOT / 'engine/peanuts/profile/game_profile_generic.h', d / 'include/game_profile.h')
        shutil.copy(ROOT / 'engine/peanuts/profile/vk_prewarm_seed_generic.h', d / 'include/vk_prewarm_seed.h')
        cmd = [CC, '-std=gnu11', '-O1', '-g', '-w', '-pthread', '-ffunction-sections', DROP_UNUSED, '-I', str(d / 'include'), '-I', str(d), '-I', str(ROOT / 'engine/peanuts/profile'),
               '-I', str(ROOT / 'engine/gfx/nvn/include'), '-I', str(ROOT / 'third_party/vulkan-headers/include'), '-o', str(d / 'harness'), str(d / 'harness.c'), '-lm']
        r = subprocess.run(cmd, capture_output=True, text=True)
        if r.returncode:
            raise AssertionError(r.stderr[-4000:])

    def run_case(self, name):
        r = subprocess.run([str(self.dir / 'harness'), name], cwd=self.dir, capture_output=True, text=True, timeout=180)
        self.assertEqual(r.returncode, 0, f'{name}\n{r.stdout}{r.stderr[-1500:]}')

    def test_two_at_once_with_enough_memory(self):
        self.run_case('enough')

    def test_one_at_a_time_with_little_memory(self):
        self.run_case('low')

    def test_a_dispatch_that_waits_gets_its_pipeline_with_little_memory(self):
        self.run_case('wait')

    def test_memory_falls_and_comes_back(self):
        self.run_case('crossed')


if __name__ == '__main__':
    unittest.main()
