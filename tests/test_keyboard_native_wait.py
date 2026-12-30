"""The software keyboard's input box and a stop of the game's threads (engine/host/android/input_android.c android_text_input). While the player types, the game thread
that opened the keyboard waits in host code. A game that pauses its threads for a moment meanwhile (Unity's garbage collector, SetThreadActivity), the companion's stop of all
threads (dm_guest_stop_all) and a thread of the same core that woke the one in the box have to go on at once, not when the player closes the keyboard.

hle_thread.c, hle_swkbd.c, input_android.c, input_map.c and front_android.c are compiled whole and as they are, as if for Android arm64. The game's threads are real ones,
made with CreateThread and StartThread, and they open the keyboard through the host's nn::swkbd functions. The test's own: the launcher's box (it blocks its caller, as
nxlaunch.c's text_input does, until the test's player presses OK, after 5 s at the latest), the host's big stack (its answer dm_bigstack_guest_ctx, given to a call that
hle_swkbd.c declares HLE_FORCE_BIG, and to no other), the Android headers and the few functions of other files these paths call. The linker drops the rest.
Skipped without a C compiler."""
from pathlib import Path
import os
import shutil
import subprocess
import sys
import tempfile
import unittest

REPO = Path(__file__).resolve().parents[1]
HOST = REPO / 'engine/host'
GAME = '0100000000010000'   # any profile does: dm.h wants a game's constants

HEADERS = {   # what input_android.c and front_android.c name of Android's headers; none of it runs here
    'android/looper.h': '''
typedef struct ALooper ALooper;
enum { ALOOPER_PREPARE_ALLOW_NON_CALLBACKS = 1 };
ALooper *ALooper_prepare(int opts);
int ALooper_pollOnce(int ms, int *fd, int *events, void **data);
void ALooper_wake(ALooper *l);
''',
    'android/sensor.h': '''
#include <stdint.h>
#include <sys/types.h>
typedef struct ASensorManager ASensorManager; typedef struct ASensor ASensor; typedef struct ASensorEventQueue ASensorEventQueue;
enum { ASENSOR_TYPE_ACCELEROMETER = 1, ASENSOR_TYPE_GYROSCOPE = 4 };
typedef struct { float v[3]; } ASensorVector;
typedef struct { int type; int64_t timestamp; ASensorVector vector, acceleration; } ASensorEvent;
ASensorManager *ASensorManager_getInstanceForPackage(const char *package);
const ASensor *ASensorManager_getDefaultSensor(ASensorManager *m, int type);
ASensorEventQueue *ASensorManager_createEventQueue(ASensorManager *m, void *looper, int id, void *cb, void *data);
int ASensorManager_destroyEventQueue(ASensorManager *m, ASensorEventQueue *q);
int ASensorEventQueue_registerSensor(ASensorEventQueue *q, const ASensor *s, int32_t us, int64_t latency);
int ASensorEventQueue_disableSensor(ASensorEventQueue *q, const ASensor *s);
ssize_t ASensorEventQueue_getEvents(ASensorEventQueue *q, ASensorEvent *e, size_t n);
''',
    'media/NdkMediaCodec.h': '''
typedef struct AMediaCodec AMediaCodec;
AMediaCodec *AMediaCodec_createDecoderByType(const char *mime);
int AMediaCodec_getName(AMediaCodec *c, char **name);
void AMediaCodec_releaseName(AMediaCodec *c, char *name);
int AMediaCodec_delete(AMediaCodec *c);
''',
    'malloc.h': '''
#include <stdlib.h>
enum { M_BIONIC_SET_HEAP_TAGGING_LEVEL = -204, M_HEAP_TAGGING_LEVEL_NONE = 0 };
int mallopt(int option, int value);
''',
}

