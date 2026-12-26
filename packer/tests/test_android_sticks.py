"""The on-screen sticks' modes (TouchControls.java, StickFloat.java with app/src/jvmtest's StickFloatJvmTest), each stick its own from the layout: Fixed,
Floating (a touch near a stick takes it where it lands, the host's own hit test first), Hidden (each stick takes its half of the view) or, for the right stick,
Swipe (the finger's movement tilts it). The JVM part is skipped without a JDK."""
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
JAVA = REPO / 'app/src/main/java/dev/peanuts/app'
TESTS = REPO / 'app/src/jvmtest/java/dev/peanuts/app'


class Wiring(unittest.TestCase):
    def test_each_stick_its_mode_from_the_layout(self):
        t = (JAVA / 'TouchControls.java').read_text(encoding='utf-8')
        # the mode is the layout's (a screen without one: Settings' Left stick / Right stick); only a stick that is not Fixed is parked for the host
        self.assertIn('smode[right ? 1 : 0] = StickFloat.mode(gm != null ? gm : c.mode);', t)   # a game's own Left / Right stick (its page) over its layout's
        self.assertIn('if (!placed) c.mode = stickMode(getContext(), right);', t)
        self.assertIn('(kind[i] == STICK && smode[stick[i]] != StickFloat.FIXED ? PARK : 0)', t)
        # Swipe: the movement and its time go to the stick's own StickFloat.Swipe, down and lifted; a tap or a rested thumb leaves by the return before it
        self.assertIn('if (up) v.lift(x, y, t, floatR[s], swipeSens); else v.move(x, y, t, floatR[s], swipeSens);\n                turn(s);\n                return;', t)
        self.assertIn('StickFloat.Swipe v = swipe[s];', t)
        self.assertLess(t.index('if (st == StickFloat.TAP && input) tap(s'), t.index('swipe[s].from(waitX[s], waitY[s], came);'))
        # a MOVE holds every finger, the ones that did not move too: such an event leaves the stick and its rest timer alone (it brought the stick back to its centre)
        still = t.index('if (!up && v.still(x, y)) return;')
        self.assertLess(t.index('if (smode[s] == StickFloat.SWIPE) {   // the finger'), still)
        self.assertLess(still, t.index('v.move('))

    def test_a_swipe_never_leaves_its_stick_tilted(self):
        t = (JAVA / 'TouchControls.java').read_text(encoding='utf-8')
        # the stick turns on after the finger lifted, so its pointer in the host is its own: not one of Android's ids (to 31), the stick taps' (32, 33) or the timed buttons' (from 40)
        self.assertIn('SWIPE_ID = 34;', t)
        self.assertIn('Native.touch2(MotionEvent.ACTION_POINTER_DOWN, 32 + s, x, y, 0);', t)
        self.assertIn('TIMED_ID = 40;', t)
        # one way to the host, and the timer that ends the tilt is set before it goes out; the timer looks at no finger
        self.assertEqual(t.count('SWIPE_ID + s'), 1)
        self.assertRegex(t, r'private void turn\(int s\) \{\n[^\n]*\n\s*removeCallbacks\(rest\[s\]\);\n\s*if \(v\.hold > 0\) postDelayed\(rest\[s\], v\.hold\);\n\s*int act = v\.tell\(\);')
        self.assertRegex(t, r'private void restStick\(int s\) \{\n\s*swipe\[s\]\.rest\(\); turn\(s\);')
        # whatever lets go of the fingers ends the turn first: with the timed buttons for a new layout, the controls hidden or edited, a cancelled gesture and the view gone
        # (stopTimed: tests/test_touch_controls.py has its callers), the menu, a dialog and the game leaving the screen (releaseTimed), and Pause
        self.assertIn('void stopSwipe() { for (int s = 0; s < 2; s++) { swipe[s].rest(); turn(s); } }', t)
        self.assertIn('private void stopTimed() {\n        stopSwipe();', t)
        self.assertIn('void releaseTimed() {\n        stopSwipe();\n        if (', t)
        self.assertRegex((JAVA / 'GameActivity.java').read_text(encoding='utf-8'), r'void pause\(\) \{\n[^\n]*return;\n\s*paused = true;\n\s*if \(controls != null\) controls\.stopSwipe\(\);')

    def test_floated_stick_drawn_under_the_thumb_at_touch_down(self):
        t = (JAVA / 'TouchControls.java').read_text(encoding='utf-8')
        # drawn where the thumb came down while its input still waits for the first move, not only once it moved (the stick stayed home until then)
        self.assertIn('boolean fl = floatId[s] >= 0;', t)
        self.assertNotIn('floatId[s] >= 0 && waitT[s] < 0;   // Floating', t)
        # the touch-down redraws in its own frame; a touch that turns out a tap draws the stick back home
        self.assertRegex(t, r'waitT\[s\] = e\.getEventTime\(\);[^\n]*\n\s*invalidate\(\);')
        self.assertIn('floatId[s] = -1; invalidate();   // drawn back home\n                    if (st == StickFloat.TAP', t)


@unittest.skipUnless(shutil.which('javac') and shutil.which('java'), 'no JDK')
class SticksJvm(unittest.TestCase):
    def test_pick(self):
        with tempfile.TemporaryDirectory() as d:
            c = subprocess.run(['javac', '-Xlint:all', '-Werror', '-encoding', 'UTF-8', '-d', d, str(JAVA / 'StickFloat.java'), str(TESTS / 'StickFloatJvmTest.java')],
                               capture_output=True, text=True)
            self.assertEqual(c.returncode, 0, c.stderr)
            r = subprocess.run(['java', '-cp', d, 'dev.peanuts.app.StickFloatJvmTest'], capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stderr)
            self.assertEqual(r.stdout.strip(), 'ok')


if __name__ == '__main__':
    unittest.main()
