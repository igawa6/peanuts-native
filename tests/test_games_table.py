"""scripts/games_table.py: the games table of games/README.md is written from each game's own files (its game.tsv and the games table row line of
its note), so a new game's row appears without an edit of the shared README, and --check / --check-pr catch a hand edit."""
import io
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / 'scripts'))
import games_table as gt  # noqa: E402

A, B = '0100ACD0163D0000', '0100000000001000'


class GamesTable(unittest.TestCase):
    def setUp(self):
        self.root = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.root, ignore_errors=True)
        self.write('games/README.md', f'# Game profiles\n\n## Games\n\nOne row per profile.\n\n{gt.BEGIN}\n{gt.END}\n\n## Keys\n\nThe keys.\n')
        self.game(A, 'Zeta Quest', 'build\tv0\t1.0.0\tmain=aa\nbuild\tv65536\t1.0.1\tmain=bb\n', 'sdk=12.3.0 | engine=Unity 2020.3 IL2CPP')

    def write(self, rel, text):
        p = self.root / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text, encoding='utf-8', newline='\n')

    def game(self, gid, name, builds, row):
        self.write(f'games/{gid}/game.tsv', f'# profile\ntitle_id\t{gid}\nname\t{name}\n{builds}package\tv0\n')
        self.write(f'games/{gid}/README.md', f'# {name} (`{gid}`)\n' + (f'<!-- games table row: {row} -->\n' if row is not None else '') + '\n## Status\n\nBoots.\n')

    def run_main(self, *args):
        out = io.StringIO()
        with redirect_stdout(out):
            code = gt.main(list(args), root=self.root)
        return code, out.getvalue()

    def table(self):
        return gt.region((self.root / 'games/README.md').read_text(encoding='utf-8'))

    def test_a_new_games_row_comes_from_its_profile(self):
        self.assertEqual(self.run_main()[0], 0)
        self.assertEqual(self.table()[2:], [f'| [Zeta Quest]({A}/README.md) | `{A}` | 1.0.0 (base), 1.0.1 | 12.3.0 | Unity 2020.3 IL2CPP | NVN |', ''])
        self.game(B, 'Älpha Run', 'build\tv196608\t?\tmain=cc\n', 'sdk=9.3.0 | engine=Its own engine | graphics=Vulkan | comment=provisional')
        self.assertEqual(self.run_main('--check')[0], 1)   # the new profile's row is missing
        self.run_main()
        self.assertEqual(self.table()[2:], [f'| [Älpha Run]({B}/README.md) | `{B}` | v196608 | 9.3.0 | Its own engine | Vulkan <!-- provisional --> |',
                                            f'| [Zeta Quest]({A}/README.md) | `{A}` | 1.0.0 (base), 1.0.1 | 12.3.0 | Unity 2020.3 IL2CPP | NVN |', ''])
        text = (self.root / 'games/README.md').read_text(encoding='utf-8')
        self.assertTrue(text.startswith('# Game profiles\n\n## Games\n\nOne row per profile.\n\n') and text.endswith(f'{gt.END}\n\n## Keys\n\nThe keys.\n'))
        code, out = self.run_main()
        self.assertEqual((code, 'nothing written' in out), (0, True))   # a second run writes nothing
        self.assertEqual(self.run_main('--check')[0], 0)

    def test_the_note_names_what_the_profile_cannot(self):
        self.game(B, 'Profile Name', 'build\tv0\t1.0.0\tmain=cc\n', 'name=The Name Players Know | build=1.0.0 (cartridge) | sdk=5.0.0 | engine=Its own engine')
        self.run_main()
        self.assertIn(f'| [The Name Players Know]({B}/README.md) | `{B}` | 1.0.0 (cartridge) | 5.0.0 | Its own engine | NVN |', self.table())

    def test_check_fails_on_a_hand_edit(self):
        self.run_main()
        p = self.root / 'games/README.md'
        p.write_text(p.read_text(encoding='utf-8').replace('| 12.3.0 |', '| 12.3.1 |'), encoding='utf-8')
        code, out = self.run_main('--check')
        self.assertEqual(code, 1)
        self.assertIn('out of date', out)

    def test_a_note_without_its_line_is_named(self):
        self.game(B, 'Beta', 'build\tv0\t1.0.0\tmain=cc\n', None)
        code, out = self.run_main('--check')
        self.assertEqual(code, 1)
        self.assertIn(f'games/{B}/README.md: no "<!-- games table row:', out)
        for row, why in (('sdk=1.0.0', 'no engine'), ('sdk=1 | engine=x | sdk=2', 'sdk twice'), ('sdk=1 | engine=x | colour=red', 'each field is'),
                         ('sdk=1 | engine=', 'a value is not empty')):
            self.assertIn(why, gt.note_fields(f'# x\n<!-- games table row: {row} -->\n')[1])

    def test_adopt_moves_a_hand_written_row_into_the_note(self):
        self.run_main()
        self.game(B, 'Beta', 'build\tv0\t1.0.0\tmain=cc\n', None)   # a pull request from before the script: its row by hand, its note without the line
        row = f'| [Beta, the cartridge]({B}/README.md) | `{B}` | 1.0.0 (base) | 9.3.0 | Its own engine | NVN, [Thor]({B}/README.md#status) <!-- provisional --> |'
        p = self.root / 'games/README.md'
        table = self.table()
        p.write_text(gt.written(p.read_text(encoding='utf-8'), table[:2] + [row] + table[2:]), encoding='utf-8')
        self.assertEqual(self.run_main('--adopt')[0], 0)
        self.assertEqual(gt.note_fields((self.root / f'games/{B}/README.md').read_text(encoding='utf-8'))[0],
                         {'name': 'Beta, the cartridge', 'sdk': '9.3.0', 'engine': 'Its own engine', 'graphics': 'NVN, [Thor](#status)', 'comment': 'provisional'})
        self.assertIn(row, self.table())   # the same row, now written from the note
        self.assertEqual(self.run_main('--check')[0], 0)

    def test_no_markers_is_an_error(self):
        self.write('games/README.md', '# Game profiles\n')
        self.assertEqual(self.run_main()[0], 1)

    @unittest.skipUnless(shutil.which('git'), 'needs git')
    def test_check_pr_allows_a_missing_row_and_refuses_a_hand_edit(self):
        git = lambda *a: subprocess.run(['git', *a], cwd=self.root, check=True, capture_output=True, text=True,
                                        env=dict(os.environ, GIT_AUTHOR_NAME='t', GIT_COMMITTER_NAME='t', GIT_AUTHOR_EMAIL='t@x', GIT_COMMITTER_EMAIL='t@x'))
        self.run_main()
        git('init', '-q', '-b', 'dev')
        git('add', '-A')
        git('commit', '-q', '-m', 'base')
        self.game(B, 'Beta', 'build\tv0\t1.0.0\tmain=cc\n', 'sdk=9.3.0 | engine=Its own engine')
        self.assertEqual(self.run_main('--check-pr', 'dev')[0], 0)   # a new game leaves the table alone
        p = self.root / 'games/README.md'
        p.write_text(p.read_text(encoding='utf-8').replace('| 12.3.0 |', '| 12.3.1 |'), encoding='utf-8')
        code, out = self.run_main('--check-pr', 'dev')
        self.assertEqual(code, 1)
        self.assertIn('edited by hand', out)
        self.run_main()
        self.assertEqual(self.run_main('--check-pr', 'dev')[0], 0)   # the table as the script writes it


class RepositoryNotes(unittest.TestCase):
    def test_every_profile_gives_its_row(self):
        table, problems = gt.rows(REPO)
        self.assertEqual(problems, [], 'every game note needs its games table row line (games/README.md, "Games")')
        self.assertEqual(len(table) - len(gt.HEAD) - 1, len(list((REPO / 'games').glob('*/game.tsv'))))
        self.assertIsNotNone(gt.region((REPO / gt.README).read_text(encoding='utf-8')), 'games/README.md: the games table markers')


if __name__ == '__main__':
    unittest.main()
