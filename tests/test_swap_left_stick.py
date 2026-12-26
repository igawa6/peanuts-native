"""A controller whose left stick and D-pad trade places for games (Controllers > Sticks, "Swap with the D-pad"; GitHub issue #1672).

Compiles the host's pure input part (engine/host/android/input_map.c) as it is into a harness and drives nxin_pad_out_sticks, where each controller's state for
the game is made. Swapped: a D-pad direction, by key, by hat or through the button map, is the left stick at full tilt and presses no D-pad button; the left stick,
with the player's dead zone and range, is the D-pad in eight directions; everything else is as without it. Not swapped, the default: whatever a controller does, the
game gets its buttons and sticks as they are. Then the way there: the setting's bit is the host's, and the page offers, resets and names it."""
from pathlib import Path
import re
import shutil
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
CTL = ROOT / 'app/src/main/java/dev/peanuts/controllers'
SWAP = 4   # PadSetup.invert()'s bit for the swap, as it goes to the host (NXIN_SWAP_LEFT)

HARNESS = r'''
#include "android/input_map.c"
#include <stdio.h>
#include <stdlib.h>

static int fails;
#define CHECK(c, ...) do { if (!(c)) { fails++; printf("FAIL %d: ", __LINE__); printf(__VA_ARGS__); printf("\n"); } } while (0)
#define PAD ((uint64_t)(DM_BTN_UP | DM_BTN_DOWN | DM_BTN_LEFT | DM_BTN_RIGHT))
typedef struct { uint64_t b; int32_t lx, ly, rx, ry; } out;
static out get(nxin_pad *p, nxin_sticks k, int invert) { out o; k.invert = invert; nxin_pad_out_sticks(p, &k, &o.b, &o.lx, &o.ly, &o.rx, &o.ry); return o; }
static const nxin_sticks plain = {{0.1f, 0.1f}, {0, 0}, {1, 1}, 0};
static uint64_t stick_dir(float deg, float m, nxin_sticks k) {   // what the left stick pushed m far at deg (0 right, 90 up) presses, swapped, from rest
    nxin_pad p = {0}; float a = deg * 0.017453292f;
    nxin_pad_axis(&p, AA_X, m * cosf(a)); nxin_pad_axis(&p, AA_Y, -m * sinf(a));
    out o = get(&p, k, SWAP); CHECK(!o.lx && !o.ly, "%g deg: the stick itself still tilts: %d %d", deg, o.lx, o.ly);
    return o.b;
}

static void dpad_to_stick(void) {
    static const int key[4] = {AK_DPAD_RIGHT, AK_DPAD_UP, AK_DPAD_LEFT, AK_DPAD_DOWN};
    for (int held = 0; held < 16; held++) {   // every combination of the four, by key and by hat
        int dx = (held & 1) - (held >> 2 & 1), dy = (held >> 1 & 1) - (held >> 3 & 1), full = dx && dy ? 23170 : DM_STICK_MAX;
        nxin_pad p = {0}; for (int i = 0; i < 4; i++) if (held >> i & 1) nxin_pad_key(&p, key[i], 1, 0);
        nxin_pad_key(&p, AK_BUTTON_B, 1, 0);
        out o = get(&p, plain, SWAP);
        CHECK(o.b == DM_BTN_A && o.lx == dx * full && o.ly == dy * full, "keys %x: buttons %#llx stick %d %d", held, (unsigned long long)o.b, o.lx, o.ly);
        if ((held & 5) == 5 || (held & 10) == 10) continue;   // a hat has no opposite directions
        nxin_pad q = {0}; nxin_pad_axis(&q, AA_HAT_X, (float)dx); nxin_pad_axis(&q, AA_HAT_Y, (float)-dy);
        o = get(&q, plain, SWAP);
        CHECK(!o.b && o.lx == dx * full && o.ly == dy * full, "hat %x: buttons %#llx stick %d %d", held, (unsigned long long)o.b, o.lx, o.ly);
    }
}
static void stick_to_dpad(void) {
    static const uint64_t want[8] = {DM_BTN_RIGHT, DM_BTN_RIGHT | DM_BTN_UP, DM_BTN_UP, DM_BTN_UP | DM_BTN_LEFT, DM_BTN_LEFT, DM_BTN_LEFT | DM_BTN_DOWN, DM_BTN_DOWN, DM_BTN_DOWN | DM_BTN_RIGHT};
    for (int i = 0; i < 8; i++) for (int off = -20; off <= 20; off += 10) {   // eight even directions, 45 degrees each
        uint64_t b = stick_dir(i * 45.f + off, 1, plain);
        CHECK(b == want[i], "%d degrees: %#llx", i * 45 + off, (unsigned long long)b);
    }
    // on above half the way past the dead zone (0.55 of the travel here), off below 0.4 of it (0.46), whichever way it is pushed
    CHECK(!stick_dir(0, 0.5f, plain) && stick_dir(0, 0.6f, plain) == DM_BTN_RIGHT && !stick_dir(45, 0.5f, plain) && stick_dir(45, 0.6f, plain) == (DM_BTN_RIGHT | DM_BTN_UP), "from half its way");
    nxin_pad p = {0}; int on[5]; const float at[5] = {0.5f, 0.6f, 0.5f, 0.4f, 0.5f};
    for (int i = 0; i < 5; i++) { nxin_pad_axis(&p, AA_X, at[i]); on[i] = get(&p, plain, SWAP).b == DM_BTN_RIGHT; }
    CHECK(!on[0] && on[1] && on[2] && !on[3] && !on[4], "no flicker at the edge: %d %d %d %d %d", on[0], on[1], on[2], on[3], on[4]);
    // the player's own dead zone and range hold for it; the anti-dead-zone, made for a game's stick, does not make a resting stick press
    nxin_sticks k = plain; k.dz[0] = 0.4f; CHECK(!stick_dir(0, 0.6f, k) && stick_dir(0, 0.8f, k) == DM_BTN_RIGHT, "dead zone 0.4");
    k = plain; k.range[0] = 0.7f; CHECK(stick_dir(0, 0.45f, k) == DM_BTN_RIGHT, "range 0.7");
    k = plain; k.anti[0] = 0.6f; CHECK(!stick_dir(0, 0.2f, k) && stick_dir(0, 0.6f, k) == DM_BTN_RIGHT, "anti-dead-zone 0.6");
}
static void with_a_map(void) {   // the button map first: what it makes a direction tilts the stick, what it takes from the D-pad does not
    nxin_map m; char bad[8]; CHECK(nxin_map_parse(&m, "BUTTON_C=UP,DPAD_UP=ZL,DPAD_LEFT=NONE", bad, sizeof bad) == 3, "map: %s", bad);
    nxin_pad p = {.map = &m}; nxin_pad_key(&p, AK_DPAD_UP, 1, 0); nxin_pad_key(&p, AK_DPAD_LEFT, 1, 0);
    out o = get(&p, plain, SWAP); CHECK(o.b == DM_BTN_ZL && !o.lx && !o.ly, "mapped away: %#llx %d %d", (unsigned long long)o.b, o.lx, o.ly);
    nxin_pad_key(&p, AK_BUTTON_C, 1, 0);
    o = get(&p, plain, SWAP); CHECK(o.b == DM_BTN_ZL && !o.lx && o.ly == DM_STICK_MAX, "mapped to up: %#llx %d %d", (unsigned long long)o.b, o.lx, o.ly);
}
static float unit(void) { return (float)(rand() % 2001 - 1000) / 1000; }
static void the_rest_as_it_was(void) {   // random controllers, moved step by step (the triggers have state), beside one that never heard of the swap
    static const int keys[] = {AK_BUTTON_A, AK_BUTTON_B, AK_BUTTON_X, AK_BUTTON_Y, AK_BUTTON_L1, AK_BUTTON_R1, AK_BUTTON_L2, AK_BUTTON_R2, AK_BUTTON_THUMBL, AK_BUTTON_THUMBR, AK_BUTTON_START, AK_BUTTON_SELECT, AK_DPAD_UP, AK_DPAD_DOWN, AK_DPAD_LEFT, AK_DPAD_RIGHT};
    static const int axes[] = {AA_X, AA_Y, AA_Z, AA_RZ, AA_LTRIGGER, AA_RTRIGGER, AA_HAT_X, AA_HAT_Y};
    srand(1672); const int before = fails;
    for (int n = 0; n < 200; n++) {
        nxin_pad off = {0}, on = {0}; uint64_t held = 0; int zl = 0, zr = 0;
        nxin_sticks k = {{(float)(rand() % 41) / 100, (float)(rand() % 41) / 100}, {n % 3 ? 0 : 0.3f, 0}, {0.7f + (float)(rand() % 61) / 100, 1}, 0};
        for (int s = 0; s < 100; s++) {
            int i = rand() % 16, down = rand() % 2, a = rand() % 8, inv = rand() % 4; float v = a >= 6 ? (float)(rand() % 3 - 1) : unit();
            nxin_pad_key(&off, keys[i], down, 0); nxin_pad_key(&on, keys[i], down, 0); nxin_pad_axis(&off, axes[a], v); nxin_pad_axis(&on, axes[a], v);
            held = down ? held | nxin_key_button(keys[i], 0) : held & ~nxin_key_button(keys[i], 0);
            zl = off.lt > (zl ? 0.4f : 0.5f); zr = off.rt > (zr ? 0.4f : 0.5f);
            // not swapped: the buttons held, the triggers and the hat, and each stick through its own dead zone and range, only the right one inverted
            uint64_t b = held | (zl ? DM_BTN_ZL : 0) | (zr ? DM_BTN_ZR : 0) | (off.hat_x < 0 ? DM_BTN_LEFT : off.hat_x > 0 ? DM_BTN_RIGHT : 0) | (off.hat_y < 0 ? DM_BTN_UP : off.hat_y > 0 ? DM_BTN_DOWN : 0);
            int32_t lx, ly, rx, ry; nxin_stick_range(off.lx, off.ly, k.dz[0], k.anti[0], k.range[0], &lx, &ly); nxin_stick_range(off.rx, off.ry, k.dz[1], k.anti[1], k.range[1], &rx, &ry);
            if (inv & 1) rx = -rx; if (inv & 2) ry = -ry;
            out o = get(&off, k, inv), w = get(&on, k, inv | SWAP);
            CHECK(o.b == b && o.lx == lx && o.ly == ly && o.rx == rx && o.ry == ry, "off, controller %d step %d: %#llx %d %d %d %d, not %#llx %d %d %d %d", n, s, (unsigned long long)o.b, o.lx, o.ly, o.rx, o.ry, (unsigned long long)b, lx, ly, rx, ry);
            CHECK((w.b & ~PAD) == (b & ~PAD) && w.rx == rx && w.ry == ry, "on, controller %d step %d: more than the left stick and the D-pad changed", n, s);
            if (fails > before + 20) return;
        }
    }
}
int main(void) {
    dpad_to_stick(); stick_to_dpad(); with_a_map(); the_rest_as_it_was();
    if (fails) { printf("%d failures\n", fails); return 1; }
    printf("ok\n");
    return 0;
}
'''


