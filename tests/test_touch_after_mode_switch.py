"""The touch screen after Console mode is changed while the game runs (the in-game panel; engine/host/hle_oe.c nxhost_graphics_mode_set). In console mode a game gets
no touch, as on a docked Switch. Back in handheld mode its touch states have to go on from the last sampling number, or a game that takes only states newer than the
last it handled (Brotato) ignores the screen, and what touched the picture while docked must not come out as a touch or a gesture.
hle_hid.c, hle_touch.c and hle_oe.c are compiled whole and as they are, as if for Android arm64 (as engine/host/tests/t_hid.c is on Linux), and driven through what
the front end calls (dm_touch_set, nxhost_graphics_mode_set) and what a game calls (GetTouchScreenStates, GetGestureStates, GetNpadState). The clock, the events, audio
and graphics are stood in. Skipped without a C compiler."""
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

# The take-overs as plain functions: no table for the loader, and none of the arm64 jumps to the big stack
PLAIN = r'''
#include <sched.h>
#include <sys/mman.h>
#include <time.h>
#include <unistd.h>
#include "hle.h"
#undef PLAT_TABLE
#define PLAT_TABLE(name) __attribute__((unused))
#undef HLE_FORCE_BIG
#define HLE_FORCE_BIG(mangled, why, ret, cname, ...) static ret cname(__VA_ARGS__) __attribute__((used)); static ret cname(__VA_ARGS__)
'''

