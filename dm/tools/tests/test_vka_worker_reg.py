"""Run the replay worker's pool registration queue (DM_VK_WORKER_REG) without a device: the production code from vka_worker.c."""   # PEANUTS
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

REPO = Path(__file__).resolve().parents[3]
SOURCE = REPO / 'dm/gfx/vk_android/vka_worker.c'
PRELUDE = r'''
#include <assert.h>
#include <pthread.h>
#include <stdint.h>
#include <stdlib.h>
#include <string.h>
typedef struct { uint64_t serial; int pad[40]; } tex_t;
typedef struct { int set_target, target; } view_t;
typedef struct { int wrap; float border[4]; } samp_par;
static pthread_mutex_t g_mu = PTHREAD_MUTEX_INITIALIZER;
static int g_up, g_env = 1;
static _Thread_local int t_worker;
#define VKA_ENV(key, def) g_env
static int applied[4096], napplied;
static uint64_t pgens[4096];
void vka_tex_reg_tex_now(int id, const tex_t *t, const view_t *v, int img, uint64_t pgen) { (void)t; (void)v; applied[napplied] = id * 4 + (img ? 2 : 1); pgens[napplied++] = pgen; }
void vka_tex_reg_samp_now(int id, const samp_par *p) { (void)p; applied[napplied++] = id * 4 + 3; }
'''
MAIN = r'''
int main(void) {
    tex_t t = {0}; samp_par s = {0};
    assert(!vka_worker_defer_reg_tex(1, &t, NULL, 0, 5));   // the worker not up: applied at once
    g_up = 1;
    for (int i = 0; i < 1500; i++) assert(vka_worker_defer_reg_tex(i, &t, NULL, i & 1, 100 + i));   // queued; the ring grows past its first 1,024
    assert(vka_worker_defer_reg_samp(7, &s));
    uint64_t upto = g_reg_in;   // a job pushed now (push: reg_upto)
    g_env = 0;
    assert(vka_worker_defer_reg_tex(9, &t, NULL, 0, 1));   // switched off with entries queued: queued behind them
    reg_drain_to(1000);
    assert(napplied == 1000 && g_reg_out == 1000);
    reg_drain_to(upto);   // the job: everything made before it, in order, and nothing after it
    assert(napplied == 1501 && applied[1500] == 7 * 4 + 3);
    for (int i = 0; i < 1500; i++) assert(applied[i] == i * 4 + ((i & 1) ? 2 : 1) && pgens[i] == 100 + (uint64_t)i);
    reg_drain_to(g_reg_in);
    assert(napplied == 1502 && applied[1501] == 9 * 4 + 1 && g_reg_in == g_reg_out);
    assert(!vka_worker_defer_reg_tex(9, &t, NULL, 0, 1));   // switched off and nothing queued: applied at once again
    g_env = 1; t_worker = 1;
    assert(!vka_worker_defer_reg_samp(3, &s));   // made on the worker itself: applied at once
    free(g_reg);
    return 0;
}
'''


class WorkerRegistrations(unittest.TestCase):
    def test_queue_order_and_fallbacks(self):
        cc = shutil.which('cc')
        if not cc:
            self.skipTest('needs a C compiler')
        source = SOURCE.read_text(encoding='utf-8')
        start = source.index('// PEANUTS begin: pool registrations in submission order')
        block = source[start:source.index('// PEANUTS end', start)]
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp)
            (path / 'reg.c').write_text(PRELUDE + block + MAIN, encoding='utf-8')
            build = subprocess.run([cc, '-std=c11', '-O1', '-fsanitize=undefined', '-fno-sanitize-recover=all', '-pthread',
                                    str(path / 'reg.c'), '-o', str(path / 'reg')], capture_output=True, text=True)
            self.assertEqual(build.returncode, 0, build.stderr)
            run = subprocess.run([str(path / 'reg')], capture_output=True, text=True)
            self.assertEqual(run.returncode, 0, run.stderr)

    def test_worker_applies_them_before_each_job(self):
        # worker_main and push need a device to run, so their two lines are checked in the source: push notes how many registrations came before
        # the job, under g_mu, and the worker applies those once it has a job and before it replays it
        source = SOURCE.read_text(encoding='utf-8')
        push = source[source.index('static void push(const job_t *j) {'):]
        push = push[:push.index('\n}\n')]
        self.assertRegex(push, r'pthread_mutex_lock\(&g_mu\);[\s\S]*\.reg_upto = g_reg_in;[\s\S]*pthread_mutex_unlock\(&g_mu\);')
        worker = source[source.index('static void *worker_main(void *arg) {'):]
        worker = worker[:worker.index('\n}\n')]
        have, drain = worker.index('if (!have) continue;'), worker.find('reg_drain_to(j.reg_upto);')
        self.assertGreater(drain, have, 'worker_main applies the queued registrations (reg_drain_to(j.reg_upto)) once it has a job')
        self.assertLess(drain, worker.index('if (j.kind ==', have), 'and before it replays the job')


if __name__ == '__main__':
    unittest.main()
