"""Leaving or pausing a game while the replay waits for a pipeline: gpb_drain (vka_exec.c) must end, and leave the pipeline threads paused.

The pause and the background compiles' gate (vka_pso.c) and gpb_drain are the host's own code; the threads around them are small models of the ones named beside them.
"""
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
VK = ROOT / "engine/gfx/vk_android"

HARNESS = r'''
#define _GNU_SOURCE
#define _DARWIN_C_SOURCE
#include <pthread.h>
#include <signal.h>
#include <stdatomic.h>
#include <stdint.h>
#include <stdio.h>
#include <string.h>
#include <time.h>
#include <unistd.h>
#include "vka_psogate.h"

static uint64_t now_ns(void) { struct timespec t; clock_gettime(CLOCK_MONOTONIC, &t); return (uint64_t)t.tv_sec * 1000000000ull + (uint64_t)t.tv_nsec; }
static void ms(int n) { usleep((useconds_t)n * 1000); }
#define FAIL(why) do { fprintf(stderr, "%s\n", why); _exit(2); } while (0)
static void hung(int sig) { (void)sig; static const char m[] = "gpb_drain did not return: the replay waits for a pipeline whose thread is paused\n"; (void)!write(2, m, sizeof m - 1); _exit(3); }

/* what gate_enter and gate_leave use: one compile at a time, as on Turnip */
static pthread_mutex_t g_gate_mu = PTHREAD_MUTEX_INITIALIZER; static pthread_cond_t g_gate_cv = PTHREAD_COND_INITIALIZER;
static vkpg_state g_gate; static _Atomic uint64_t g_gate_frame_wait_ns, g_gate_spec_wait_ns;
static int gate_slots(void) { return 1; }

PAUSE
GATE

/* what gpb_drain calls, in the order it calls it */
static _Atomic int g_draining, g_saved, g_fence, g_done;
static void vka_pso_save(int force) { if (force == 1 && !atomic_load(&g_draining)) atomic_store(&g_saved, 1); }
static void gpb_present_flush(void) {}
static void gpb_finish(void) { atomic_store(&g_draining, 1); while (atomic_load(&g_done) < atomic_load(&g_fence)) usleep(1000); }
static int vka_ok(void) { return 1; }
static int vka_queue_idle(void) { return 1; }

DRAIN

/* a map entry another thread makes (gval.busy), and the replay's wait for it (vka_gfx_pipeline_now, busy_wait) */
static pthread_mutex_t g_mu = PTHREAD_MUTEX_INITIALIZER; static pthread_cond_t g_busy_cv = PTHREAD_COND_INITIALIZER;
static int g_busy = 1; static _Atomic int g_replay_waits;
static void built(void) { pthread_mutex_lock(&g_mu); g_busy = 0; pthread_cond_broadcast(&g_busy_cv); pthread_mutex_unlock(&g_mu); }
static void *replay_waits(void *a) {   /* a submission with a draw or dispatch that is not skipped */
    (void)a; vka_pso_pause(0);         /* (vka_rp_sub_begin) */
    pthread_mutex_lock(&g_mu); atomic_store(&g_replay_waits, 1);
    while (g_busy) pthread_cond_wait(&g_busy_cv, &g_mu);
    pthread_mutex_unlock(&g_mu);
    atomic_fetch_add(&g_done, 1);
    return NULL;
}
static void *ui(void *a) { (void)a; gpb_drain(); return NULL; }

/* as_main: the job is taken from the queue, its compile waits at the gate behind another */
static void *job_at_gate(void *a) { (void)a; pause_point(); int tok = gate_enter(1, 0); built(); gate_leave(tok); return NULL; }
/* cq_main: the job is still queued behind the one the lane is making */
static _Atomic int g_lane_busy, g_lane_go;
static void *lane(void *a) {
    (void)a;
    for (int job = 0; job < 2; job++) {
        pause_point();
        if (!job) { atomic_store(&g_lane_busy, 1); while (!atomic_load(&g_lane_go)) usleep(1000); }
        else built();
    }
    return NULL;
}
/* submissions the game made before it was left, which begin once the drain is under way */
static void *replay_queued(void *a) {
    (void)a; while (!atomic_load(&g_draining)) usleep(1000);
    for (int i = 0; i < 2; i++) { vka_pso_pause(0); ms(5); atomic_fetch_add(&g_done, 1); }
    return NULL;
}
static _Atomic int g_passed;
static void *paused_thread(void *a) { (void)a; pause_point(); atomic_store(&g_passed, 1); return NULL; }

int main(int argc, char **argv) {
    const char *which = argc > 1 ? argv[1] : "";
    pthread_t job, replay, u, p;
    signal(SIGALRM, hung); alarm(10);
    atomic_store(&g_fence, 1);
    if (!strcmp(which, "gate")) {
        int tok = gate_enter(1, 0);   /* another compile */
        pthread_create(&job, NULL, job_at_gate, NULL);
        for (int w = 0; !w; ms(1)) { pthread_mutex_lock(&g_gate_mu); w = g_gate.frame_wait; pthread_mutex_unlock(&g_gate_mu); }
        pthread_create(&replay, NULL, replay_waits, NULL); while (!atomic_load(&g_replay_waits)) ms(1);
        pthread_create(&u, NULL, ui, NULL); while (!atomic_load(&g_draining)) ms(1);
        ms(400);   /* (past the 250 ms after which a thread at the gate looks at the pause) */
        gate_leave(tok);
    } else if (!strcmp(which, "lane")) {
        pthread_create(&job, NULL, lane, NULL); while (!atomic_load(&g_lane_busy)) ms(1);
        pthread_create(&replay, NULL, replay_waits, NULL); while (!atomic_load(&g_replay_waits)) ms(1);
        pthread_create(&u, NULL, ui, NULL); while (!atomic_load(&g_draining)) ms(1);
        atomic_store(&g_lane_go, 1);
    } else {
        atomic_store(&g_fence, 2);
        pthread_create(&replay, NULL, replay_queued, NULL);
        pthread_create(&u, NULL, ui, NULL);
    }
    pthread_join(u, NULL); pthread_join(replay, NULL);
    if (!strcmp(which, "gate") || !strcmp(which, "lane")) pthread_join(job, NULL);
    if (!atomic_load(&g_saved)) FAIL("the pipeline cache was not saved before the drain");
    if (!atomic_load(&g_pso_paused)) FAIL("the pipeline threads are not paused after the drain");
    pthread_create(&p, NULL, paused_thread, NULL); ms(150);
    if (atomic_load(&g_passed)) FAIL("a pipeline thread went on while the app was in the background");
    vka_pso_pause(0); pthread_join(p, NULL);   /* the resume */
    return 0;
}
'''