DRIVER = PLAIN + r'''
#include "hle_hid.c"
static uint64_t t_now = 1000000000ull;
uint64_t now_ns(void) { return t_now; }
uint64_t guest_ns(void) { return t_now; }
uint64_t dm_guest_frame(void) { return 0; }
void hle_bind_system_event(void *g, int autoclear) { (void)g; (void)autoclear; }
void hle_signal_system_event(void *g) { (void)g; }
int hle_signal_bound_system_event(void *g) { (void)g; return 1; }
void hle_clear_system_event(void *g) { (void)g; }
void dm_thread_native_wait(int entering) { (void)entering; }
void guest_clock_freeze_for(int reason, int on) { (void)reason; (void)on; }
void dm_audio_suspend(int on) { (void)on; }
void dm_gfx_suspend(int on) { (void)on; }
void dm_gfx_shot_at(long frame, const char *path) { (void)frame; (void)path; }
void dm_gfx_ctl_env(const char *k, const char *v) { (void)k; (void)v; }
int dm_gfx_ctl(const char *line) { (void)line; return 0; }
void dm_ctl_peek(uint64_t a, int n) { (void)a; (void)n; }
void dm_ctl_memdump(uint64_t a, uint64_t n, const char *path) { (void)a; (void)n; (void)path; }
void dm_ctl_cvar_i32(uint64_t o, int32_t v) { (void)o; (void)v; }
void dm_ctl_cvar_f32(uint64_t o, float v) { (void)o; (void)v; }
void dm_fps_target_set(int t, const char *src) { (void)t; (void)src; }
void crash_dump_now(const char *why) { (void)why; }
void diag_flush_repeats(int force) { (void)force; }   // these four are weak in hle_oe.c, which not every linker takes undefined
void hlecount_flush(void) {}
void dm_cheats_exit(void) {}
void plat_after_ns(uint64_t ns, void (*fn)(void *), void *arg) { (void)ns; (void)fn; (void)arg; }
int plat_sort_stable(void *b, size_t n, size_t size, int (*cmp)(const void *, const void *)) { qsort(b, n, size, cmp); return 0; }

void nxhost_graphics_mode_set(int scale, int m);
enum { HANDHELD, CONSOLE };
static void mode(int m) { nxhost_graphics_mode_set(-1, m); }   // the in-game panel's Console mode (SidePanel.java)
static void down(float x, float y) { dm_touch t = {0, x, y}; dm_touch_set(&t, 1); }
static void up(void) { dm_touch_set(NULL, 0); }

static uint8_t st[16][0x10 + 0x28 * 16];   // what the game gets: 16 states of up to 16 touch points, newest first
static int64_t number(int i) { int64_t v; memcpy(&v, st[i], 8); return v; }
static int points(int i) { int32_t v; memcpy(&v, st[i] + 8, 4); return v; }
static int attributes(int i) { int32_t v; memcpy(&v, st[i] + 0x18, 4); return v; }
// One frame of a game that reads the pad and the touch screen and takes only the states newer than the last it handled. It returns the presses it got (attribute 1, Start)
static int64_t handled;
static int frame(void) {
    static const uint32_t no1 = NPAD_NO1, hh = NPAD_HANDHELD; NpadState s; int presses = 0;
    t_now += 16666667; h_hid_StateFullKey(&s, &no1); h_hid_StateHandheld(&s, &hh);
    h_hid_TouchN_16(st, 16);
    for (int i = 15; i >= 0; i--) if (number(i) > handled) { handled = number(i); presses += points(i) > 0 && attributes(i) & 1; }
    return presses;
}
static int tap(void) { int n = 0; down(.5f, .5f); for (int i = 0; i < 5; i++) n += frame(); up(); for (int i = 0; i < 25; i++) n += frame(); return n; }
static void gestures(void) {   // the gesture types a game gets over six reads, oldest first (3 Touch, 5 Tap, 2 Cancel, 0 Idle)
    static int64_t last; uint8_t g[16][0x60]; printf("gestures");
    for (int r = 0; r < 6; r++) {
        t_now += 16666667; int n = h_hid_Gestures(g, 16);
        for (int i = n - 1; i >= 0; i--) { int64_t v; int32_t type; memcpy(&v, g[i], 8); memcpy(&type, g[i] + 0x10, 4); if (v > last) { last = v; printf(" %d", type); } }
    }
    puts("");
}
static void state(const char *what) { frame(); printf("%s %d", what, points(0)); if (points(0)) printf(" %d", attributes(0)); puts(""); }

int main(int argc, char **argv) {
    const char *c = argc > 1 ? argv[1] : ""; h_hid_SetStyles(0x1f);
    if (!strcmp(c, "taps")) {   // <seconds in console mode>: handheld, console, handheld
        mode(HANDHELD); int before = 0, after = 0; for (int i = 0; i < 20; i++) before += tap();
        int64_t a = number(0); mode(CONSOLE); for (int i = 0; i < 60 * atoi(argv[2]); i++) frame();
        int64_t b = number(0); mode(HANDHELD); frame(); int64_t d = number(0);
        for (int i = 0; i < 20; i++) after += tap();
        long wait = 0; if (!after) for (wait = 600; wait < 1000000 && !tap(); ) wait += 30;
        printf("before %d\nafter %d\nnumbers %lld %lld %lld\nframes_without_touch %ld\n", before, after, (long long)a, (long long)b, (long long)d, wait);
    } else if (!strcmp(c, "order")) {   // the entries of one read across each change, newest first
        mode(HANDHELD); for (int i = 0; i < 20; i++) frame();
        for (int m = CONSOLE; m >= HANDHELD; m--) {
            mode(m); for (int i = 0; i < 5; i++) frame();
            printf("%s", m ? "console" : "handheld"); for (int i = 0; i < 16; i++) printf(" %lld", (long long)number(i)); puts("");
        }
    } else if (!strcmp(c, "docked")) {   // <does the game read the touch screen while docked>: a tap on the picture while docked, then handheld with no finger down
        int reads = atoi(argv[2]); mode(CONSOLE); frame();
        down(.25f, .25f); if (reads) state("console"); up(); if (reads) state("console");
        mode(HANDHELD); state("handheld"); state("handheld");
    } else if (!strcmp(c, "left")) {   // a tap in handheld mode the game had not read yet when the mode changed, and the mode changed back
        mode(HANDHELD); frame(); down(.25f, .25f); up(); mode(CONSOLE); mode(HANDHELD); state("handheld"); state("handheld");
    } else if (!strcmp(c, "held")) {   // a finger put down while docked and still down
        mode(CONSOLE); frame(); down(.25f, .25f); state("console"); mode(HANDHELD); state("handheld"); state("handheld"); up(); state("handheld"); state("handheld");
    } else if (!strcmp(c, "gesture_docked")) {   // as docked, for a game that reads gestures
        mode(CONSOLE); gestures(); down(.25f, .25f); up(); gestures(); mode(HANDHELD); gestures(); down(.5f, .5f); gestures(); up(); gestures();
    } else if (!strcmp(c, "gesture_left")) {   // a finger down when the mode changes and lifted while docked
        mode(HANDHELD); down(.5f, .5f); gestures(); mode(CONSOLE); up(); gestures(); mode(HANDHELD); gestures(); down(.5f, .5f); gestures(); up(); gestures();
    } else return 3;
    return 0;
}
'''


