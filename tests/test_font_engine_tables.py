"""The host's two tables of nn::fontll::ScalableFontEngine objects (GitHub issue #3592): the exclusion of a core (engine/host/hle_fontll.c) and the work memory
(engine/host/hle_sdk16.c). They had 64 and 16 places. Kirby and the Forgotten Land uses more engines: the later ones ran without the exclusion, and kept the
game's small work buffer. A place in the second table was never given back, so an engine made again at an old address answered with the old engine's buffer.

The test builds hle_fontll.c as it is and the work memory part of hle_sdk16.c into one program, with stand-ins for hle.h and for the SDK's engine, and runs the
take-overs a game reaches, and the range a companion may read (dm_shared_font_contains). The waits by core and priority are engine/host/tests/t_peanuts_fontll.c's,
which needs hle_thread.c."""
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

HOST = Path(__file__).resolve().parents[1] / 'engine/host'

HLE_H = r'''
#include <pthread.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>
#define LOG(...) (fprintf(stderr, __VA_ARGS__), fputc('\n', stderr))
#define die(...) (LOG(__VA_ARGS__), abort())
#define HLE_FORCE(mangled, why, ret, cname, ...) __attribute__((unused)) static ret cname(__VA_ARGS__)
extern __thread int dm_core_excl_held;
extern void (*dm_core_excl_release)(void);
extern void *(*dm_fontll_enter)(void *engine, const char *what);
extern void (*dm_fontll_leave)(void *slot);
extern void (*dm_fontll_finalized)(void *engine);
uint64_t dm_thread_id_self(void);
int dm_thread_core_excl_wait(uint64_t owner);
void dm_thread_describe(uint64_t id, char *buf, size_t n);
void dm_thread_native_wait(int entering);
void *guest_sym(const char *name);
#ifdef __APPLE__   /* no clock of its own for a condition variable: a wait of the time that is left */
#define pthread_condattr_setclock(a, c) ((void)(a), (void)(c))
static inline int until(pthread_cond_t *c, pthread_mutex_t *m, const struct timespec *t) {
    struct timespec n; clock_gettime(CLOCK_MONOTONIC, &n);
    long long d = (t->tv_sec - n.tv_sec) * 1000000000ll + t->tv_nsec - n.tv_nsec; if (d < 0) d = 0;
    n.tv_sec = d / 1000000000ll; n.tv_nsec = d % 1000000000ll; return pthread_cond_timedwait_relative_np(c, m, &n);
}
#define pthread_cond_timedwait until
#endif
'''

