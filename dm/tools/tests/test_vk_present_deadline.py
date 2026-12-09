# PEANUTS: exercise the production present scheduling block with controlled queue delays.
"""A present deadline must use readiness after GPU and queue waits."""
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[3]


class PresentDeadline(unittest.TestCase):
    @unittest.skipUnless(shutil.which('cc'), 'C compiler required')
    def test_post_submit_deadline_and_error_paths(self):
        source = (ROOT / 'dm/gfx/vk_android/vka_present.c').read_text()
        timing_at = source.index('uint64_t want = 0, period =', source.index('static int present_one('))
        timing_end = source.index('// The frame done on the GPU', timing_at) if timing_at < source.index('// The frame done on the GPU') else 0
        submit_at = source.index('void vka_qhold_add(int k, uint64_t ns); uint64_t th0 = now_ns();')
        end = source.index('    g_fr[k].held = im;', submit_at)
        # Include an early scheduling block when testing the old ordering, so
        # the same harness reproduces its stale deadline rather than duplicating
        # the corrected algorithm in the test.
        early = source[timing_at:timing_end] if timing_at < submit_at else ''
        tail = source[submit_at:end]
        preamble = r'''
#include <assert.h>
#include <stdint.h>
#include <stddef.h>
#include <stdatomic.h>
#include "dm/gfx/vk_android/vka_panel.h"
typedef int VkResult;
enum { VK_ERROR_DEVICE_LOST = -4, VK_STRUCTURE_TYPE_PRESENT_TIMES_INFO_GOOGLE = 1,
       VK_STRUCTURE_TYPE_PRESENT_INFO_KHR = 2 };
typedef struct { uint32_t presentID; uint64_t desiredPresentTime; } VkPresentTimeGOOGLE;
typedef struct { int sType; const void *pNext; unsigned swapchainCount; const VkPresentTimeGOOGLE *pTimes; } VkPresentTimesInfoGOOGLE;
typedef struct { int sType; const VkPresentTimesInfoGOOGLE *pNext; unsigned waitSemaphoreCount;
    const int *pWaitSemaphores; unsigned swapchainCount; const int *pSwapchains; const uint32_t *pImageIndices; } VkPresentInfoKHR;
static struct { int q, qmu, display_timing; } V = {1, 1, 1};
static struct { int fence; } g_fr[1];
static int g_sdone[1], g_swap, g_fg_on;
static uint64_t g_refresh_ns = 8437500, g_last_desired;
static vkpanel g_panel;
static vkgrid g_grid;
static _Atomic uint32_t g_grid_timed, g_grid_late, g_grid_presents;
static _Atomic uint64_t g_presentation_deadline; // PEANUTS: current display metadata
static uint64_t test_now, queue_delay, wait_delay, deadline;
static int submit_error, hung, submitted, presented, unlocked;
static int pushes; // PEANUTS: copy watcher entries queued (cw_push)
static int untimed_ok; // PEANUTS: a case whose period is no whole number of refreshes: the frame goes out untimed ("now" less half a refresh)
static void cw_push(uint32_t id, unsigned k) { (void)id; (void)k; pushes++; }
// PEANUTS: even frame pacing (vka_present.c pace_predict): the switches as the test sets them; the frame limit is test_lim
static vkpace g_pace;
static _Atomic uint32_t g_nc_rechained;
static int test_even, test_lim = 30;
static int vka_pace_even_on(int lim) { return test_even && lim >= VKPACE_EVEN_MIN_FPS; }
static int pace_nocatch(int even) { return even; }
static uint64_t pace_ahead_ns(int even) { return even ? 33000000 : 0; }
int nxhost_fps_limit_get(void);
static uint64_t now_ns(void) { return test_now; }
static int vka_hung(void) { return hung; }
#define VKA_ENV(k, fallback) (fallback)
#define VLOG(...) ((void)0) /* PEANUTS: diagnostic sink absent from this clock fixture. */
static void pthread_mutex_unlock(int *mu) { assert(mu == &V.qmu); unlocked++; }
void vka_qhold_add(int k, uint64_t ns) { (void)k; (void)ns; }
static VkResult submit(int q, int n, const void *si, int fence) {
    (void)q; (void)n; (void)si; (void)fence;
    assert(!unlocked); submitted++; test_now += queue_delay; return submit_error;
}
static VkResult present(int q, const VkPresentInfoKHR *pi) {
    (void)q; assert(submitted && !unlocked && pi->pNext);
    const VkPresentTimeGOOGLE *pt = pi->pNext->pTimes;
    assert(pt->presentID == 7); deadline = pt->desiredPresentTime;
    assert(deadline >= test_now || untimed_ok); presented++; return 0; // PEANUTS: untimed_ok
}
static struct { VkResult (*vkQueueSubmit)(int, int, const void *, int);
    VkResult (*vkQueuePresentKHR)(int, const VkPresentInfoKHR *); } vk = {submit, present};
typedef struct { double period, hold; uint64_t ticket; } item;
static void exercise(void) {
    item value = {1. / 120, 0, 7}; const item *it = &value;
    uint32_t idx = 0; unsigned k = 0; int si = 0; VkResult r;
'''
        body = early + '\n    test_now += wait_delay;\n' + tail + '\n    (void)pr;\n}\n'
        cases = r'''
int nxhost_fps_limit_get(void) { return test_lim; } // PEANUTS: the frame limit a case sets (30 as before)
static void reset(void) {
    const uint64_t anchor = 1000000000;
    g_panel.period = g_refresh_ns; g_panel.last = anchor;
    g_grid.last = anchor; g_last_desired = 0;
    g_grid_timed = g_grid_late = g_grid_presents = 0;
    test_now = anchor + 2000000; queue_delay = wait_delay = deadline = 0;
    submit_error = hung = submitted = presented = unlocked = 0;
    pushes = 0; untimed_ok = 0; // PEANUTS: copy watcher
    g_pace = (vkpace){0}; g_nc_rechained = 0; test_even = 0; test_lim = 30; // PEANUTS: even frame pacing off
}
// PEANUTS: even frame pacing at a 60 fps limit (two refreshes a frame): the prediction made before the queue lock moves the chain under it, the frame and its hold are noted
static void even_pacing_cases(void) {
    const uint64_t anchor = 1000000000, r = g_refresh_ns;
    // a) the previous frame predicted a refresh late: the chain goes on from there, the copy is watched, the hold is 33 ms before the grid point
    reset(); test_even = 1; test_lim = 60;
    g_pace.valid = 1; g_pace.grid = g_grid.last; g_pace.pred = g_grid.last + r; g_pace.k = 1;
    exercise();
    assert(submitted == 1 && presented == 1 && unlocked == 1 && g_nc_rechained == 1 && !g_grid_late);
    assert(deadline == anchor + r + 2 * r - r / 2 && g_grid.last == anchor + 3 * r);
    assert(g_pace.valid && g_pace.grid == g_grid.last && g_pace.id == 7 && g_pace.k == 0 && !g_pace.pred);
    assert(g_pace.hold_until == g_pace.grid - 33000000 && pushes == 1);
    // b) the same at a 30 fps limit: DM_VK_PACE_EVEN does nothing (no re-chain, no hold, no watcher), the deadline as without it
    reset(); test_even = 1;
    g_pace.valid = 1; g_pace.grid = g_grid.last; g_pace.pred = g_grid.last + r; g_pace.k = 1;
    exercise();
    assert(presented == 1 && unlocked == 1 && !g_nc_rechained && !pushes);
    assert(deadline == anchor + 4 * r - r / 2 && !g_pace.valid && !g_pace.hold_until && !g_pace.pred);
    // b2) a 40 and a 45 fps limit (under VKPACE_EVEN_MIN_FPS): DM_VK_PACE_EVEN does nothing either, the deadline and the chain as without it
    //     (45 fps is no whole number of refreshes: both runs go out untimed)
    for (int lim = 40; lim <= 45; lim += 5) {
        reset(); test_lim = lim; untimed_ok = lim == 45;
        exercise();
        const uint64_t off_deadline = deadline, off_last = g_grid.last;
        reset(); test_even = 1; test_lim = lim; untimed_ok = lim == 45;
        g_pace.valid = 1; g_pace.grid = g_grid.last; g_pace.pred = g_grid.last + r; g_pace.k = 1;
        exercise();
        assert(presented == 1 && unlocked == 1 && !g_nc_rechained && !pushes);
        assert(deadline == off_deadline && g_grid.last == off_last && !g_pace.valid && !g_pace.hold_until && !g_pace.pred);
    }
    // c) a stale prediction (made for a frame the chain no longer ends at): not applied
    reset(); test_even = 1; test_lim = 60;
    g_pace.valid = 1; g_pace.grid = g_grid.last - 2 * r; g_pace.pred = g_grid.last + r; g_pace.k = 1;
    exercise();
    assert(presented == 1 && !g_nc_rechained && deadline == anchor + 2 * r - r / 2 && g_pace.valid && pushes == 1);
    // d) a 40 ms compositor lead: the frame takes the first grid point it can have, and the hold is never under the lead + 2 ms
    reset(); test_even = 1; test_lim = 60; g_presentation_deadline = 40000000;
    exercise();
    assert(presented == 1 && g_grid_late == 1 && g_pace.valid && g_pace.hold_until == g_pace.grid - 42000000);
    g_presentation_deadline = 0;
    // e) a failed submission and a hang: nothing presented, the lock dropped once, no chain to go on from and no hold
    for (int hang = 0; hang < 2; hang++) {
        reset(); test_even = 1; test_lim = 60;
        g_pace.valid = 1; g_pace.grid = g_grid.last; g_pace.pred = g_grid.last + r; g_pace.k = 1; g_pace.hold_until = 1;
        if (hang) hung = 1; else submit_error = -1;
        exercise();
        assert(!presented && unlocked == 1 && !g_pace.valid && !g_pace.hold_until && !g_pace.pred && !g_nc_rechained && !pushes);
    }
}
int main(void) {
    // The next four-refresh target is 33.75 ms after the anchor. A wait
    // consumes its half-refresh submission margin; the old code gave the
    // compositor an already elapsed deadline and still counted zero late.
    for (int phase = 0; phase < 3; phase++) {
        reset();
        wait_delay = phase == 0 ? 30000000 : phase == 2 ? 20000000 : 0;
        queue_delay = phase == 1 ? 30000000 : phase == 2 ? 10000000 : 0;
        exercise();
        assert(submitted == 1 && presented == 1 && unlocked == 1);
        assert(g_grid_timed == 1 && g_grid_presents == 1 && g_grid_late == 1);
    }
    reset(); exercise();
    assert(!pushes); // PEANUTS: no copy watcher without DM_VK_PRESENT_TRACE=2
    assert(g_grid_late == 0 && deadline == 1000000000 + 4 * g_refresh_ns - g_refresh_ns / 2);
    // PEANUTS: the API timestamp is still future, but Android's 11.333 ms queue deadline has elapsed for the old target.
    reset(); g_presentation_deadline = 11333333; test_now = 1000000000 + 27000000; exercise();
    assert(g_grid_late == 1 && g_grid.last >= test_now + g_presentation_deadline);
    g_presentation_deadline = 0;
    reset(); submit_error = -1; exercise();
    assert(submitted == 1 && !presented && unlocked == 1 && !g_grid_presents);
    reset(); hung = 1; exercise();
    assert(!submitted && !presented && unlocked == 1 && !g_grid_presents);
    even_pacing_cases(); // PEANUTS
    return 0;
}
'''
        with tempfile.TemporaryDirectory() as td:
            src, exe = Path(td) / 'present.c', Path(td) / 'present'
            src.write_text(preamble + body + cases)
            compiled = subprocess.run(['cc', '-std=c11', '-Wall', '-Wextra', '-Werror', '-I', str(ROOT), str(src), '-o', str(exe)], capture_output=True, text=True)
            self.assertEqual(compiled.returncode, 0, compiled.stderr)
            ran = subprocess.run([str(exe)], capture_output=True, text=True)
            self.assertEqual(ran.returncode, 0, ran.stderr)

    # PEANUTS: even frame pacing's gate (vka_present.c vka_pace_even_on, vka_pace_depth): the frame limiter's DM_FPS_LIMIT_DEPTH default is 1 only at a 60 fps limit
    @unittest.skipUnless(shutil.which('cc'), 'C compiler required')
    def test_even_pacing_gate_and_depth_default(self):
        source = (ROOT / 'dm/gfx/vk_android/vka_present.c').read_text()
        lines = [next(l for l in source.splitlines() if l.startswith(sig)) for sig in ('int vka_pace_even_on(int lim) {', 'int vka_pace_depth(int lim) {')]
        program = r'''
#include <assert.h>
#include <stdint.h>
#include <string.h>
#include "dm/gfx/vk_android/vka_panel.h"
static int env_even = -1, env_depth = -1;   // -1 = not set
static int test_env(const char *k, int fallback) {
    int v = !strcmp(k, "DM_VK_PACE_EVEN") ? env_even : !strcmp(k, "DM_FPS_LIMIT_DEPTH") ? env_depth : -1;
    return v < 0 ? fallback : v;
}
#define VKA_ENV(k, fallback) test_env(k, fallback)
''' + '\n'.join(lines) + r'''
int main(void) {
    static const int caps[] = {20, 30, 40, 45, 59, 60, 120};
    for (unsigned i = 0; i < sizeof caps / sizeof caps[0]; i++) {
        int lim = caps[i], on = lim >= 60;
        env_even = 1; env_depth = -1;
        assert(vka_pace_even_on(lim) == on && vka_pace_depth(lim) == on);   // the default: 1 at 60 fps or more, 0 below
        env_depth = 2; assert(vka_pace_depth(lim) == 2);                     // set on its own, it wins at any limit
        env_depth = 9; assert(vka_pace_depth(lim) == 0);                     // out of range: off
        env_even = 0; env_depth = -1;
        assert(!vka_pace_even_on(lim) && !vka_pace_depth(lim));            // the option off
        env_even = -1; assert(!vka_pace_even_on(lim) && !vka_pace_depth(lim));
    }
    return 0;
}
'''
        with tempfile.TemporaryDirectory() as td:
            src, exe = Path(td) / 'gate.c', Path(td) / 'gate'
            src.write_text(program)
            compiled = subprocess.run(['cc', '-std=c11', '-Wall', '-Wextra', '-Werror', '-I', str(ROOT), str(src), '-o', str(exe)], capture_output=True, text=True)
            self.assertEqual(compiled.returncode, 0, compiled.stderr)
            ran = subprocess.run([str(exe)], capture_output=True, text=True)
            self.assertEqual(ran.returncode, 0, ran.stderr)


if __name__ == '__main__':
    unittest.main()
