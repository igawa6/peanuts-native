"""A game file the library's scan cannot give a game (GitHub issue #3922): a game folder with a game card's dump, its update and two DLC files showed "No games
found" on one device and the game on another. Without the importer's answer (no keys, a file it refuses) the scan goes by the title ID in the file's name; the
card's dump had its update's, so it counted as an update, and an update or DLC without a base was left out without a word. The names' rule (LibraryWalk.titleIdIn)
and the files left without a game with their reason (LibraryWalk.Unplaced) run here on the JVM, the pattern of test_library_walk.py; file names only, no game data."""
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
UI = REPO / 'app/src/main/java/dev/peanuts/ui'
SRC = [UI / 'LibraryWalk.java']

# name <file name>…: the title ID each name gives. scan <title IDs listed> <file>|<state>|<its titles' games>…: what the scan says of the files; a state is read,
# keys (not read: no keys) or the importer's message
RUNNER = r'''package dev.peanuts.ui;
import java.io.File;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.HashMap;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import dev.peanuts.ui.LibraryWalk.Unplaced;
public final class UnplacedTest {
    private static List<String> list(String s) { return s.isEmpty() ? new ArrayList<>() : Arrays.asList(s.split(",")); }
    public static void main(String[] a) {
        if (a[0].equals("name")) { for (int i = 1; i < a.length; i++) System.out.println(LibraryWalk.titleIdIn(a[i])); return; }
        Map<File, List<String>> found = new LinkedHashMap<>();
        Map<File, Unplaced> unread = new HashMap<>();
        for (int i = 2; i < a.length; i++) {
            String[] f = a[i].split("\\|", -1);
            File file = new File("/games", f[0]);
            found.put(file, list(f[2]));
            if (f[1].equals("keys")) unread.put(file, new Unplaced(file, Unplaced.Why.NO_KEYS, ""));
            else if (!f[1].equals("read")) unread.put(file, new Unplaced(file, Unplaced.Why.NOT_READ, f[1]));
        }
        System.out.println(Unplaced.text(Unplaced.of(found, list(a[1]), unread)));
    }
}
'''

BOTW = '01007EF00011E000'
CARD = 'The Legend of Zelda Breath of the Wild [01007EF00011E800][v0].xci'   # the issue's: the card's dump, named with the update's ID
UPDATE = 'The Legend of Zelda Breath of the Wild [01007EF00011E800][v786432].nsp'
DLC1 = 'The Legend of Zelda Breath of the Wild [DLC Pack 1 The Master Trials] [01007EF00011F001][v196608].nsp'
DLC2 = 'The Legend of Zelda Breath of the Wild [DLC Pack 2 The Champions Ballad] [01007EF00011F002][v196608].nsp'


