"""OLED protection for a companion on a screen of its own (dev.peanuts.companion.CompanionIdle, CompanionPage; Settings › Screens › OLED protection, on by default on
the AYN Thor only; the in-game menu's Display tab for one game): the timing, the line's places and the device default on the JVM (app/src/jvmtest's
CompanionIdleJvmTest; skipped without a JDK), and the wiring: only the pages with a screen of their own get it, a touch on the page starts the minute over,
the black screen takes the tap that wakes it, frames are not drawn under it, and the in-game switch reaches the pages that show at once."""
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
APP = REPO / 'app/src'
PEANUTS = APP / 'main/java/dev/peanuts'


def read(name):
    return (PEANUTS / name).read_text(encoding='utf-8')


@unittest.skipUnless(shutil.which('javac') and shutil.which('java'), 'no JDK')
class Jvm(unittest.TestCase):
    def test_jvm(self):
        with tempfile.TemporaryDirectory(prefix='companionidle_') as t:
            subprocess.run(['javac', '-encoding', 'UTF-8', '-Xlint:all', '-Werror', '-d', t, str(PEANUTS / 'companion/CompanionIdle.java'),
                            str(APP / 'jvmtest/java/dev/peanuts/companion/CompanionIdleJvmTest.java')], check=True)
            r = subprocess.run(['java', '-cp', t, 'dev.peanuts.companion.CompanionIdleJvmTest'], capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            self.assertRegex(r.stdout, r'^ok \d+')

    def test_animation_jvm(self):
        with tempfile.TemporaryDirectory(prefix='oledanimation_') as t:
            subprocess.run(['javac', '-encoding', 'UTF-8', '-Xlint:all', '-Werror', '-d', t, str(PEANUTS / 'companion/OledAnimation.java'),
                            str(APP / 'jvmtest/java/dev/peanuts/companion/OledAnimationJvmTest.java')], check=True)
            r = subprocess.run(['java', '-cp', t, 'dev.peanuts.companion.OledAnimationJvmTest'], capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            self.assertRegex(r.stdout, r'^ok \d+')


class Wiring(unittest.TestCase):
    def test_pure_java(self):
        self.assertNotIn('import android', read('companion/CompanionIdle.java'), 'the JVM test compiles it without Android')
        self.assertNotIn('android.', read('companion/OledAnimation.java'), 'the JVM test compiles it without Android')

    def test_your_own_animation(self):
        lib = (PEANUTS / 'ui/LibrarySettings.java').read_text(encoding='utf-8')
        oled = lib[lib.index('"OLED protection"'):lib.index('// Companion on a TV')]
        self.assertIn('new PUi.Setting(a, "", "Animation", null).chevron(a).value(OledAnimationUi.label(a));', oled, 'with Black after and Animation loops')
        self.assertIn('if (OledAnimationUi.result(a, request, result, data)) return true;', lib, "the picker's answer")
        ui = (PEANUTS / 'ui/OledAnimationUi.java').read_text(encoding='utf-8')
        self.assertIn('public static final int REQ_FILE = 96;', ui)
        self.assertIn('new String[] {"image/gif", "image/webp"}', ui, 'animated GIF and WebP')
        take = ui[ui.index('private static String[] take('):ui.index('private static byte[] readAtMost(')]
        for check in ('b.length > OledAnimation.MAX_BYTES', '!info.animated()', '!(d instanceof AnimatedImageDrawable)', 'lit > OledAnimation.LIT_WARN'):
            self.assertIn(check, take)
        self.assertLess(take.index('!(d instanceof AnimatedImageDrawable)'), take.index('PeanutsPrefs.companionOledAnimation(c, name);'), 'kept only once Android plays it')
        self.assertLess(take.index('tmp.renameTo(f)'), take.index('PeanutsPrefs.companionOledAnimation(c, name);'), 'the copy is whole before the setting names it')
        self.assertNotIn('runOnUiThread', take, 'read and checked off the UI thread')
        page = read('companion/CompanionPage.java')
        self.assertIn('            loadAnimation();\n        }', page, 'only on a screen of its own')
        self.assertIn('idle.loopMs(info.ms);', page[page.index('private void loadAnimation()'):page.index('private void protect()')], "its play-through is the loop")
        cover = read('companion/OledCover.java')
        load = cover[cover.index('public boolean loadAnimation('):]
        self.assertIn('new Thread(', load, 'read off the UI thread')
        self.assertIn('ring.setVisibility(View.GONE);', load, 'in place of the ring')
        frame = cover[cover.index('public void frame('):cover.index('public void stopAnimation()')]
        self.assertIn('if (ra > 0f && !animDrawable.isRunning()) animDrawable.start();', frame)
        self.assertIn('else if (ra == 0f && animDrawable.isRunning()) animDrawable.stop();', frame, 'no work while it does not show')
        self.assertIn('cover.stopAnimation();', page[page.index('private void uncover(String why)'):], 'stopped when the page comes back')

    def test_preview(self):
        lib = (PEANUTS / 'ui/LibrarySettings.java').read_text(encoding='utf-8')
        oled = lib[lib.index('"OLED protection"'):lib.index('// Companion on a TV')]
        self.assertIn('new PUi.Setting(a, "", "Preview OLED protection", null)', oled)
        self.assertIn('OledPreview.show(a)', oled)
        pv = (PEANUTS / 'ui/OledPreview.java').read_text(encoding='utf-8')
        self.assertIn('new OledCover(a)', pv, "the companion's own black screen")
        self.assertIn('PeanutsPrefs.companionOledLoops(a)', pv, "Settings' loops")
        self.assertIn('cover.loadAnimation((name, info) -> idle.loopMs(info.ms));', pv, "Settings' animation, its loop")
        self.assertIn('cover.frame(idle, idle.coveredFor(now), android.animation.ValueAnimator.areAnimatorsEnabled());', pv)
        self.assertIn('if (e.getActionMasked() == MotionEvent.ACTION_DOWN) d.dismiss();', pv, 'a tap closes it')
        self.assertIn('cover.stopAnimation();', pv[pv.index('setOnDismissListener'):], 'nothing plays once closed')
        self.assertIn('if (!open[0]) return;', pv, 'no frames once closed')
        self.assertIn('SystemBars.watch(d.getWindow());', pv, 'the bars as every launcher window has them (test_landscape_bars)')

    def test_only_a_screen_of_its_own(self):
        self.assertIn('new CompanionPage(getContext(), getWindow(), gameName, false, true)', read('companion/CompanionPresentation.java'))
        self.assertIn('new CompanionPage(this, p, i.getStringExtra("name"), false, true)', read('companion/CompanionScreen.java'))
        self.assertIn('new CompanionPage(getContext(), getWindow(), gameName);', read('companion/CompanionDialog.java'), 'over the game: opened on purpose')
        self.assertIn('new CompanionPage(game, null, game.getIntent().getStringExtra("name"), true);', read('companion/CompanionBeside.java'), "beside it: the game's screen")
        page = read('companion/CompanionPage.java')
        self.assertIn('this.ownScreen = ownScreen && !beside && window != null;', page)
        self.assertIn('if (ownScreen) {', page)
        self.assertIn('oled = PeanutsPrefs.companionOled(getContext(), id);', page, "the game's own choice, else the setting")

    def test_default_by_device(self):
        prefs = read('PeanutsPrefs.java')
        self.assertIn('getBoolean("companion_oled", CompanionIdle.onByDefault(android.os.Build.MANUFACTURER, android.os.Build.MODEL))', prefs)
        game = prefs[prefs.index('public static boolean companionOled(Context c, String titleId)'):]
        self.assertIn('"peanuts_panel"', game[:game.index('}')], "a game's own choice is in the game process's file, as gamePage")

    def test_centre_pure_black_white_ring(self):
        page = read('companion/CompanionPage.java')
        self.assertIn('cover = new OledCover(getContext());', page, "the black screen Settings' preview shows too")
        cover = read('companion/OledCover.java')
        self.assertIn('setBackgroundColor(0xFF000000);', cover, "pure black: an OLED panel's pixels are off")
        self.assertIn('new LayoutParams(LayoutParams.WRAP_CONTENT, LayoutParams.WRAP_CONTENT, Gravity.CENTER)', cover, 'the line in the centre')
        self.assertIn('new LayoutParams(size, size, Gravity.CENTER)', cover, 'the ring in the centre')
        self.assertIn('new LayoutParams(box, box, Gravity.CENTER)', cover, 'your animation in the centre')
        self.assertNotIn('setTranslation', cover, 'nothing moves off the centre')
        ring = read('companion/CompanionRing.java')
        self.assertIn('paint.setColor(0xFFFFFFFF);', ring, 'only white')
        self.assertIn('CompanionIdle.ringArc(ms)', ring)
        self.assertNotIn('Bitmap', ring, 'drawn, no picture')
        frame = cover[cover.index('public void frame('):cover.index('public void stopAnimation()')]
        self.assertIn('if (ra > 0f) ring.at(idle.ringMs(since));', frame, 'it is drawn only while it shows')
        protect = page[page.index('private void protect()'):page.index('/** The pages that show now')]
        self.assertIn('cover.frame(idle, since, android.animation.ValueAnimator.areAnimatorsEnabled());', protect)

    def test_wait_and_loops_are_settings(self):
        page = read('companion/CompanionPage.java')
        self.assertIn('new CompanionIdle(android.os.SystemClock.elapsedRealtime(), PeanutsPrefs.companionOledMinutes(getContext(), id), '
                      'PeanutsPrefs.companionOledLoops(getContext(), id))', page, "Black after and Animation loops, the game's own, read as the page is made")
        prefs = read('PeanutsPrefs.java')
        self.assertIn('getInt("companion_oled_minutes", CompanionIdle.MINUTES[0])', prefs, 'a minute by default')
        self.assertIn('getInt("companion_oled_loops", CompanionIdle.LOOPS[0])', prefs, 'one loop by default')
        lib = (PEANUTS / 'ui/LibrarySettings.java').read_text(encoding='utf-8')
        oled = lib[lib.index('"OLED protection"'):lib.index('// Companion on a TV')]
        self.assertIn('numberRow(a, card, "Black after", dev.peanuts.companion.CompanionIdle.MINUTES', oled, 'beside OLED protection, on a device with a second screen')
        self.assertIn('numberRow(a, card, "Animation loops", dev.peanuts.companion.CompanionIdle.LOOPS', oled)

    def test_in_game_switch(self):
        rows = (PEANUTS / 'ingame/OledRows.java').read_text(encoding='utf-8')
        self.assertIn('if (!dev.peanuts.companion.Companion.oledOffered(a)) return;', rows, "shown while the game's companion has a screen of its own")
        self.assertIn('dev.peanuts.companion.Companion.oled(a, checked)', rows, 'On')
        self.assertIn('choice(a, box, "Black after", dev.peanuts.companion.CompanionIdle.MINUTES', rows)
        self.assertIn('dev.peanuts.companion.Companion.oledMinutes(a, m)', rows)
        self.assertIn('choice(a, box, "Animation loops", dev.peanuts.companion.CompanionIdle.LOOPS', rows)
        self.assertIn('dev.peanuts.companion.Companion.oledLoops(a, n)', rows)
        self.assertNotIn('Settings \u203a', rows, 'all three here, nothing sent to Settings')
        side = (APP / 'main/java/dev/peanuts/app/SidePanel.java').read_text(encoding='utf-8')
        display = side[side.index('private void display() {'):side.index('private void controls() {')]
        self.assertIn('dev.peanuts.ingame.OledRows.rows(act, box);   // the companion', display, "on the Display tab, a one-line hook in upstream's file")
        self.assertLess(display.index('OledRows.rows('), display.index('head("CRT filter")'), 'its own section, before the CRT filter')
        self.assertNotIn('OLED', (PEANUTS / 'ingame/PeanutsTab.java').read_text(encoding='utf-8'), 'no longer on the Peanuts tab')
        hud = (PEANUTS / 'overlay/HudSettings.java').read_text(encoding='utf-8')
        take = hud[hud.index('java.util.List<View> itemBoxes'):hud.index('for (View v : itemBoxes) box.removeView(v);')]
        self.assertIn('else if (after) itemBoxes.add(v);', take, "the overlay takes only its own item switches, not the tab's On above it (hidden under Custom)")
        comp = read('companion/Companion.java')
        turn = comp[comp.index('public static void oled(android.content.Context c, boolean on)'):]
        self.assertLess(turn.index('PeanutsPrefs.companionOled(c, id, on);'), turn.index('CompanionPage.oledChanged(c);'), 'stored, then the pages follow it')
        for setter, store in (('oledMinutes(android.content.Context c, int minutes)', 'PeanutsPrefs.companionOledMinutes(c, id, minutes);'),
                              ('oledLoops(android.content.Context c, int loops)', 'PeanutsPrefs.companionOledLoops(c, id, loops);')):
            body = comp[comp.index('public static void ' + setter):]
            self.assertLess(body.index(store), body.index('CompanionPage.oledChanged(c);'), setter)
        offered = comp[comp.index('public static boolean oledOffered(Activity game)'):comp.index('public static boolean oled(android.content.Context c)')]
        self.assertIn('if (CompanionPage.oledHere()) return true;', offered)
        self.assertIn('hasSecondDisplay(game) && !CompanionSection.secondScreen(game, id).equals(CompanionSection.OFF) && companionInstalled(game, id)', offered,
                      'not only a live page: the menu can be built before one starts')
        prefs = read('PeanutsPrefs.java')
        self.assertIn('"oled_minutes_" + titleId', prefs)
        self.assertIn('"oled_loops_" + titleId', prefs)
        page = read('companion/CompanionPage.java')
        changed = page[page.index('static void oledChanged(Context c)'):page.index('private void uncover()')]
        self.assertIn('if (was) p.uncover("the in-game menu");', changed, 'off while black brings the page back')
        self.assertIn('p.idle.set(minutes, loops)', changed, 'Black after and Animation loops at once')
        self.assertIn('live.add(this);', page)
        self.assertIn('live.remove(this);', page)

    def test_touches_and_frames(self):
        page = read('companion/CompanionPage.java')
        touch = page[page.index('private boolean onPageTouch'):]
        self.assertLess(touch.index('idle.touched('), touch.index('tellPanel();'), 'every touch on the page starts the minute over, before anything else')
        cover = page[page.index('private View makeCover()'):page.index('private void protect()')]
        self.assertIn('return true;   // nothing under the cover gets this gesture', cover)
        self.assertIn('if (fresh && !covered())', page, 'no frame is drawn under the black screen')
        self.assertIn('Bridge.frameAgain()', page[page.index('private void uncover()'):])
        self.assertIn('if (idle != null && oled) protect();', page)
        oled = page[page.index('private void protect()'):page.index('/** How many pages show now')]
        self.assertNotIn('applyBrightness(', oled, "the black screen keeps the screen's brightness: black is off on OLED, and a lower one hid the line")
        self.assertIn('text.setTextColor(0xFFE0E0E0);', read('companion/OledCover.java'), 'a line easy to read')
        self.assertNotIn('Bridge.present(false)', page[page.index('private void protect()'):page.index('void start()')], 'the runtime still sees the page shown')


if __name__ == '__main__':
    unittest.main()