HARNESS = r'''
#include "hle_fontll.c"
#include <stdatomic.h>
#include <unistd.h>
static pthread_mutex_t font_mu = PTHREAD_MUTEX_INITIALIZER;
static struct { uint8_t *p; size_t n; } type_f[6];   /* the shared fonts */
static int g_buffers;   /* how much work memory the host took: 512 KB each */
static void *count_malloc(size_t n) { if (n >= 0x80000) g_buffers++; return malloc(n); }
#define malloc count_malloc
#include "font_work.inc"
#undef malloc

/* The host's threads: each has an ID, and all are pinned to different cores (they wait for a call in progress only) */
__thread int dm_core_excl_held;
void (*dm_core_excl_release)(void);
uint64_t dm_thread_id_self(void) { static _Atomic uint64_t ids; static __thread uint64_t id; if (!id) id = ++ids; return id; }
int dm_thread_core_excl_wait(uint64_t owner) { (void)owner; return 0; }
void dm_thread_describe(uint64_t id, char *buf, size_t n) { snprintf(buf, n, "%d", (int)id); }
void dm_thread_native_wait(int entering) { (void)entering; }

/* The SDK's engine, as far as this goes: the work buffer of its Initialize, which Finalize leaves there */
typedef struct { void *work; _Atomic int inside; } engine;
static _Atomic int g_beside, g_slow;   /* calls that ran beside another in one engine; a call lasts 50 ms */
static void body(engine *e) { if (atomic_fetch_add(&e->inside, 1)) atomic_fetch_add(&g_beside, 1); if (g_slow) usleep(50000); atomic_fetch_sub(&e->inside, 1); }
static void sdk_Initialize(void *self, void *buf, unsigned size) { (void)size; body(self); ((engine *)self)->work = buf; }
static void *sdk_GetPointerToWorkBuffer(void *self) { return ((engine *)self)->work; }
static uint64_t sdk_call(void *self, uint64_t a1, uint64_t a2, uint64_t a3, uint64_t a4, uint64_t a5, uint64_t a6, uint64_t a7) {
    (void)a1; (void)a2; (void)a3; (void)a4; (void)a5; (void)a6; (void)a7; body(self); return 0;
}
void *guest_sym(const char *name) {
    return strstr(name, "10InitializeEPvj") ? (void *)sdk_Initialize : strstr(name, "GetPointerToWorkBuffer") ? (void *)sdk_GetPointerToWorkBuffer : (void *)sdk_call;
}
static void *finalize_thread(void *e) { h_fontll_Finalize(e, 0, 0, 0, 0, 0, 0, 0); return NULL; }
static void *error_thread(void *e) { h_fontll_GetError(e, 0, 0, 0, 0, 0, 0, 0); return NULL; }

enum { N = 200, SMALL = 50 * 1024, BIG = 0x80000 };
/* Whether a companion may read all of an engine's work memory, and not a byte more */
static int readable(engine *e) {
    uintptr_t w = (uintptr_t)e->work; return dm_shared_font_contains(w, BIG) && dm_shared_font_contains(w + BIG - 1, 1) && !dm_shared_font_contains(w, BIG + 1);
}
static void check(const char *what, int ok) { printf("%s: %s\n", what, ok ? "ok" : "FAILED"); }
int main(void) {
    static engine e[N], later[N], one, two; static char game[N], other, big[BIG]; pthread_t t; int ok = 1;
    for (int i = 0; i < N; i++) { h_font_Initialize(&e[i], &game[i], SMALL); ok &= e[i].work != &game[i]; }
    for (int i = 0; i < N; i++) for (int j = 0; j < i; j++) ok &= e[i].work != e[j].work;
    check("each engine has work memory of the host", ok && g_buffers == N);
    ok = 1; for (int i = 0; i < N; i++) ok &= h_font_WorkBuffer(&e[i]) == &game[i];
    check("the game gets each engine's buffer back", ok);
    ok = 1; for (int i = 0; i < N; i++) ok &= readable(&e[i]) && !dm_shared_font_contains((uintptr_t)&game[i], 1);
    static uint8_t font[64]; type_f[5].p = font; type_f[5].n = 32;
    ok &= dm_shared_font_contains((uintptr_t)font, 32) && !dm_shared_font_contains((uintptr_t)font, 33) && !dm_shared_font_contains((uintptr_t)font, 0);
    check("a companion may read each engine's work memory and the shared fonts", ok);
    g_slow = 1; pthread_create(&t, NULL, error_thread, &e[N - 1]); error_thread(&e[N - 1]); pthread_join(t, NULL); g_slow = 0;
    check("the last engine takes one call at a time", !g_beside);

    ok = 1; for (int i = 0; i < N; i++) { finalize_thread(&e[i]); ok &= h_font_WorkBuffer(&e[i]) == &game[i]; }
    check("... also after Finalize", ok);
    ok = 1; for (int i = 0; i < N; i++) ok &= readable(&e[i]);
    check("... and may read the memory of finalized engines", ok);
    for (int i = 0; i < N; i++) h_font_Initialize(&later[i], &other, SMALL);
    check("the next engines take the memory of the finalized ones", g_buffers == N);
    ok = 1; for (int i = 0; i < N; i++) ok &= h_font_WorkBuffer(&e[i]) == &game[i] && h_font_WorkBuffer(&later[i]) == &other;
    check("... and all of them still answer with their own buffer", ok);
    ok = 1; for (int i = 0; i < N; i++) ok &= readable(&later[i]);
    check("... and a companion may read the memory of the ones that have it now", ok);
    h_font_Initialize(&e[0], big, BIG);
    check("an engine made again with a large buffer answers with that one", e[0].work == big && h_font_WorkBuffer(&e[0]) == big);

    /* One thread finalizes an engine while another initializes it again: the memory is the new engine's, not free */
    h_font_Initialize(&one, &other, SMALL);
    g_slow = 1; pthread_create(&t, NULL, finalize_thread, &one); while (!one.inside) usleep(100);
    h_font_Initialize(&one, &game[1], SMALL); pthread_join(t, NULL); g_slow = 0;
    h_font_Initialize(&two, &other, SMALL);
    check("Finalize does not free the memory of an engine that is initialized while it runs", one.work != two.work && h_font_WorkBuffer(&one) == &game[1] && !g_beside);
    return 0;
}
'''


def work_part():
    """hle_sdk16.c from the connection to hle_fontll.c to the end of the work memory, without LoadFont's take-over."""
    s = (HOST / 'hle_sdk16.c').read_text(encoding='utf-8')
    hooks = s.index('void *(*dm_fontll_enter)(')
    a = s.index('#define FONT_WORK_MIN')
    return s[hooks:s.index('static ', hooks)] + s[a:s.index('// The address points straight at the TTF', a)]


@unittest.skipUnless(shutil.which('cc'), 'a C compiler required')
class FontEngineTables(unittest.TestCase):
    def test_any_number_of_engines(self):
        with tempfile.TemporaryDirectory() as d:
            d = Path(d)
            (d / 'hle.h').write_text(HLE_H, encoding='utf-8')
            (d / 'hle_fontll.c').write_text((HOST / 'hle_fontll.c').read_text(encoding='utf-8'), encoding='utf-8')
            (d / 'font_work.inc').write_text(work_part(), encoding='utf-8')
            (d / 'h.c').write_text(HARNESS, encoding='utf-8')
            build = subprocess.run(['cc', '-D_GNU_SOURCE', '-O1', '-Wall', '-pthread', '-o', str(d / 'h'), str(d / 'h.c')], capture_output=True, text=True)
            self.assertEqual(build.returncode, 0, build.stderr)
            run = subprocess.run([str(d / 'h')], capture_output=True, text=True, timeout=60)
        self.assertEqual(run.returncode, 0, run.stdout + run.stderr)
        self.assertNotIn('[RED]', run.stderr)
        self.assertEqual([l for l in run.stdout.splitlines() if not l.endswith(': ok')], [])
        self.assertEqual(len(run.stdout.splitlines()), 11, run.stdout)


if __name__ == '__main__':
    unittest.main()