class Host(unittest.TestCase):
    @unittest.skipUnless(shutil.which('cc'), 'no C compiler')
    def test_what_the_game_gets(self):
        with tempfile.TemporaryDirectory() as d:
            src, exe = Path(d) / 't.c', Path(d) / 't'
            src.write_text(HARNESS, encoding='utf-8')
            c = subprocess.run(['cc', '-O1', '-w', f'-DSWAP={SWAP}', '-I', str(ROOT / 'engine/host'), '-o', str(exe), str(src), '-lm'], capture_output=True, text=True)
            self.assertEqual(c.returncode, 0, c.stderr)
            r = subprocess.run([str(exe)], capture_output=True, text=True, timeout=60)
            self.assertEqual((r.returncode, r.stdout.strip()), (0, 'ok'), r.stdout[:4000] + r.stderr)


class Setting(unittest.TestCase):
    def test_the_bit_is_the_hosts(self):
        """PadSetup.invert() goes to the host as it is (GameActivity.padSetup); ControllersJvmTest checks what is stored"""
        host = (ROOT / 'engine/host/android/input_map.h').read_text(encoding='utf-8')
        self.assertEqual(int(re.search(r'NXIN_SWAP_LEFT = (\d+)', host).group(1)), SWAP)
        self.assertIn(f'(swapLeft ? {SWAP} : 0)', (CTL / 'PadSetup.java').read_text(encoding='utf-8'))

    def test_the_page_has_it(self):
        page = (CTL / 'ControllersActivity.java').read_text(encoding='utf-8')
        self.assertIn('"Swap with the D-pad"', page)
        self.assertIn('t.invertRightX = t.invertRightY = t.swapLeft = false;', page, 'Reset turns it off')
        self.assertIn('". Left stick and D-pad swapped"', page, "the controller's Sticks row says so")
        self.assertIn('s.invertRightX || s.invertRightY ? ". Right stick inverted" : ""', page, 'and does not call a swap an inverted stick')


if __name__ == '__main__':
    unittest.main()