HARNESS = r'''
#include "hle.h"
#include "android/input_android.h"
#include <time.h>
// No thread of this test is stopped in game code by the pause signal (module_of below), so no register of a signal's context is ever used
#undef dm_slot_get
#define dm_slot_get(s) NULL
#undef PLAT_UC_X
#undef PLAT_UC_FP
#undef PLAT_UC_LR
#undef PLAT_UC_SP
#undef PLAT_UC_PC
#undef PLAT_UC_CPSR
#undef PLAT_UC_V
#undef PLAT_UC_FPSR
#undef PLAT_UC_FPCR
static __uint128_t no_v[32];
#define PLAT_UC_X(uc, i) 0
#define PLAT_UC_FP(uc) 0
#define PLAT_UC_LR(uc) 0
#define PLAT_UC_SP(uc) 0
#define PLAT_UC_PC(uc) 0
#define PLAT_UC_CPSR(uc) 0
#define PLAT_UC_V(uc) no_v
#define PLAT_UC_FPSR(uc) 0
#define PLAT_UC_FPCR(uc) 0
#ifdef __APPLE__   // macOS times a condition variable's wait on the wall clock only
#undef CLOCK_MONOTONIC
#define CLOCK_MONOTONIC CLOCK_REALTIME
#define pthread_condattr_setclock(a, c) 0
#endif
#include "hle_thread.c"
// The keyboard's functions, called by name; <name>_big: declared to run on the big host stack
#undef HLE_FORCE
#undef HLE_FORCE_BIG
#define HLE_FORCE(mangled, why, ret, cname, ...) enum { cname##_big = 0 }; static ret cname(__VA_ARGS__)
#define HLE_FORCE_BIG(mangled, why, ret, cname, ...) enum { cname##_big = 1 }; static ret cname(__VA_ARGS__)
#include "hle_swkbd.c"

// ---- The big host stack: the game's registers at the call, as dm_bigstack_enter saves them: sp, fp, lr, x19..x28 ----
static __thread int t_big;
static uint64_t g_regs[13];
int dm_bigstack_guest_ctx(uintptr_t cur, uint64_t *sp, uint64_t *fp, uint64_t *lr, uint64_t x19_28[10]) {
    (void)cur; if (!t_big) return 0;
    *sp = g_regs[0]; *fp = g_regs[1]; *lr = g_regs[2]; memcpy(x19_28, g_regs + 3, 80); return 1;
}

// ---- The rest of the host ----
struct dm_flags g_flag; uint64_t g_t0_ns; __thread _Atomic int dm_host_work;
uint64_t now_ns(void) { struct timespec t; clock_gettime(CLOCK_MONOTONIC, &t); return (uint64_t)t.tv_sec * 1000000000ull + (uint64_t)t.tv_nsec; }
uint64_t guest_ns(void) { return now_ns(); }
int dm_detclock_enabled(void) { return 0; }
void guest_clock_freeze_for(int reason, int on) { (void)reason; (void)on; }
void dm_applet_enter(const char *name) { (void)name; }
void dm_applet_leave(void) {}
module_t *module_of(const void *p) { (void)p; return NULL; }
void *guest_sym(const char *name) { (void)name; return NULL; }
void gate_obs_set(int id, void (*fn)(uint64_t *regs, int param)) { (void)id; (void)fn; }
void crash_thread_init(void) {}
void guest_thread_init(void) {}
void guest_thread_set_id(uint64_t id) { (void)id; }
void guest_gate_stack(int own) { (void)own; }
int plat_mem_read(uint64_t a, void *o, size_t n) { (void)a; (void)o; (void)n; return -1; }
plat_thread_t plat_thread_of(pthread_t t) { (void)t; return 0; }
plat_thread_t plat_thread_self(void) { return 0; }
void plat_thread_set_name(const char *name) { (void)name; }
int plat_thread_suspend(plat_thread_t t) { (void)t; return -1; }
int plat_thread_get_regs(plat_thread_t t, plat_regs_t *r) { (void)t; (void)r; return -1; }
void plat_thread_resume(plat_thread_t t) { (void)t; }
int plat_thread_run_state(plat_thread_t t) { (void)t; return -1; }
int64_t plat_thread_cpu_us(plat_thread_t t) { (void)t; return 0; }
int plat_threads(plat_thread_t **l, unsigned *n) { (void)l; (void)n; return -1; }
void plat_threads_release(plat_thread_t *l, unsigned n) { (void)l; (void)n; }
int plat_qos_set_self(plat_qos_t q) { (void)q; return 0; }
plat_qos_t plat_qos_of(pthread_t t) { (void)t; return PLAT_QOS_USER_INITIATED; }
void *plat_qos_override_start(pthread_t t, plat_qos_t q) { (void)t; (void)q; return NULL; }
void plat_qos_override_end(void *o) { (void)o; }
size_t plat_page_size(void) { return 4096; }
void dm_touch_set(const dm_touch *t, int n) { (void)t; (void)n; }
void dm_input_set(uint64_t b, int32_t lx, int32_t ly, int32_t rx, int32_t ry) { (void)b; (void)lx; (void)ly; (void)rx; (void)ry; }
void dm_pad_set_player(int p, uint64_t b, int32_t lx, int32_t ly, int32_t rx, int32_t ry) { (void)p; (void)b; (void)lx; (void)ly; (void)rx; (void)ry; }

// ---- The game's threads ----
static void svc(int num, uint64_t *r) { thr_svc_enter(r, 0); svc_thread(num, r); thr_svc_leave(); }   // as gate_dispatch does (hle.c)
void dm_thread_enter(uint64_t entry, uint64_t arg, uint64_t sp) {
    (void)sp; ((void (*)(uint64_t))entry)(arg);
    uint64_t r[128] = {0}; svc_thread(0x0A, r); abort();
}
static uint32_t thread_new(void (*fn)(uint64_t), int prio) {
    uint64_t r[128] = {0, (uint64_t)(uintptr_t)fn, 0, 0, (uint64_t)prio, 0}; svc(0x08, r);
    if (r[0]) { printf("CreateThread failed\n"); exit(2); }
    return (uint32_t)r[1];
}
static void thread_start(uint32_t h) { uint64_t r[128] = {h}; svc(0x09, r); }
static uint64_t thread_activity(uint32_t h, int pause) { uint64_t r[128] = {h, (uint64_t)pause}; svc(0x32, r); return r[0]; }

// ---- The launcher's box and its player ----
static _Atomic int g_box, g_ok;   // the box: 0 not yet, 1 open, 2 closed; g_ok: the player presses OK now
static void box_wait(void) {
    uint64_t t0 = now_ns(); atomic_store(&g_box, 1);
    while (!atomic_load(&g_ok) && now_ns() - t0 < 5000000000ull) usleep(1000);
    atomic_store(&g_box, 2);
}
static int text_box(void *ctx, const char *title, const char *sub, const char *guide, const char *init, int max, int min, char *out, int cap) {
    (void)ctx; (void)title; (void)sub; (void)guide; (void)init; (void)max; (void)min;
    box_wait(); snprintf(out, (size_t)cap, "Peanut"); return 1;
}
static int user_box(void *ctx, const char *const *names, const int *offered, int n, int def) { (void)ctx; (void)names; (void)offered; (void)n; (void)def; box_wait(); return 1; }

// ---- What the thread in the box runs ----
static char g_text[64]; static _Atomic int g_back, g_done;   // g_back: the call has returned to the game's code
static void plays_on(void) { atomic_store(&g_back, 1); while (!atomic_load(&g_done)) { uint64_t r[128] = {1000000}; svc(0x0B, r); } }
static void show_keyboard(uint64_t arg) {   // nn::swkbd::ShowKeyboard
    static uint8_t conf[0x600]; struct { char *p; uint64_t cap; } string = {g_text, sizeof g_text};
    (void)arg; conf[ARG_UTF8] = 1;
    t_big = h_swkbd_Show_big; h_swkbd_Show(&string, conf); t_big = 0;
    plays_on();
}
static void entered(const ikb_str_arg *a) { for (int i = 0; i <= a->length; i++) g_text[i] = (char)a->str[i]; }
static void inline_keyboard(uint64_t arg) {   // nn::swkbd::InlineKeyboard: Appear, then Calc once a frame
    static int kb; (void)arg;
    h_ikb_Init(&kb, NULL); h_ikb_SetEnter(&kb, entered); h_ikb_Appear(&kb, NULL);
    t_big = h_ikb_Calc_big; h_ikb_Calc(&kb); t_big = 0;
    plays_on();
}
static void user_selector(uint64_t arg) {   // nn::account::ShowUserSelector, from where hle_account.c asks the front end (on the big stack too)
    static const char *const names[] = {"A", "B"}; static const int offered[] = {1, 1}; (void)arg;
    t_big = 1; snprintf(g_text, sizeof g_text, "user %d", front_user_select(names, offered, 2, 0)); t_big = 0;
    plays_on();
}

static const char *box(void) { return atomic_load(&g_box) == 1 ? "open" : "closed"; }
static void until(_Atomic int *v, int want, const char *what) {
    for (uint64_t t0 = now_ns(); atomic_load(v) < want; usleep(200)) if (now_ns() - t0 > 20000000000ull) { printf("HUNG: %s\n", what); exit(3); }
}
static void press_ok(void) { atomic_store(&g_ok, 1); until(&g_box, 2, "the box did not close"); usleep(100000); }
#define MS(t0) ((double)(now_ns() - (t0)) / 1e6)

int main(int argc, char **argv) {
    setvbuf(stdout, NULL, _IOLBF, 0); setenv("DM_CORE_PREEMPT", "0", 1); alarm(60);
    void (*who)(uint64_t) = !strcmp(argv[2], "show") ? show_keyboard : !strcmp(argv[2], "inline") ? inline_keyboard : user_selector;
    for (int i = 0; i < 13; i++) g_regs[i] = 0x4000001000ull + (uint64_t)i * 0x110;
    svc_thread_main_init();
    nxhost_text_input_callback(text_box, NULL); nxhost_user_select_callback(user_box, NULL);
    int woken = !strcmp(argv[1], "wake");
    uint32_t h = thread_new(who, woken ? 30 : 44);   // this thread: priority 44, the same core
    uint64_t t0 = now_ns(); thread_start(h);
    if (woken) { until(&g_box, 1, "no box"); printf("went on after %.1f ms, the box is %s\n", MS(t0), box()); }
    until(&g_box, 1, "no box"); usleep(20000);
    if (!strcmp(argv[1], "pause")) {   // a garbage collector: pause, read the registers for its roots, resume
        t0 = now_ns(); uint64_t r = thread_activity(h, 1);
        printf("paused after %.1f ms, the box is %s, result %llu\n", MS(t0), box(), (unsigned long long)r);
        static hz_ctx_t c; uint64_t q[128] = {(uint64_t)(uintptr_t)&c, h}; svc(0x33, q);
        uint64_t got[13] = {c.sp, c.fp, c.lr}; memcpy(got + 3, c.r + 19, 80);
        printf("registers: %s\n", !q[0] && !memcmp(got, g_regs, sizeof got) ? "the game's at the call" : "others");
        press_ok(); printf("paused, box closed: the call has %s\n", atomic_load(&g_back) ? "returned" : "not returned");
        thread_activity(h, 0);
    } else if (!strcmp(argv[1], "stop")) {   // the companion: one of its 25 ms tries
        t0 = now_ns(); int r = dm_guest_stop_all(25000000); double ms = MS(t0);
        printf("%s, %.1f ms, the box is %s\n", r ? "NOT all stopped" : "all stopped", ms, box());
        if (!r) { press_ok(); int back = atomic_load(&g_back); dm_guest_resume_all(); printf("stopped, box closed: the call has %s\n", back ? "returned" : "not returned"); }
    }
    atomic_store(&g_ok, 1); until(&g_back, 1, "the call did not return"); printf("text: %s\n", g_text);
    atomic_store(&g_done, 1);
    return 0;
}
'''