@unittest.skipUnless(shutil.which('javac') and shutil.which('java'), 'no JDK')
class Jvm(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory(prefix='library_unplaced_')
        cls.classes = Path(cls.tmp.name) / 'classes'
        cls.classes.mkdir()
        runner = Path(cls.tmp.name) / 'UnplacedTest.java'
        runner.write_text(RUNNER, encoding='utf-8')
        subprocess.run(['javac', '-Xlint:all', '-Werror', '-encoding', 'UTF-8', '-d', str(cls.classes), *map(str, SRC), str(runner)], check=True)

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def java(self, *args):
        return subprocess.run(['java', '-Dfile.encoding=UTF-8', '-Dstdout.encoding=UTF-8', '-cp', str(self.classes), 'dev.peanuts.ui.UnplacedTest', *args],
                              capture_output=True, text=True, encoding='utf-8', check=True).stdout.splitlines()

    def says(self, games, *files):
        return self.java('scan', games, *('|'.join(f) for f in files))[0]

    def test_a_card_is_its_game_whatever_id_its_name_has(self):
        names = {CARD: BOTW, 'card [01007EF00011E000][v0].xci': BOTW, 'card [01007ef00011e800].XCZ': BOTW, 'card [01007EF00011F001].xci': BOTW,
                 # an NSP or NSZ holds an update or a DLC of its own: its name's ID stays
                 UPDATE: '01007EF00011E800', DLC1: '01007EF00011F001', DLC2: '01007EF00011F002', 'base [01007EF00011E000][v0].nsz': BOTW,
                 'zelda.xci': 'null', 'zelda 01007EF00011E0001.nsp': 'null'}
        self.assertEqual(dict(zip(names, self.java('name', *names))), names)

    def test_every_profile_is_an_application_by_that_rule(self):
        """The rule clears an ID's low 13 bits: a game whose ID had bit 12 set would be taken for the one below it"""
        ids = [p.parent.name for p in (REPO / 'games').glob('*/game.tsv')]
        self.assertTrue(ids)
        self.assertEqual([i for i in ids if int(i, 16) & 0x1FF0], [], 'the low digit is a collection\'s program')

    def test_files_with_their_game_say_nothing(self):
        self.assertEqual(self.says(BOTW, (CARD, 'keys', BOTW), (UPDATE, 'keys', BOTW), (DLC1, 'read', BOTW)), '')
        self.assertEqual(self.says(BOTW), '')

    def test_no_keys(self):
        self.assertEqual(self.says('', ('zelda.nsp', 'keys', ''), ('mario.xci', 'keys', ''), (UPDATE, 'keys', BOTW)),
                         'Your keys are not loaded, so the app cannot read zelda.nsp and 2 more files. Pick your keys in Settings › Console › Keys.')

    def test_the_importers_reason(self):
        self.assertEqual(self.says('', ('zelda.nsp', '/games/zelda.nsp: not an NSP, XCI or NCA', '')), 'The app cannot read zelda.nsp (not an NSP, XCI or NCA).')
        self.assertEqual(self.says('', ('a.nsp', 'cannot open /games/a.nsp: Permission denied', ''), ('b.nup', 'read', '')),
                         'The app cannot read a.nsp (cannot open a.nsp: Permission denied) and 1 more file.')

    def test_an_update_or_dlc_alone(self):
        self.assertEqual(self.says('0100000000010000', (UPDATE, 'read', BOTW)), f'No base game in your folders for {UPDATE}.')
        # each reason a sentence; a file that holds another game's DLC too has a game
        self.assertEqual(self.says('0100000000010000', (DLC1, 'read', BOTW), ('both.nsp', 'read', BOTW + ',0100000000010000'), ('x.nsz', 'x.nsz: too small', '')),
                         f'The app cannot read x.nsz (too small). No base game in your folders for {DLC1}.')


class Source(unittest.TestCase):
    def test_the_scan_keeps_them(self):
        s = (UI / 'LibraryScanner.java').read_text(encoding='utf-8')
        self.assertIn('String id = LibraryWalk.titleIdIn(f.getName());', s)
        self.assertIn('unplaced = Unplaced.of(found, titles.keySet(), unread);', s)
        probe = s[s.index('List<Source> probe(File f) {'):s.index('private static void collection(')]
        self.assertIn('unread.put(f, new Unplaced(f, Unplaced.Why.NOT_READ, why));', probe, "the importer's own message")
        self.assertIn('new Unplaced(f, Unplaced.Why.NO_KEYS, "")', probe)

    def test_home_and_rescan_say_them(self):
        lib = (UI / 'Library.java').read_text(encoding='utf-8')
        self.assertIn('lastUnplaced = scanner.unplaced;', lib)
        self.assertIn('there = unplacedNow();', lib[lib.index('"No games found in "'):][:200], "the empty library's line")
        settings = (UI / 'LibrarySettings.java').read_text(encoding='utf-8')
        row = settings[settings.index('private static String rescanValue('):settings.index('static CharSequence keysValue(')]
        self.assertIn('Library.unplacedNow()', row)
        self.assertIn('rescanRow.value.setMaxLines(', settings, 'a row is two lines: the reasons would be cut off')


if __name__ == '__main__':
    unittest.main()