@unittest.skipUnless(shutil.which('cc'), 'needs a C compiler')
class TouchAfterModeSwitch(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.build = tempfile.TemporaryDirectory(); cls.addClassCleanup(cls.build.cleanup); b = Path(cls.build.name)
        (b / 'driver.c').write_text(DRIVER, encoding='utf-8')
        (b / 'oe.c').write_text(PLAIN + '#include "hle_oe.c"\n', encoding='utf-8')
        flags = ['-D_GNU_SOURCE', '-D__ANDROID__=1', '-D_ASM_X86_SIGCONTEXT_H', '-include', 'stdbool.h']
        if sys.platform == 'darwin':   # the two Linux headers plat.h names, for declarations nothing here uses
            (b / 'asm').mkdir(); (b / 'asm/sigcontext.h').write_text(''); (b / 'ucontext.h').write_text('#include <signal.h>\n')
            flags.append('-D_DARWIN_C_SOURCE')
        if os.uname().machine not in ('aarch64', 'arm64'): flags.append('-D__aarch64__=1')
        subprocess.run([sys.executable, str(REPO / 'games/game.py'), 'header', GAME, str(b / 'game_profile.h')], check=True, capture_output=True)
        r = subprocess.run(['cc', '-std=gnu11', '-O1', '-g', '-w', *flags, '-I', str(b), '-I', str(HOST), '-o', str(b / 'driver'),
                            str(b / 'driver.c'), str(b / 'oe.c'), str(HOST / 'hle_touch.c'), str(HOST / 'hle_haptics.c'), '-lpthread', '-lm'], capture_output=True, text=True)
        assert r.returncode == 0, r.stderr[-4000:]
        cls.exe = b / 'driver'

    def drive(self, *args):
        """The driver's lines as [(name, [numbers])]"""
        env = {k: v for k, v in os.environ.items() if not k.startswith('DM_')}
        r = subprocess.run([str(self.exe), *map(str, args)], capture_output=True, text=True, timeout=120, env=env)
        self.assertEqual(r.returncode, 0, r.stderr[-2000:])
        return [(n, [int(v) for v in rest]) for n, *rest in (l.split() for l in r.stdout.splitlines())]

    def test_taps_reach_a_game_that_takes_only_newer_states(self):
        for seconds in (10, 600):
            with self.subTest(seconds_in_console_mode=seconds):
                got = dict(self.drive('taps', seconds))
                self.assertEqual(got['before'], [20])
                self.assertEqual(got['after'], [20], f"taps the game got of 20 after console mode (last numbers handheld, console, handheld again: {got['numbers']}; "
                                 f"frames until it got one: {got['frames_without_touch'][0]})")

    def test_numbers_go_on_through_both_changes(self):
        for name, numbers in self.drive('order'):
            with self.subTest(mode=name):
                self.assertEqual(numbers, sorted(set(numbers), reverse=True), 'the 16 states of one read are not newest first')

    def test_a_tap_made_while_docked_is_not_a_touch_later(self):
        for reads in (1, 0):
            with self.subTest(game_reads_the_touch_screen_while_docked=bool(reads)):
                self.assertEqual(self.drive('docked', reads), [('console', [0])] * 2 * reads + [('handheld', [0])] * 2)

    def test_a_tap_left_from_before_console_mode_is_dropped(self):
        self.assertEqual(self.drive('left'), [('handheld', [0])] * 2)

    def test_a_finger_still_down_is_a_new_touch(self):   # no point while docked, then Start (1), held (0), End (2), gone
        self.assertEqual(self.drive('held'), [('console', [0]), ('handheld', [1, 1]), ('handheld', [1, 0]), ('handheld', [1, 2]), ('handheld', [0])])

    def test_a_tap_made_while_docked_is_not_a_gesture_later(self):
        docked, tapped, back, press, lift = self.drive('gesture_docked')
        self.assertEqual((docked[1], tapped[1]), ([], []))
        self.assertEqual(back[1], [], 'gestures with no finger on the screen')
        self.assertEqual((press[1], lift[1]), ([3], [5, 1, 0]))   # a tap after it: Touch, then Tap, Complete, Idle

    def test_a_gesture_cut_off_by_console_mode_is_no_tap(self):
        start, docked, back, press, lift = self.drive('gesture_left')
        self.assertEqual((start[1], docked[1]), ([3], []))
        self.assertNotIn(5, back[1], 'a Tap with no finger on the screen')
        self.assertEqual((press[1], lift[1]), ([3], [5, 1, 0]))


if __name__ == '__main__':
    unittest.main()