STAND_INS = r'''
// front_android.c calls these at the launch only; not run here
#include <stddef.h>
void vka_pso_prepare_launch(void) {}
int mallopt(int option, int value) { (void)option; (void)value; return 1; }
'''


@unittest.skipUnless(shutil.which('cc'), 'needs a C compiler')
class KeyboardNativeWait(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.build = tempfile.TemporaryDirectory(); b = Path(cls.build.name)
        for name, text in HEADERS.items():
            (b / name).parent.mkdir(exist_ok=True); (b / name).write_text(text, encoding='utf-8')
        (b / 'harness.c').write_text(HARNESS, encoding='utf-8'); (b / 'stand_ins.c').write_text(STAND_INS, encoding='utf-8')
        flags = ['-D_GNU_SOURCE', '-D__ANDROID__=1', '-D_ASM_X86_SIGCONTEXT_H', '-ffunction-sections', '-fdata-sections']
        if sys.platform == 'darwin':   # the Linux headers and the clock the host names, for declarations nothing here uses
            (b / 'asm').mkdir(); (b / 'asm/sigcontext.h').write_text(''); (b / 'ucontext.h').write_text('#include <signal.h>\n')
            flags += ['-D_DARWIN_C_SOURCE', '-DCLOCK_BOOTTIME=CLOCK_MONOTONIC', '-Wl,-dead_strip']
        else: flags.append('-Wl,--gc-sections')
        if os.uname().machine not in ('aarch64', 'arm64'): flags.append('-D__aarch64__=1')
        subprocess.run([sys.executable, str(REPO / 'games/game.py'), 'header', GAME, str(b / 'game_profile.h')], check=True, capture_output=True)
        r = subprocess.run(['cc', '-std=gnu11', '-O1', '-g', '-w', '-include', 'stdbool.h', *flags, '-I', str(b), '-I', str(HOST), '-o', str(b / 'harness'), str(b / 'harness.c'),
                            str(b / 'stand_ins.c'), str(HOST / 'android/input_android.c'), str(HOST / 'android/input_map.c'), str(HOST / 'plat/front_android.c'), '-lpthread', '-lm'],
                           capture_output=True, text=True)
        assert r.returncode == 0, r.stderr[-4000:]
        cls.exe = b / 'harness'

    @classmethod
    def tearDownClass(cls):
        cls.build.cleanup()

    def play(self, what, box):
        r = subprocess.run([str(self.exe), what, box], capture_output=True, text=True, timeout=90)
        out = r.stdout + ''.join(x + '\n' for x in r.stderr.splitlines() if '[RED]' in x)
        self.assertEqual(r.returncode, 0, out + r.stderr[-2000:])
        return out

    def test_a_collector_pauses_the_thread_in_the_box(self):
        """SetThreadActivity does not wait for the player; the registers it needs are the game's own; the thread stays paused when the box closes first"""
        for box, text in (('users', 'user 1'), ('show', 'Peanut')):   # the user selector does this already
            with self.subTest(box=box):
                out = self.play('pause', box)
                self.assertIn('the box is open, result 0', out.splitlines()[0])
                self.assertIn("registers: the game's at the call\n", out)
                self.assertIn('paused, box closed: the call has not returned\n', out)
                self.assertIn(f'text: {text}\n', out)
                self.assertNotIn('still not suspended', out)

    def test_all_threads_are_stopped_while_the_box_is_open(self):
        """dm_guest_stop_all, for a keyboard of its own and for the inline one"""
        for box, text in (('users', 'user 1'), ('show', 'Peanut'), ('inline', 'Peanut')):
            with self.subTest(box=box):
                out = self.play('stop', box)
                self.assertRegex(out.splitlines()[0], '^all stopped, .* the box is open')
                self.assertIn('stopped, box closed: the call has not returned\n', out)
                self.assertIn(f'text: {text}\n', out)

    def test_the_thread_that_woke_the_one_in_the_box_goes_on(self):
        """a thread that starts one of higher priority on its own core goes on once that one blocks: in the box, not after it"""
        for box, text in (('users', 'user 1'), ('show', 'Peanut'), ('inline', 'Peanut')):
            with self.subTest(box=box):
                out = self.play('wake', box)
                self.assertIn('the box is open', out.splitlines()[0])
                self.assertIn(f'text: {text}\n', out)


if __name__ == '__main__':
    unittest.main()
