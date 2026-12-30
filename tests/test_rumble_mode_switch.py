"""A rumble that is under way when the player changes Console mode (Docked, Handheld) in the in-game panel stops (engine/host/hle_hid.c dm_hid_opmode_changed): the change moves
player 1 from one npad to another, and the game's stop goes to the npad that went away, which reaches no motor.
hle_oe.c, hle_hid.c and hle_haptics.c are compiled whole and as they are, as if for Android arm64, and joined as the host joins them. The mode changes through the call
the panel makes (nxhost_graphics_mode_set). The game is the test's own: it asks for its vibration handles and sends its values through the nn::hid calls. So is what comes after the
host's vibration state: the last state each player's output was given is what its motors do, as the front end's rumble goes on until the next one.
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
HANDHELD, DOCKED = '0', '1'
BOTH_WAYS = (('Docked to Handheld', DOCKED, HANDHELD), ('Handheld to Docked', HANDHELD, DOCKED))

# hle.h's tables and big-stack stubs are for arm64 ELF: the entries are left out, the functions stay. bool comes with the NDK's own headers
AS_IS = r'''
#include <stdbool.h>
#include "hle.h"
#undef PLAT_TABLE
#define PLAT_TABLE(name) __attribute__((unused))
#undef HLE_FORCE_BIG
#define HLE_FORCE_BIG(mangled, why, ret, cname, ...) static ret cname(__VA_ARGS__) __attribute__((used)); static ret cname(__VA_ARGS__)
'''

GAME_AND_FRONT = AS_IS + r'''
#include "hle_hid.c"
void nxhost_graphics_mode_set(int scale, int m);   // hle_oe.c, what the panel calls
// the rest of the host: a clock, and calls that have nothing to do with controllers
uint64_t now_ns(void) { static uint64_t t = 1000000000ull; return t += 1000000; }
uint64_t guest_ns(void) { return now_ns(); }
uint64_t dm_guest_frame(void) { return 0; }
void dm_gfx_shot_at(long f, const char *p) { (void)f; (void)p; }
void dm_gfx_ctl_env(const char *k, const char *v) { (void)k; (void)v; }
int dm_gfx_ctl(const char *l) { (void)l; return 0; }
void dm_gfx_suspend(int on) { (void)on; }
void dm_audio_suspend(int on) { (void)on; }
void guest_clock_freeze_for(int r, int on) { (void)r; (void)on; }
void dm_thread_native_wait(int on) { (void)on; }
void dm_ctl_peek(uint64_t a, int n) { (void)a; (void)n; }
void dm_ctl_memdump(uint64_t a, uint64_t n, const char *p) { (void)a; (void)n; (void)p; }
void dm_ctl_cvar_i32(uint64_t o, int32_t v) { (void)o; (void)v; }
void dm_ctl_cvar_f32(uint64_t o, float v) { (void)o; (void)v; }
void dm_fps_target_set(int t, const char *s) { (void)t; (void)s; }
void crash_dump_now(const char *w) { (void)w; }
int plat_sort_stable(void *b, size_t n, size_t s, int (*c)(const void *, const void *)) { qsort(b, n, s, c); return 0; }
void (*_Atomic dm_touch_observer)(const dm_touch *, int);
void dm_touch_script(const dm_touch *t, int n) { (void)t; (void)n; }
int touch_fill_n(void *o, int m, uint64_t t) { (void)o; (void)m; (void)t; return 0; }
int touch_history(void *s, int N, int n, void (*r)(void *, int)) { (void)s; (void)N; (void)n; (void)r; return 0; }
int gesture_fill(void *o, int n, uint64_t t) { (void)o; (void)n; (void)t; return 0; }
void hle_bind_system_event(void *e, int a) { (void)e; (void)a; }
void hle_signal_system_event(void *e) { (void)e; }
void hle_clear_system_event(void *e) { (void)e; }
// for the end of the process, which no case reaches
void plat_after_ns(uint64_t ns, void (*fn)(void *), void *arg) { (void)ns; (void)fn; (void)arg; }
void diag_flush_repeats(int t) { (void)t; }
void dm_cheats_exit(void) {}
void hlecount_flush(void) {}

// the front end: the state each player's motors were given last
static dm_haptic_state motors[DM_PLAYERS];
static void sink(dm_haptic_state s) { motors[s.player] = s; }

// the game: No1 and Handheld are one player to it, so it uses whichever has a controller, as games do
typedef struct { uint32_t h[2]; } pad;
static const dm_vibration STRONG = {.6f, 160, .6f, 320}, OFF = {0, 160, 0, 320};
static int handles(pad *g, uint32_t npad) {
    uint32_t style = h_hid_GetStyle(&npad);
    return style ? h_hid_VibHandles(g->h, 2, &npad, style) : 0;
}
static pad first(void) { pad g = {{0, 0}}; if (handles(&g, NPAD_NO1) != 2 && handles(&g, NPAD_HANDHELD) != 2) { puts("no handles"); exit(3); } return g; }
static void send(const pad *g, dm_vibration v) { h_hid_SendVib(&g->h[0], &v); h_hid_SendVib(&g->h[1], &v); }
static int in_event; static pad fresh; static char no1_event, handheld_event;
int hle_signal_bound_system_event(void *e) {   // the game waits for the style event and goes on with the same rumble on the npad that now has the controller
    if (in_event && (e == &no1_event || e == &handheld_event)) { fresh = first(); send(&fresh, STRONG); }
    return 1;
}
static void show(const char *when) {
    printf("%s:", when);
    for (int p = 0; p < 2; p++) printf(" p%d %.2f/%.2f", p + 1, motors[p].motor[0].amplitude_low, motors[p].motor[1].amplitude_low);
    puts("");
}

int main(int argc, char **argv) {   // <case> <operation mode to change to>
    if (argc != 3) return 2;
    const char *c = argv[1]; int to = atoi(argv[2]);
    int one_player = !strcmp(c, "merged");
    h_hid_SetIds(one_player ? (uint32_t[]){NPAD_NO1, NPAD_HANDHELD} : (uint32_t[]){NPAD_NO1, NPAD_HANDHELD, 1}, one_player ? 2 : 3);
    h_hid_SetStyles(STYLE_FULLKEY | STYLE_HANDHELD);
    h_hid_BindStyleEv(&(uint32_t){NPAD_NO1}, &no1_event, 1); h_hid_BindStyleEv(&(uint32_t){NPAD_HANDHELD}, &handheld_event, 1);
    dm_pad_players(3); dm_haptics_init(sink, 1); dm_haptics_route(0, 1); dm_haptics_route(1, 1);   // two controllers, each with motors
    pad one = first(), two;
    send(&one, STRONG); show("rumble");
    if (!strcmp(c, "second")) { if (handles(&two, 1) != 2) return 3; send(&two, STRONG); show("both"); }
    in_event = !strcmp(c, "event");
    nxhost_graphics_mode_set(!strcmp(c, "scale") ? 2 : -1, to);
    in_event = 0;
    show("switched");
    if (!strcmp(c, "second")) { send(&two, OFF); show("second stopped"); return 0; }
    if (!strcmp(c, "scale")) { send(&one, OFF); show("stopped"); return 0; }
    if (!strcmp(c, "event")) { send(&fresh, OFF); show("stopped"); return 0; }
    send(&one, OFF); show("stopped");                    // the game's stop, on the handles it holds
    pad now = first(); send(&now, STRONG); show("rumble again");   // the next rumble, as strong as the one before
    send(&now, OFF); show("stopped again");
    return 0;
}
'''


@unittest.skipUnless(shutil.which('cc'), 'needs a C compiler')
class RumbleModeSwitch(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.build = tempfile.TemporaryDirectory(); b = Path(cls.build.name)
        (b / 'game_and_front.c').write_text(GAME_AND_FRONT, encoding='utf-8')
        (b / 'oe.c').write_text(AS_IS + '#include "hle_oe.c"\n', encoding='utf-8')
        flags = ['-D_GNU_SOURCE', '-D__ANDROID__=1', '-D_ASM_X86_SIGCONTEXT_H']
        if sys.platform == 'darwin':   # the two Linux headers plat.h names, for declarations nothing here uses
            (b / 'asm').mkdir(); (b / 'asm/sigcontext.h').write_text(''); (b / 'ucontext.h').write_text('#include <signal.h>\n')
            flags.append('-D_DARWIN_C_SOURCE')
        if os.uname().machine not in ('aarch64', 'arm64'): flags.append('-D__aarch64__=1')
        subprocess.run([sys.executable, str(REPO / 'games/game.py'), 'header', GAME, str(b / 'game_profile.h')], check=True, capture_output=True)
        r = subprocess.run(['cc', '-std=gnu11', '-O1', '-g', '-w', *flags, '-I', str(b), '-I', str(HOST), '-o', str(b / 'game'),
                            str(b / 'game_and_front.c'), str(b / 'oe.c'), str(HOST / 'hle_haptics.c'), '-lpthread', '-lm'], capture_output=True, text=True)
        assert r.returncode == 0, r.stderr[-4000:]
        cls.exe = b / 'game'

    @classmethod
    def tearDownClass(cls):
        cls.build.cleanup()

    def motors(self, case, start, to, *moments):
        """what player 1's and player 2's left/right motors do at these moments of a run that starts in one operation mode and is changed to another"""
        r = subprocess.run([str(self.exe), case, to], env=dict(os.environ, DM_OPMODE=start), capture_output=True, text=True, timeout=60)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr[-3000:])
        seen = dict(line.split(': ') for line in r.stdout.splitlines())
        return [f'{m}: {seen[m]}' for m in moments]

    def test_a_rumble_under_way_stops(self):
        for name, start, to in BOTH_WAYS:
            with self.subTest(name):
                self.assertEqual(self.motors('single', start, to, 'rumble', 'stopped', 'rumble again', 'stopped again'), [
                    'rumble: p1 0.60/0.60 p2 0.00/0.00',
                    'stopped: p1 0.00/0.00 p2 0.00/0.00',
                    'rumble again: p1 0.60/0.60 p2 0.00/0.00',   # the new npad's handles work at once, also for a value equal to the last
                    'stopped again: p1 0.00/0.00 p2 0.00/0.00'])

    def test_a_one_player_game_with_two_controllers(self):
        """both controllers are player 1 and rumble with it: both stop"""
        for name, start, to in BOTH_WAYS:
            with self.subTest(name):
                self.assertEqual(self.motors('merged', start, to, 'rumble', 'stopped', 'rumble again', 'stopped again'), [
                    'rumble: p1 0.60/0.60 p2 0.60/0.60',
                    'stopped: p1 0.00/0.00 p2 0.00/0.00',
                    'rumble again: p1 0.60/0.60 p2 0.60/0.60',
                    'stopped again: p1 0.00/0.00 p2 0.00/0.00'])

    def test_player_2_keeps_its_rumble(self):
        """player 2 stays on its npad, so its rumble goes on until the game stops it"""
        for name, start, to in BOTH_WAYS:
            with self.subTest(name):
                got = [m.split(' p2 ')[1] for m in self.motors('second', start, to, 'both', 'switched', 'second stopped')]
                self.assertEqual(got, ['0.60/0.60', '0.60/0.60', '0.00/0.00'])

    def test_a_rumble_sent_at_the_style_event_stays(self):
        """a game that takes the new npad's handles when its style event comes and sends the same value there"""
        for name, start, to in BOTH_WAYS:
            with self.subTest(name):
                self.assertEqual(self.motors('event', start, to, 'switched', 'stopped'), ['switched: p1 0.60/0.60 p2 0.00/0.00', 'stopped: p1 0.00/0.00 p2 0.00/0.00'])

    def test_the_graphics_scale_alone_stops_nothing(self):
        self.assertEqual(self.motors('scale', DOCKED, DOCKED, 'switched', 'stopped'), ['switched: p1 0.60/0.60 p2 0.00/0.00', 'stopped: p1 0.00/0.00 p2 0.00/0.00'])


if __name__ == '__main__':
    unittest.main()