def cut(text, start):
    """The definition that starts with start: the line, or to the closing brace in the first column."""
    at = text.index("\n" + start) + 1
    line = text[at:text.index("\n", at) + 1]
    if line.count("{") > line.count("}"):
        return text[at:text.index("\n}\n", at) + 3]
    return line


@unittest.skipUnless(shutil.which("cc"), "no C compiler")
class SuspendDrainOrder(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        pso = (VK / "vka_pso.c").read_text(encoding="utf-8")
        cls.exec_c = (VK / "vka_exec.c").read_text(encoding="utf-8")
        src = HARNESS.replace("PAUSE\n", "".join(cut(pso, s) for s in (
            "static _Atomic int g_pso_paused;", "void vka_pso_pause(", "static void pause_point("))).replace("GATE\n", "".join(cut(pso, s) for s in (
                "static int gate_enter(", "static void gate_leave("))).replace("DRAIN\n", cut(cls.exec_c, "void gpb_drain("))
        cls.tmp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(cls.tmp.cleanup)
        c, cls.exe = Path(cls.tmp.name) / "drain.c", Path(cls.tmp.name) / "drain"
        c.write_text(src, encoding="utf-8")
        r = subprocess.run(["cc", "-std=gnu11", "-O1", f"-I{VK}", str(c), "-o", str(cls.exe), "-pthread"], capture_output=True, text=True)
        if r.returncode:
            raise AssertionError(r.stderr)

    def drain(self, which):
        r = subprocess.run([str(self.exe), which], capture_output=True, text=True, timeout=60)
        self.assertEqual(0, r.returncode, r.stderr)

    def test_a_job_waiting_at_the_gate_is_made_before_the_pause(self):
        self.drain("gate")

    def test_a_job_still_queued_is_made_before_the_pause(self):
        self.drain("lane")

    def test_submissions_still_queued_do_not_lift_the_pause(self):
        self.drain("queued")

    def test_a_submission_lifts_the_pause_as_it_begins(self):
        self.assertIn("vka_pso_pause(0);", cut(self.exec_c, "void vka_rp_sub_begin("))


if __name__ == "__main__":
    unittest.main()
