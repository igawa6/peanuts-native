"""The sound follower (engine/peanuts/peanuts_audiosync.c) keeps a steady pitch at a steady frame rate (peanuts-docs/reference/audio.md, A pitch that wavers at a
steady frame rate). By default it follows the game's pace with a resampler, so its tempo is the sound's pitch: a tempo that moves within its 1 % many times a second
is heard as a warble.

Built here with a clock of its own: frames come at a rate with 1 ms of jitter, the renderer hands over 5 ms of sound at a time, evenly or as an output that takes
20 ms at once lets it. Printed for each case: how far the pitch moves in a second (cents, up and down added), the mean tempo, and how far the sound ran ahead."""
from pathlib import Path
import os
import shutil
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]

HARNESS = r'''
#include <math.h>
#include <pthread.h>
#include <stdatomic.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>
static uint64_t g_now = 1000000000ull;
static int fake_clock(struct timespec *t) { t->tv_sec = (time_t)(g_now / 1000000000ull); t->tv_nsec = (long)(g_now % 1000000000ull); return 0; }
#define clock_gettime(id, t) fake_clock(t)
#include "peanuts_audiosync.c"

static double g_burst, g_queued, g_moved, g_sum, g_last = 1, g_sound, g_game, g_ahead; static long g_calls, g_frames;
static uint64_t g_frame_at, g_frame_due, g_render_at, g_free_at, g_shown_at;
static unsigned g_seed = 7;
static double jitter(double ns) { g_seed = g_seed * 1103515245u + 12345u; return ((g_seed >> 16) & 0x7fff) / 32767.0 * ns; }

// `sec` seconds with frames at `fps` (0: none; every `late`th frame comes a frame late), counted at 1 / nominal, or by the time since the one before (nominal 0)
static void play(double sec, double fps, int nominal, int late) {
    uint64_t end = g_now + (uint64_t)(sec * 1e9);
    g_frame_due = g_now; g_frame_at = fps > 0 ? g_now : UINT64_MAX; if (g_render_at < g_now) g_render_at = g_now;
    while (g_frame_at < end || g_render_at < end) {
        if (g_frame_at <= g_render_at) {
            g_now = g_frame_at; uint64_t dt = g_shown_at ? g_now - g_shown_at : 0; if (dt > 66666667ull) dt = 66666667ull;
            if (nominal) { pn_as_frame(g_now, nominal); g_game += 1e9 / nominal; } else { pn_as_frame_ns(g_now, dt); g_game += (double)dt; }
            g_shown_at = g_now; g_frames++;
            g_frame_due += (uint64_t)((late && g_frames % late == 0 ? 2 : 1) * 1e9 / fps); g_frame_at = g_frame_due + (uint64_t)jitter(1e6);
            continue;
        }
        g_now = g_render_at;
        int16_t buf[2048] = {0}; pn_audio_follow(0, buf, 240, 1024);
        double t = pn_as_ratio(); g_calls++; g_sum += t; g_moved += fabs(1200 * log2(t / g_last)); g_last = t;
        g_sound += 5e6; if (g_sound - g_game > g_ahead) g_ahead = g_sound - g_game;
        // the output plays 5 ms / tempo of it. With bursts it takes that much sound at once, and the thread renders ahead until 40 ms are queued
        if (g_burst <= 0) { g_render_at = g_now + (uint64_t)(5e6 / t); continue; }
        if (!g_free_at) g_free_at = g_now;
        g_queued += 5e6 / t; g_render_at = g_now + 150000;
        if (g_queued >= 40e6) { while (g_free_at <= g_now || g_queued >= 40e6) { g_free_at += (uint64_t)g_burst; g_queued -= g_burst; } g_render_at = g_free_at + (uint64_t)jitter(3e5); }
    }
    g_now = end;
}
static void start(double burst_ms) { pn_as_reset(); g_burst = burst_ms * 1e6; }
static void count(void) { g_moved = g_sum = 0; g_calls = 0; g_sound = g_game = g_ahead = 0; }

int main(int argc, char **argv) {
    if (!strcmp(argv[1], "steady")) {   // fps, nominal, burst, late: the pitch's movement and the mean tempo after 5 s
        double fps = atof(argv[2]); int nominal = atoi(argv[3]), late = argc > 5 ? atoi(argv[5]) : 0; start(atof(argv[4]));
        play(5, fps, nominal, late); count(); play(40, fps, nominal, late);
        printf("%.3f %.5f\n", g_moved / 40, g_sum / g_calls);
    } else if (!strcmp(argv[1], "change")) {   // 10 s at 60 fps, `sec` at `fps`, 20 s at 60 again: the most the sound ran ahead, the movement, the tempo at the end
        start(0); play(10, 60, 60, 0); count(); double sec = atof(argv[2]); play(sec, atof(argv[3]), 60, 0); play(20, 60, 60, 0);
        printf("%.3f %.5f %.3f\n", g_moved / (sec + 20), g_last, g_ahead / 1e6);
    } else {   // "stop": 10 s at 59.5 fps, then no frame: the tempo then, and 6 s later
        start(0); play(10, 59.5, 60, 0); double t = g_last; play(6, 0, 60, 0);
        printf("%.5f %.5f\n", t, g_last);
    }
    return 0;
}
'''


