"""Home's filter row shows only what has games: dev.peanuts.ui.HomeFilters (on the JVM with app/src/jvmtest's HomeFiltersJvmTest; skipped without a
JDK) says which chips show, and Library.render and its L/R shoulder keys follow it. A chip with no games ("Build needed 0", "Not Supported Yet 0") is not
shown, and when one state has every game the chip row goes ("All 12" beside "Ready 12" said the same twice), while Find, Sort, View and Build all stay
(in the header, or the dock on a phone held upright). The
Building chip is as before, the hidden-games toggle shows while games are hidden, and a chosen filter whose last game left goes back to All.
Settings › Library › Hide unsupported games (GitHub issue #3162, off by default) leaves the unsupported games out of All, but never one the player has
something of, and says so when that leaves nothing."""
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
UI = REPO / 'app/src/main/java/dev/peanuts/ui'
TEST = REPO / 'app/src/jvmtest/java/dev/peanuts/ui/HomeFiltersJvmTest.java'


def method(src, signature):
    """The body of the method whose declaration contains signature (up to the closing brace at four spaces)"""
    i = src.index(signature)
    j = src.index('\n    }\n', i)
    return src[i:j]


@unittest.skipUnless(shutil.which('javac') and shutil.which('java'), 'no JDK')
class Rules(unittest.TestCase):
    def test_jvm(self):
        with tempfile.TemporaryDirectory(prefix='homefilters_') as t:
            subprocess.run(['javac', '-encoding', 'UTF-8', '-Xlint:all', '-Werror', '-d', t, str(UI / 'HomeFilters.java'), str(TEST)], check=True)
            r = subprocess.run(['java', '-cp', t, 'dev.peanuts.ui.HomeFiltersJvmTest'], capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            self.assertRegex(r.stdout, r'^ok \d+')


class Library(unittest.TestCase):
    def setUp(self):
        self.src = (UI / 'Library.java').read_text(encoding='utf-8')
        self.render = method(self.src, 'private void render() {')

    def test_same_filters(self):
        self.assertIn('ALL = HomeFilters.ALL, BUILDING = HomeFilters.BUILDING, READY = HomeFilters.READY, BUILD = HomeFilters.BUILD, '
                      'NO_PROFILE = HomeFilters.NO_PROFILE;', self.src, "one order of the filters, HomeFilters'")

    def test_render(self):
        r = self.render
        chips = r.index('boolean[] chipsOn = HomeFilters.chips(building, ready, toBuild, noProfile, left.size());')
        self.assertGreater(chips, r.index('default: noProfile++;'), 'after the counts')
        shown = r.index('filter = HomeFilters.shown(filter, chipsOn);')
        self.assertLess(shown, r.index('switch (filter) {'), 'the grid shows the filter that is left')
        for line in ('if (chipsOn[ALL]) chip(chipRow, "All " + all, ALL);',
                     'if (chipsOn[READY]) chip(chipRow, "Ready " + ready, READY);',
                     'if (chipsOn[BUILD]) chip(chipRow, "Build needed " + toBuild, BUILD);',
                     'if (chipsOn[NO_PROFILE]) chip(chipRow, a.getString(R.string.not_supported_yet) + " " + noProfile, NO_PROFILE);'):
            self.assertIn(line, r)
        self.assertIn('if (building > 0) {', r, 'the Building chip as before')
        self.assertIn('if (hidden > 0) {', r, 'the hidden games toggle as before')
        tools = method(self.src, 'Tools(Activity a, boolean dock) {')
        for kept in ('"Build all"', 'R.drawable.ic_sort', '"Find"', '"View"'):
            self.assertIn(kept, tools, 'the buttons stay without a tab row (in the header, or the dock on a phone upright)')
        self.assertIn('tools(rows, any);', r, 'render says what they show')

    def test_shoulders(self):
        step = method(self.src, 'private void stepFilter(View v, int d) {')
        self.assertIn('HomeFilters.step(filter, HomeFilters.chips(hasBuilding ? 1 : 0, stateCounts[0], stateCounts[1], stateCounts[2], stateCounts[3]), d)', step)
        self.assertLess(step.index('if (next == filter) return;'), step.index('Haptics.play(v, Haptics.Word.CLICK);'), 'no click when nothing changes')
        self.assertIn('stateCounts = new int[] {ready, toBuild, noProfile, left.size()};', self.render)

    def test_focus_of_a_chip_that_went(self):
        after = method(self.src, 'private void afterRender(')
        self.assertIn('keep.startsWith("chip:")) v = keyed.containsKey("chip:" + filter) ? keyed.get("chip:" + filter) : firstCover;', after)


PACKS = r'''package dev.peanuts.ui;
import java.io.File;
public final class WorkPackTest {
    public static void main(String[] a) {
        for (int i = 0; i < a.length; i += 2) { File p = LibraryWalk.workPack(a[i].isEmpty() ? null : new File(a[i]), a[i + 1]); System.out.println(p == null ? "-" : p.getName()); }
    }
}
'''


class HideUnsupported(unittest.TestCase):
    """Settings › Library › Hide unsupported games: what All leaves out, and what it never does (HomeFilters.leftOut has the rule, checked above)"""
    def setUp(self):
        self.src = (UI / 'Library.java').read_text(encoding='utf-8')
        self.render = method(self.src, 'private void render() {')

    def test_off_by_default(self):
        prefs = (UI.parent / 'PeanutsPrefs.java').read_text(encoding='utf-8')
        self.assertIn('hideUnsupported(Context c) { return of(c).getBoolean("library_hide_unsupported", false); }', prefs)
        self.assertEqual(self.src.count('PeanutsPrefs.hideUnsupported('), 1, 'one place asks it: the rule, which leaves nothing out while it is off')
        self.assertIn('HomeFilters.leftOut(PeanutsPrefs.hideUnsupported(a), r.game != null, r.title != null && r.title.mine, pnkUpdates.containsKey(',
                      method(self.src, 'private boolean leftOut(Row r) {'))

    def test_all_only(self):
        r = self.render
        self.assertEqual(r.count('left.add('), 1)
        self.assertIn('default: noProfile++; if (leftOut(r)) left.add(r); if (shown) np.add(r);', r, 'an unsupported game that is not building; its own tab keeps it')
        self.assertLess(r.index('if (isBuilding(r)) {'), r.index('left.add('), 'a game that builds is not asked')
        self.assertIn('if (find.isEmpty()) allRows.removeAll(left);', r, 'Find finds it')
        self.assertLess(r.index('allRows.removeAll(left)'), r.index('default: show.addAll(allRows);'))
        self.assertLess(r.index('all -= left.size();'), r.index('"All " + all'), 'the tab counts what it shows')

    def test_an_empty_home_says_why(self):
        r = self.render
        self.assertIn('else if (show.isEmpty() && !left.isEmpty()) onlyLeftOut(left.size());', r)
        note = method(self.src, 'private void onlyLeftOut(int n) {')
        self.assertIn('HomeFilters.leftOutLine(n)', note)
        self.assertIn('Hide unsupported games is on in Settings › Library.', note, 'where it is set')
        self.assertIn('filter = NO_PROFILE;', note, 'and the games on a tap')

    def test_what_the_player_has_stays(self):
        scan = method(self.src, 'private void scan() {')
        self.assertIn('if (x.status == LibraryScanner.Status.NO_PROFILE) x.mine = mine(a, x, played);', scan)
        self.assertLess(scan.index('x.mine = mine('), scan.index('UI.post('), 'on the scan\'s thread, before Home has the games')
        mine = method(self.src, 'private static boolean mine(Context c, ')
        for has in ('t.base.isNup() || t.base.isDirect()', 'LibraryWalk.workPack(t.home, t.titleId) != null', 'AppStorage.pack(c, t.titleId), "pack.tsv")',
                    'PeanutsPrefs.buildGameDirs(c, t.titleId)', 'played.containsKey(', 'GamePagePort.hasSave(c, t.titleId, '):
            self.assertIn(has, mine)
        self.assertIn('LibraryWalk.workPack(t.home, t.titleId)', method((UI / 'LibraryScanner.java').read_text(encoding='utf-8'), 'private File packOf('), 'the same work folders as a supported game\'s')
        save = method((UI.parent / 'app/GamePagePort.java').read_text(encoding='utf-8'), 'public static boolean hasSave(')
        self.assertIn('AppStorage.saveFolderProblem(c, titleId) != null', save, 'a saves folder that is out of reach may have one')
        self.assertIn('SavesFolder.holds(Folders.save(c, titleId, gameDir))', save)

    @unittest.skipUnless(shutil.which('javac') and shutil.which('java'), 'no JDK')
    def test_work_pack(self):
        """A pack counts in the game's own work folder, or in the one beside its home folder; not a build that did not finish, nor another game's"""
        ids = ['01000000000%02d000' % i for i in range(1, 6)]
        with tempfile.TemporaryDirectory(prefix='workpack_') as t:
            games = Path(t) / 'games'
            for d in (f'One/{ids[0]}-work/android-pack', f'{ids[1]}-work/xlate2-pack', f'Three/{ids[2]}-work/peanuts', 'Four'):
                (games / d).mkdir(parents=True)
            for d in (f'One/{ids[0]}-work/android-pack', f'{ids[1]}-work/xlate2-pack'):
                (games / d / 'pack.tsv').write_text('')
            (Path(t) / 'WorkPackTest.java').write_text(PACKS, encoding='utf-8')
            subprocess.run(['javac', '-encoding', 'UTF-8', '-Xlint:all', '-Werror', '-d', t, str(UI / 'LibraryWalk.java'), str(Path(t) / 'WorkPackTest.java')], check=True)
            homes = [str(games / n) for n in ('One', 'Two', 'Three', 'Four')] + ['']
            args = [x for pair in zip(homes, ids) for x in pair]
            r = subprocess.run(['java', '-cp', t, 'dev.peanuts.ui.WorkPackTest', *args], capture_output=True, text=True)
            self.assertEqual(r.stdout.split(), ['android-pack', 'xlate2-pack', '-', '-', '-'], r.stderr)


if __name__ == '__main__':
    unittest.main()