@unittest.skipUnless(shutil.which('cc'), 'needs a C compiler')
class SteadyPitch(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.dir = tempfile.TemporaryDirectory()
        cls.exe = Path(cls.dir.name, 't')
        src = Path(cls.dir.name, 't.c')
        src.write_text(HARNESS, encoding='utf-8')
        subprocess.run(['cc', '-std=gnu11', '-O1', '-I', str(ROOT / 'engine/peanuts'), '-o', str(cls.exe), str(src), '-lpthread', '-lm'], check=True)

    @classmethod
    def tearDownClass(cls):
        cls.dir.cleanup()

    def run_case(self, *args, follow=None):
        env = {k: v for k, v in os.environ.items() if k != 'PN_AUDIO_FOLLOW'}
        if follow is not None:
            env['PN_AUDIO_FOLLOW'] = str(follow)
        r = subprocess.run([str(self.exe), *map(str, args)], capture_output=True, text=True, check=True, env=env)
        return [float(v) for v in r.stdout.split()]

    def test_steady_rate(self):   # a panel a little under 60 Hz, a game a little under its rate, 30 fps games: the pitch rests at the game's pace
        for fps, nominal in ((60, 60), (59.94, 60), (59.84, 60), (59.7, 60), (59.5, 60), (30, 30), (29.92, 30)):
            for burst in (0, 20):
                with self.subTest(fps=fps, nominal=nominal, burst=burst):
                    moved, tempo = self.run_case('steady', fps, nominal, burst)
                    self.assertLess(moved, 10, 'the pitch moves by this many cents a second')
                    self.assertAlmostEqual(tempo, fps / nominal, delta=0.0015, msg='the sound still follows the game')

    def test_late_frames(self):   # one frame in 100 comes a frame late: the sound slows by the same 1 %, without a dip at each of them
        moved, tempo = self.run_case('steady', 60, 60, 0, 100)
        self.assertLess(moved, 10)
        self.assertAlmostEqual(tempo, 100 / 101, delta=0.0015)

    def test_frames_counted_by_real_time(self):   # pn_as_frame_ns: the pace is 1 at any rate, so the sound keeps its speed
        for fps in (60, 45, 40, 30):
            for burst in (0, 20):
                with self.subTest(fps=fps, burst=burst):
                    moved, tempo = self.run_case('steady', fps, 0, burst)
                    self.assertLess(moved, 10)
                    self.assertGreater(tempo, 0.9995)

    def test_change_of_pace(self):   # 10 s at 59 fps: 67 ms ahead at a tempo of 0.99, a frame, and up to 30 ms for the 5 s the tempo takes to get there
        moved, tempo, ahead = self.run_case('change', 10, 59)
        self.assertLess(moved, 10)
        self.assertLess(ahead, 67 + 17 + 30)
        self.assertGreater(tempo, 0.999)
        moved, tempo, _ = self.run_case('change', 2, 0)   # a load
        self.assertLess(moved, 10)
        self.assertGreater(tempo, 0.999)

    def test_no_frames(self):   # a game that stops presenting: the sound goes back to its own speed
        during, after = self.run_case('stop')
        self.assertLess(during, 0.995)
        self.assertEqual(after, 1)

    def test_in_full(self):   # PN_AUDIO_FOLLOW=2 still goes to the game's pace at once, with its stretch
        for fps in (55, 51, 40):
            with self.subTest(fps=fps):
                _, tempo = self.run_case('steady', fps, 60, 0, follow=2)
                self.assertAlmostEqual(tempo, fps / 60, delta=0.002)
        _, _, ahead = self.run_case('change', 10, 51, follow=2)
        self.assertLess(ahead, 100)   # 1.4 s at a tempo of 1


if __name__ == '__main__':
    unittest.main()
