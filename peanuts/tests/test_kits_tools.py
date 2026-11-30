"""The developer side of build kits (peanuts/scripts/kits.py and release-kits.sh, peanuts/docs/BUILD-KITS.md "Making and checking kits").

Runs without Android, a JDK or a phone: kits.py verify on small kits made here the way nxKits makes them, a right one and each broken case; equivalence for
every profile in dm/games (a remote tools.zip with the kit placed holds what a bundled one does); diff's classes; the history's line rules and
peanuts/kits/history.tsv itself; that every release game's profile has the files the packer reads; install's adb steps; and release-kits.sh --dry-run in a
small repository with a stand-in gh (skipped without sh and git)."""
import hashlib
import io
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / 'peanuts/scripts'))
import kits  # noqa: E402

A, B, C = '0100000000000A00', '0100000000000B00', '0100000000000C00'
V = '0.1.10'


def sha(b):
    return hashlib.sha256(b).hexdigest()


def kit_zip(g, files, tsv_edit=None, time=kits.KIT_TIME, comment=b'Developed by @davdxpx'):
    """A kit as nxKits writes it (kit.tsv first, then the files by name, the fixed time, the developer's credit as the zip comment), written here without
    kits.py's code: the zip bytes, the build digest and the play digest"""
    names = sorted(files)
    dig = lambda part: sha(''.join(f'{n}\t{sha(files[n])}\n' for n in names if n.startswith(part)).encode())
    profile = files.get(f'profiles/{g}.profile.bin', b'')
    tsv = '\n'.join(['format\t1', f'title_id\t{g}', f'profile_schema\t{profile[:8].hex()}', f'build\t{dig("dm/games/")}', f'play\t{dig("profiles/")}']
                    + [f'file\t{n}\t{sha(files[n])}' for n in names]) + '\n'
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, 'w', zipfile.ZIP_DEFLATED) as z:
        z.comment = comment
        for n, b in [('kit.tsv', (tsv_edit(tsv) if tsv_edit else tsv).encode())] + [(n, files[n]) for n in names]:
            z.writestr(zipfile.ZipInfo(n, time), b, zipfile.ZIP_DEFLATED)
    return buf.getvalue(), dig('dm/games/'), dig('profiles/')


def game_files(g, shaders=b'k1\nk2\n', builds=('1.0.0',)):
    """A small profile's folder (with a README.md and a vk_prewarm.bin that neither tools.zip nor the kit takes) and its play files"""
    game = ''.join(f'build\tv{i}\t{v}\tmain={i:032x}\n' for i, v in enumerate(builds)).encode()
    return {f'dm/games/{g}/game.tsv': b'name\tGame ' + g[-3:].encode() + b'\n' + game, f'dm/games/{g}/shader_map.tsv': shaders,
            f'dm/games/{g}/README.md': b'notes\n', f'dm/games/{g}/vk_prewarm.bin': b'seed', f'profiles/{g}.profile.bin': b'RPNP\x01\x02\x03\x04rest',
            f'profiles/{g}.seed': b'S' * 16}


def in_kit(g, files):
    return {n: b for n, b in files.items() if not n.endswith(('README.md', 'vk_prewarm.bin'))}


class Tree:
    """A small tree: android/app/build.gradle (this repository's: its real rules), gradle.properties' nxGames, the profiles, and build/nxkits"""

    def __init__(self, root, games=(A, B), version=V):
        self.root, self.version, self.rows, self.files = Path(root), version, {}, {}
        app = self.root / 'android/app'
        app.mkdir(parents=True)
        shutil.copy(REPO / 'android/app/build.gradle', app / 'build.gradle')
        (app / 'gradle.properties').write_text('nxGames=' + ','.join(games) + '\n')
        (self.root / 'peanuts').mkdir()
        (self.root / 'peanuts/VERSION').write_text(version + '\n')
        self.d = self.root / kits.DIR
        self.d.mkdir(parents=True)
        for g in games:
            self.profile(g, game_files(g))

    def profile(self, g, files):
        self.files[g] = files
        shutil.rmtree(self.root / 'dm/games' / g, ignore_errors=True)
        for n, b in files.items():
            if n.startswith('dm/'):
                (self.root / n).parent.mkdir(parents=True, exist_ok=True)
                (self.root / n).write_bytes(b)

    def kit(self, g, rev=1, files=None, **kw):
        data, build, play = kit_zip(g, files if files is not None else in_kit(g, self.files[g]), **kw)
        h = sha(data)
        (self.d / f'kit-{g}-{h[:12]}.zip').write_bytes(data)
        self.rows[g] = dict(id=g, rev=rev, file=f'kit-{g}-{h[:12]}.zip', size=len(data), sha256=h, build=build, play=play)
        return self.rows[g]

    def manifest(self, rows=None, name=None):
        rows = self.rows if rows is None else rows
        text = '\n'.join([f'# build kits\tformat 1\tapp {self.version}\tcommit 0123456789ab', '# title ID\trev\tfile\tsize\tsha256\tbuild\tplay']
                         + ['\t'.join(str(r[k]) for k in ('id', 'rev', 'file', 'size', 'sha256', 'build', 'play')) for r in rows.values()]) + '\n'
        p = self.d / (name or f'kits-{self.version}.tsv')
        p.write_bytes(text.encode())
        return p

    def index(self, rows=None, head=None):
        """The game index: each game's NX_PROFILES row (title ID, name, shader count, inputs digest, builds, ...)"""
        rows = [f'{g}\tGame {g[-3:]}\t2\tunknown\t1 @1.0.0 main={0:032x}\t\tplayable' for g in self.files] if rows is None else rows
        p = self.d / f'kits-index-{self.version}.tsv'
        p.write_bytes(('\n'.join([head or f'# build kit index\tformat 1\tapp {self.version}'] + rows) + '\n').encode())
        return p

    def build(self):
        for g in self.files:
            self.kit(g)
        self.index()
        return self.manifest()


class Verify(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.t = Tree(self.tmp.name)
        self.t.build()

    def tearDown(self):
        self.tmp.cleanup()

    def problems(self, **kw):
        return kits.verify(self.t.root, self.t.d, **kw)

    def assertProblem(self, part, **kw):
        p = self.problems(**kw)
        self.assertTrue(any(part in x for x in p), f'no problem with {part!r} in {p}')

    def test_right(self):
        self.assertEqual(self.problems(complete=True), [])

    def test_manifest_row(self):
        r = self.t.rows[A]
        for change, part in ((dict(size=r['size'] + 1), 'bytes, the manifest says'), (dict(sha256='0' * 64), 'the manifest says 0000'),
                             (dict(build='1' * 64), "build or play digest"), (dict(play='2' * 64), "build or play digest")):
            with self.subTest(change=change):
                self.t.manifest({**self.t.rows, A: {**r, **change}})
                self.assertProblem(part)

    def test_name_is_its_hash(self):
        r = self.t.rows[A]
        wrong = f'kit-{A}-{"f" * 12}.zip'
        (self.t.d / r['file']).rename(self.t.d / wrong)
        self.t.manifest({**self.t.rows, A: {**r, 'file': wrong}})
        self.assertProblem('is not named')

    def test_larger_than_the_app_takes(self):
        old, kits.MAX_KIT = kits.MAX_KIT, 16
        try:
            self.assertProblem('more than the app takes')
        finally:
            kits.MAX_KIT = old

    def test_code_in_a_kit(self):
        self.t.profile(A, {**self.t.files[A], f'dm/games/{A}/patches.py': b'# cuts\n'})
        self.assertEqual(self.problems(), [], 'the profile\'s patches.py is not in its kit, and need not be')
        self.t.kit(A, files={**in_kit(A, self.t.files[A])})
        self.t.manifest()
        self.assertProblem(f'dm/games/{A}/patches.py is code, which only the APK brings')

    def test_kit_without_row_and_row_without_kit(self):
        self.t.manifest({B: self.t.rows[B]})
        self.assertProblem('a kit no manifest row names')
        self.t.manifest()
        (self.t.d / self.t.rows[A]['file']).unlink()
        self.assertProblem('which is not there')

    def test_not_a_zip(self):
        data = b'not a zip at all'
        h = sha(data)
        (self.t.d / self.t.rows[A]['file']).unlink()
        (self.t.d / f'kit-{A}-{h[:12]}.zip').write_bytes(data)
        self.t.manifest({**self.t.rows, A: {**self.t.rows[A], 'file': f'kit-{A}-{h[:12]}.zip', 'size': len(data), 'sha256': h}})
        self.assertProblem('not a zip')

    def rekit(self, **kw):
        (self.t.d / self.t.rows[A]['file']).unlink()
        self.t.kit(A, **kw)
        self.t.manifest()

    def test_kit_tsv(self):
        for edit, part in ((lambda s: s.replace('format\t1', 'format\t2'), 'not format 1'), (lambda s: s.replace(f'title_id\t{A}', f'title_id\t{B}'), 'kit.tsv is of'),
                           (lambda s: s.replace(sha(self.t.files[A][f'dm/games/{A}/shader_map.tsv']), '3' * 64), 'does not have the SHA-256'),
                           (lambda s: s.replace(f'file\tprofiles/{A}.seed', f'file\tprofiles/{A}.other'), 'in the zip, not in kit.tsv')):
            with self.subTest(part=part):
                self.rekit(tsv_edit=edit)
                self.assertProblem(part)

    def test_fixed_time(self):
        self.rekit(time=(2026, 11, 29, 12, 0, 0))
        self.assertProblem('fixed time')

    def test_developer_credit(self):
        for comment in (b'', b'Developed by someone else'):
            with self.subTest(comment=comment):
                self.rekit(comment=comment)
                self.assertProblem("nxKits writes b'Developed by @davdxpx'")

    def test_folder_is_what_tools_zip_takes(self):
        files = in_kit(A, self.t.files[A])
        for change, part in (({f'dm/games/{A}/shader_map.tsv': None}, 'only in the tree'), ({f'dm/games/{A}/README.md': b'notes\n'}, 'only in the kit'),
                             ({f'dm/games/{A}/shader_map.tsv': b'other\n'}, 'not the same bytes'), ({f'dm/games/{B}/game.tsv': b'x'}, "neither in the game's folder"),
                             ({f'profiles/{A}.profile.bin': None}, f'no profiles/{A}.profile.bin')):
            with self.subTest(change=change):
                f = {**files, **change}
                self.rekit(files={n: b for n, b in f.items() if b is not None})
                self.assertProblem(part)

    def test_release_seed(self):
        (self.t.root / 'peanuts/prewarm-sha256.tsv').write_text(f'{A}\t{"4" * 64}\n')
        self.assertProblem("its seed is not the release's")
        self.assertEqual(self.problems(allow_dev_seeds=True), [])
        (self.t.root / 'peanuts/prewarm-sha256.tsv').write_text(f'{A}\t{sha(self.t.files[A][f"profiles/{A}.seed"])}\n')
        self.assertEqual(self.problems(), [])

    def test_programs(self):
        (self.t.root / f'dm/games/{A}/vk_programs.bin').write_bytes(b'\0' * 64)
        self.assertProblem(f'profiles/{A}.programs is not')
        self.rekit(files={**in_kit(A, self.t.files[A]), f'profiles/{A}.programs': b'\0' * 64})
        self.assertEqual(self.problems(), [])

    def test_complete_and_only(self):
        (self.t.root / 'android/app/gradle.properties').write_text(f'nxGames={A},{B},{C}\n')
        self.assertProblem(f'{C}: a release game without a kit', complete=True)
        self.assertProblem(f'{C}: no kit', only=[C])
        self.assertEqual(self.problems(only=[A]), [])

    def test_index(self):
        row = lambda g: f'{g}\tGame\t2\tunknown\t1 @1.0.0 main=00'
        for kw, part in ((dict(rows=[row(A)]), f'{B}: no row in kits-index-{V}.tsv'), (dict(rows=[row(A), row(B), row(C)]), f'{C}: a row in kits-index-{V}.tsv, no kit'),
                         (dict(rows=[row(A), f'{B}\tGame\t2']), 'at least 5 columns'), (dict(rows=[row(A), row(B), row(A)]), 'has a row already'),
                         (dict(head=f'# build kit index\tformat 1\tapp 0.1.9'), 'is of 0.1.9'), (dict(head='# build kit index\tformat 2\tapp x'), 'not a format 1 game index')):
            with self.subTest(part=part):
                self.t.index(**kw)
                self.assertProblem(part)
        (self.t.d / f'kits-index-{V}.tsv').unlink()
        self.assertProblem('the game index nxKits writes')

    def test_rev_follows_the_history(self):
        kits.seed(self.t.root, self.t.d, V, '2026-11-29')
        self.assertEqual(self.problems(), [])
        self.t.manifest({**self.t.rows, A: {**self.t.rows[A], 'rev': 2}})
        self.assertProblem('the history makes it rev 1')

    def test_one_manifest(self):
        self.t.manifest(name='kits-1.9.tsv')
        with self.assertRaises(kits.Problem):
            self.problems()


class Equivalence(unittest.TestCase):
    def test_every_profile(self):
        """Every profile in dm/games, not only the release's: a remote tools.zip with the game's kit placed holds what a bundled tools.zip holds"""
        games = sorted(p.name for p in (REPO / 'dm/games').iterdir() if (p / 'game.tsv').is_file())
        self.assertGreater(len(games), 100)
        self.assertEqual(kits.equivalence(REPO, games), [])

    def test_rules_come_from_build_gradle(self):
        r = kits.rules(REPO)
        self.assertEqual(r['skip_top'], {'README.md', 'vk_prewarm.bin', 'vk_programs.bin'})
        self.assertEqual(r['skip_part'], {'__pycache__', '.DS_Store', 'bin', 'obj'})
        x = lambda p: any(e.match(p) for e in r['exclude'])
        self.assertTrue(x(f'dm/games/{A}/README.md') and x(f'dm/games/{A}/vk_prewarm.bin') and x(f'dm/games/{A}/obj/a.tsv') and x(f'dm/games/{A}/a/.gitignore'))
        self.assertFalse(x(f'dm/games/{A}/docs/README.md') or x(f'dm/games/{A}/shader_map.tsv'))

    def test_a_difference_is_found(self):
        """nxKits walks the folder itself, so a file Gradle leaves out of tools.zip by default (.gitignore) would reach the kit only"""
        with tempfile.TemporaryDirectory() as d:
            t = Tree(d)
            self.assertEqual(kits.equivalence(t.root, [A, B]), [])
            (t.root / f'dm/games/{A}/.gitignore').write_text('*.tmp\n')
            self.assertEqual(kits.equivalence(t.root, [A, B]), [f'{A}: dm/games/{A}/.gitignore: only in a remote one with the kit placed'])

    def test_code_stays_with_the_apk(self):
        """A profile's patches.py is in no kit: the remote tools.zip carries it, and placing the kit keeps it"""
        with tempfile.TemporaryDirectory() as d:
            t = Tree(d)
            (t.root / f'dm/games/{A}/patches.py').write_text('# cuts\n')
            r = kits.rules(t.root)
            self.assertNotIn(f'dm/games/{A}/patches.py', kits.kit_files(t.root, A, r))
            self.assertIn(f'dm/games/{A}/patches.py', kits.tools_files(t.root, A, 'remote', r))
            self.assertEqual(kits.equivalence(t.root, [A, B]), [])


class Gradle(unittest.TestCase):
    def test_index_and_history_in_the_remote_apk(self):
        """The game index is NX_PROFILES' own rows (nxProfiles, the string BuildConfig.NX_PROFILES is made of) with real tabs and line ends, and a remote
        APK carries it, the manifest and the history in assets/kits/"""
        g = (REPO / 'android/app/build.gradle').read_text(encoding='utf-8')
        kits_part = kits.block(g, "tasks.register('nxKits')")
        self.assertIn(r'''def kitIndex = "# build kit index\tformat 1\tapp $nxVersion\n" + nxProfiles.replace('\\t', '\t').replace('\\n', '\n')''', g)
        self.assertIn(r"""buildConfigField 'String', 'NX_PROFILES', 'String.join("\\n", new String[] {' + nxProfiles.split(""", g)
        for line in ('new File(out, "kits-index-${nxVersion}.tsv").setText(kitIndex, \'UTF-8\')', "new File(baked, 'index.tsv').setText(kitIndex, 'UTF-8')",
                     "if (kitHistory.isFile()) new File(baked, 'history.tsv').bytes = kitHistory.bytes", "inputs.property('index', kitIndex)"):
            self.assertIn(line, kits_part)


class ReleaseProfiles(unittest.TestCase):
    def test_every_release_game_has_what_the_packer_reads(self):
        """game.tsv (a name and a build row) for every release game, and shader_map.tsv unless the profile says the game has no NVN shaders
        (pack_android.py no_nvn_shaders: a shader_note saying so, or a vk_capture.tsv or gl_capture.tsv)"""
        games = kits.release_games(REPO)
        self.assertEqual(sorted(games), sorted((REPO / 'peanuts/release-titles.txt').read_text(encoding='utf-8').split()))
        for g in games:
            d = REPO / 'dm/games' / g
            with self.subTest(game=g):
                self.assertTrue((d / 'game.tsv').is_file(), f'{g}: no game.tsv')
                rows = [line.split('\t') for line in (d / 'game.tsv').read_text(encoding='utf-8').splitlines()]
                self.assertTrue(any(c[0] == 'name' for c in rows), f'{g}: game.tsv has no name row')
                self.assertTrue(any(c[0] == 'build' for c in rows), f'{g}: game.tsv has no build row')
                note = ' '.join(c[1] for c in rows if c[0] == 'shader_note' and len(c) > 1).lower()
                if 'no nvn shaders' not in note and not any((d / f).is_file() for f in ('vk_capture.tsv', 'gl_capture.tsv')):
                    self.assertTrue((d / 'shader_map.tsv').is_file(), f'{g}: no shader_map.tsv')

    def test_history_in_the_tree(self):
        rows = kits.read_history(REPO)
        self.assertEqual(kits.check_history(rows), [])
        have = {c[0] for c in rows}
        self.assertEqual([g for g in kits.release_games(REPO) if g not in have], [], 'a release game without a history row (kits.py seed)')


class History(unittest.TestCase):
    def files(self, **extra):
        f = {f'dm/games/{A}/game.tsv': '1', f'dm/games/{A}/shader_map.tsv': '2', f'dm/games/{A}/patches.py': '3', f'dm/games/{A}/smoke.tsv': '4',
             f'profiles/{A}.profile.bin': '5', f'profiles/{A}.seed': '6'}
        f.update(extra)
        return f

    def test_lines(self):
        game = b'name\tX\nbuild\tv0\t1.0.0\tmain=00\n'
        more = game + b'build\tv65536\t1.1.0\tmain=11\n'
        old = self.files()
        cases = [(None, old, game, game, 'first', 'First build kit.'),
                 (old, self.files(**{f'dm/games/{A}/shader_map.tsv': 'x'}), game, game, 'build', 'New shader list.'),
                 (old, self.files(**{f'dm/games/{A}/shader_pairs.tsv': 'x'}), game, game, 'build', 'New shader list.'),
                 (old, self.files(**{f'dm/games/{A}/game.tsv': 'x', f'dm/games/{A}/shader_map.tsv': 'x'}), game, more, 'build', 'Builds version 1.1.0 now.'),
                 (old, self.files(**{f'dm/games/{A}/game.tsv': 'x'}), game, more + b'build\tv131072\t1.2.0\tmain=22\n', 'build', 'Builds versions 1.1.0 and 1.2.0 now.'),
                 (old, self.files(**{f'profiles/{A}.seed': 'x'}), game, game, 'play', 'Changes to how the game runs.'),
                 (old, self.files(**{f'dm/games/{A}/smoke.tsv': 'x'}), game, game, 'build', 'Updated build files.'),
                 (old, self.files(**{f'dm/games/{A}/game.tsv': 'x'}), game, game + b'option\tX\n', 'build', 'Updated build files.'),
                 (old, self.files(**{f'dm/games/{A}/sub/shader_map.tsv': 'x'}), game, game, 'build', 'Updated build files.')]
        for o, n, og, ng, kind, line in cases:
            with self.subTest(line=line):
                self.assertEqual(kits.change(o, n, og, ng), (kind, line))
                self.assertEqual(kits.player_line(line), '')

    def test_player_line(self):
        for bad in ('Faster shaders – and more.', 'One. Two.', 'Fixed!', 'No full stop', 'A · B.', 'A - B.', ''):
            self.assertNotEqual(kits.player_line(bad), '', bad)
        self.assertEqual(kits.player_line('The water draws right again.'), '')

    def test_rules(self):
        h = '0' * 64
        good = [[A, '1', '2026-11-29', V, h, 'first', 'First build kit.'], [A, '2', '2026-12-01', V, '1' * 64, 'build', 'New shader list.'],
                [A, '2', '2026-12-01', V, '1' * 64, 'build', 'The water draws right again.'], [B, '1', '2026-11-29', V, h, 'first', 'First build kit.']]
        self.assertEqual(kits.check_history(good), [])
        self.assertEqual(kits.newest(good), {A: (2, '1' * 64), B: (1, h)})
        for bad in ([[A, '2', '2026-11-29', V, h, 'build', 'New shader list.']], good[:1] + [[A, '3', '2026-12-01', V, h, 'build', 'New shader list.']],
                    good[:2] + [[A, '2', '2026-12-01', V, '2' * 64, 'build', 'Updated build files.']], good[:1] + [[A, '2', '2026-12-01', V, h, 'first', 'First build kit.']]):
            self.assertNotEqual(kits.check_history(bad), [], bad)


class HistoryCommand(unittest.TestCase):
    """kits.py history on a small tree: the rows of a changed kit, a game's own note used once, revs that must match nxKits'"""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.t = Tree(self.tmp.name)
        self.m = self.t.build()
        self.old = {g: dict(r) for g, r in self.t.rows.items()}
        kits.seed(self.t.root, self.t.d, V, '2026-11-29')

    def tearDown(self):
        self.tmp.cleanup()

    def change_a(self, rev=2):
        files = dict(self.t.files[A])
        files[f'dm/games/{A}/game.tsv'] += b'build\tv65536\t1.1.0\tmain=11\n'
        self.t.profile(A, files)
        (self.t.d / self.t.rows[A]['file']).unlink()   # nxKits empties its folder first
        self.t.kit(A, rev=rev)
        return self.t.manifest()

    def test_seed(self):
        rows = kits.read_history(self.t.root)
        self.assertEqual(rows, [[g, '1', '2026-11-29', V, self.old[g]['sha256'], 'first', 'First build kit.'] for g in (A, B)])
        self.assertEqual(kits.history(self.t.root, V, self.m, self.t.d, first_publish=True)[0], '(0 history rows added to peanuts/kits/history.tsv)')

    def test_a_change_and_its_note(self):
        m = self.change_a()
        prev = Path(self.tmp.name) / 'prev'
        self.assertEqual(kits.history(self.t.root, V, m, self.t.d, need=True), [self.old[A]['file']], 'the previous kit is not at hand')
        with self.assertRaises(kits.Problem):
            kits.history(self.t.root, V, m, self.t.d, first_publish=True)   # nothing published yet, and A differs from its seeded row
        prev.mkdir()
        (prev / self.old[A]['file']).write_bytes(kit_zip(A, in_kit(A, game_files(A)))[0])
        notes = self.t.root / kits.NOTES
        notes.mkdir(parents=True)
        (notes / f'{A}.txt').write_text('Version 1.1.0 plays\nfrom its first scene.\n')
        (notes / f'{B}.txt').write_text('Kept for the next change.\n')
        out = kits.history(self.t.root, V, m, self.t.d, previous=[prev], date='2026-12-01', dry=True)
        self.assertEqual(out[:2], [f'{A}\t2\t2026-12-01\t{V}\t{self.t.rows[A]["sha256"]}\tbuild\tBuilds version 1.1.0 now.',
                                   f'{A}\t2\t2026-12-01\t{V}\t{self.t.rows[A]["sha256"]}\tbuild\tVersion 1.1.0 plays from its first scene.'])
        self.assertEqual(len(kits.read_history(self.t.root)), 2, 'a dry run writes nothing')
        out = kits.history(self.t.root, V, m, self.t.d, previous=[prev], date='2026-12-01')
        self.assertIn(f'(note of {B} kept: its kit did not change)', out)
        rows = kits.read_history(self.t.root)
        self.assertEqual(len(rows), 4)
        self.assertEqual(kits.check_history(rows), [])
        self.assertEqual((notes / f'{A}.txt').read_text(), '', 'a note is used once')
        self.assertEqual(kits.history(self.t.root, V, m, self.t.d, previous=[prev])[0], '(0 history rows added to peanuts/kits/history.tsv)', 'once recorded, no row again')

    def test_revs_must_be_nxkits(self):
        for rev in (1, 3):
            m = self.change_a(rev=rev)
            with self.assertRaises(kits.Problem):
                kits.history(self.t.root, V, m, self.t.d, need=True)

    def test_bad_note(self):
        m = self.change_a()
        (self.t.root / kits.NOTES).mkdir(parents=True)
        (self.t.root / kits.NOTES / f'{A}.txt').write_text('Better – faster.\n', encoding='utf-8')
        prev = Path(self.tmp.name) / 'prev'
        prev.mkdir()
        (prev / self.old[A]['file']).write_bytes(kit_zip(A, in_kit(A, game_files(A)))[0])
        with self.assertRaises(kits.Problem):
            kits.history(self.t.root, V, m, self.t.d, previous=[prev])

    def test_merge(self):
        published = self.t.manifest(name='published.tsv')
        m = self.change_a()
        merged = kits.merge(published, m, [A])
        head, rows = kits.read_manifest(m)
        self.assertTrue(merged.startswith(head['line'] + '\n'))
        self.assertIn('\t'.join([A, '2', self.t.rows[A]['file']]), merged)
        self.assertIn('\t'.join([B, '1', self.old[B]['file']]), merged)

    def test_merge_index(self):
        published = self.t.index()
        (self.t.d / 'published-index.tsv').write_bytes(published.read_bytes())
        new = self.t.index(rows=[f'{A}\tGame A\t3\tunknown\t1 @1.0.0 main=00;2 @1.1.0 main=11', f'{B}\tGame B changed\t2\tunknown\t1 @1.0.0 main=00'])
        head = f'# build kit index\tformat 1\tapp {V}'
        self.assertEqual(kits.merge(self.t.d / 'published-index.tsv', new, [A]),
                         f'{head}\n{A}\tGame A\t3\tunknown\t1 @1.0.0 main=00;2 @1.1.0 main=11\n{B}\tGame {B[-3:]}\t2\tunknown\t1 @1.0.0 main={0:032x}\t\tplayable\n')
        self.assertEqual(kits.merge(None, new, [A]), f'{head}\n{A}\tGame A\t3\tunknown\t1 @1.0.0 main=00;2 @1.1.0 main=11\n', 'none published: only the fixed games\' rows')


@unittest.skipUnless(shutil.which('openssl'), 'no openssl')
class Signing(unittest.TestCase):
    def test_keygen_and_sign(self):
        with tempfile.TemporaryDirectory() as d:
            repo, key = Path(d) / 'repo', Path(d) / 'kits.pem'
            repo.mkdir()
            with self.assertRaises(kits.Problem):
                kits.keygen(repo, repo / 'inside.pem')
            self.assertTrue(kits.keygen(repo, key).is_file() and key.is_file())
            with self.assertRaises(kits.Problem):
                kits.keygen(repo, key)
            f = repo / 'kits-0.1.10.tsv'
            f.write_bytes(b'# build kits\tformat 1\tapp 0.1.10\n')
            self.assertEqual(kits.sign(repo, key, [f]), 1)
            self.assertTrue(Path(f'{f}.sig').is_file())
            other = Path(d) / 'other'
            kits.keygen(other, Path(d) / 'other.pem')
            with self.assertRaises(kits.Problem):
                kits.sign(other, key, [f])   # another repository's public key: not the pair
            self.assertFalse(Path(f'{f}.sig').exists(), 'a signature that does not check is not left')


class Diff(unittest.TestCase):
    def test_classes_and_files(self):
        with tempfile.TemporaryDirectory() as d:
            t = Tree(d, games=(A, B, C))
            t.build()
            old = t.manifest(name='old.tsv')
            files = in_kit(A, t.files[A])
            t.kit(A, rev=2, files={**files, f'dm/games/{A}/shader_map.tsv': b'k3\n', f'dm/games/{A}/extra.tsv': b'#\n'})
            t.kit(B, rev=2, files={**in_kit(B, t.files[B]), f'profiles/{B}.seed': b'T' * 16})
            del t.rows[C]
            t.kit('0100000000000D00', files=in_kit(A, t.files[A]))
            new = t.manifest(name='new.tsv')
            out = kits.diff(t.root, old, new)
            self.assertEqual([line.split()[:2] for line in out[:4]], [[A, 'build'], [B, 'play'], [C, 'gone'], ['0100000000000D00', 'new']])
            self.assertIn('rev 1 to 2', out[0])
            self.assertEqual(out[-1], '1 play only, 1 build, 1 new, 1 gone')
            out = kits.diff(t.root, old, new, [t.d])
            self.assertEqual(out[1:3], [f'    added    dm/games/{A}/extra.tsv', f'    changed  dm/games/{A}/shader_map.tsv'])
            self.assertEqual(out[4], f'    changed  profiles/{B}.seed')


class Install(unittest.TestCase):
    def test_test_app_only(self):
        with tempfile.TemporaryDirectory() as d:
            t = Tree(d)
            m = t.build()
            calls = []

            def adb(serial, *args):
                calls.append((serial,) + args)
                if args[:2] == ('shell', 'dumpsys'):
                    return f'  versionName={self.version}\n'
                if args[-2:-1] == ('sha256sum',):
                    name = args[-1].rsplit('/', 1)[1]
                    return (sha(m.read_bytes()) if name == 'manifest.tsv' else name[:-4]) + '  ' + args[-1] + '\n'
                return ''
            real = kits.adb
            kits.adb = adb
            try:
                self.version = V
                self.assertIn('1 kits', kits.install(t.root, t.d, 'SERIAL', [A]))
                self.version = '9.9'
                with self.assertRaises(kits.Problem):
                    kits.install(t.root, t.d, 'SERIAL')
            finally:
                kits.adb = real
            self.assertTrue(all(c[0] == 'SERIAL' for c in calls))
            self.assertFalse(any('dev.nxnative.android.peanuts' in c for c in calls), 'never the release app')
            runas = [c for c in calls if 'run-as' in c]
            self.assertTrue(runas and all(c[c.index('run-as') + 1] == kits.TEST_APP for c in runas))
            self.assertIn(('SERIAL', 'shell', 'run-as', kits.TEST_APP, 'cp', f'/data/local/tmp/pn-{t.rows[A]["sha256"]}.zip', f'files/peanuts/kits/{t.rows[A]["sha256"]}.zip'), calls)
            self.assertIn(('SERIAL', 'shell', 'run-as', kits.TEST_APP, 'cp', '/data/local/tmp/pn-manifest.tsv', 'files/peanuts/kits/manifest.tsv'), calls)
            self.assertFalse(any(t.rows[B]['sha256'] in ' '.join(c) for c in calls), '--only puts that game\'s kit only')


FAKE_GH = r'''#!/bin/sh
echo "gh $*" >> "$FAKE_GH/log"
case "$1 $2" in
"release view")
    [ -d "$FAKE_GH/assets" ] || exit 1
    case " $* " in *" --json "*) ls "$FAKE_GH/assets" ;; esac ;;
"release download")
    p='' d=''
    while [ $# -gt 0 ]; do case $1 in --pattern) p=$2; shift ;; --dir) d=$2; shift ;; esac; shift; done
    mkdir -p "$d" && cp "$FAKE_GH/assets/$p" "$d/" ;;
*) echo "fake gh: not in a dry run: $*" >&2; exit 3 ;;
esac
'''


@unittest.skipUnless(shutil.which('sh') and shutil.which('git'), 'no sh or git')
class ReleaseDryRun(unittest.TestCase):
    """release-kits.sh --dry-run in a small repository (its own git, a tag v<version>-1) with a stand-in gh that answers reads and fails on any write"""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        root = Path(self.tmp.name) / 'repo'
        self.t = Tree(root)
        for f in ('kits.py', 'release-kits.sh'):
            (root / 'peanuts/scripts').mkdir(parents=True, exist_ok=True)
            shutil.copy(REPO / 'peanuts/scripts' / f, root / 'peanuts/scripts' / f)
        (root / '.gitignore').write_text('android/app/build/\n')
        self.m = self.t.build()
        kits.seed(root, self.t.d, V, '2026-11-29')
        self.git('init', '-q')
        self.git('add', '-A')
        self.git('commit', '-qm', 'release')
        self.git('tag', f'v{V}-1')
        self.bin = Path(self.tmp.name) / 'bin'
        self.bin.mkdir()
        (self.bin / 'gh').write_text(FAKE_GH, newline='\n')
        (self.bin / 'python3').write_text(f'#!/bin/sh\nexec "{Path(sys.executable).as_posix()}" "$@"\n', newline='\n')
        for f in self.bin.iterdir():
            f.chmod(0o755)
        self.gh = Path(self.tmp.name) / 'gh'
        self.gh.mkdir()

    def tearDown(self):
        self.tmp.cleanup()

    def git(self, *a):
        subprocess.run(['git', '-c', 'user.name=t', '-c', 'user.email=t@example.invalid', '-c', 'core.autocrlf=false', *a], cwd=self.t.root, check=True, capture_output=True)

    def online(self, names):
        """The kits release with these assets, copied from the tree's kits folder or the given bytes"""
        (self.gh / 'assets').mkdir(exist_ok=True)
        for name, data in names.items():
            (self.gh / 'assets' / name).write_bytes(data if data is not None else (self.t.d / name).read_bytes())

    def run_script(self, *args, dry=True, key=None):
        env = dict(os.environ, PATH=str(self.bin) + os.pathsep + os.environ.get('PATH', ''), FAKE_GH=self.gh.as_posix(), PN_KITS_REPO='owner/kits')
        env.pop('PN_KITS_KEY', None)
        if key:
            env['PN_KITS_KEY'] = str(key)
        r = subprocess.run(['sh', 'peanuts/scripts/release-kits.sh', V, *(['--dry-run'] if dry else []), *args], cwd=self.t.root, env=env, capture_output=True, text=True)
        log = (self.gh / 'log').read_text() if (self.gh / 'log').is_file() else ''
        self.assertNotRegex(log, r'gh release (upload|create|delete-asset)', 'a dry run writes nothing to the release')
        return r

    def test_first_publish(self):
        r = self.run_script()
        self.assertEqual(r.returncode, 0, r.stderr)
        for g in (A, B):
            self.assertIn(f'would run: gh release upload kits android/app/build/nxkits/{self.t.rows[g]["file"]} --repo owner/kits', r.stdout)
        self.assertIn('would run: gh release create kits --repo owner/kits --prerelease', r.stdout)
        self.assertRegex(r.stdout, rf'would run: gh release upload kits \S+/kits-{V}\.tsv \S+/kits-{V}\.tsv\.sig --repo owner/kits --clobber')
        self.assertRegex(r.stdout, rf'would run: gh release upload kits \S+/kits-index-{V}\.tsv \S+/kits-index-{V}\.tsv\.sig --repo owner/kits --clobber')
        self.assertRegex(r.stdout, r'would run: gh release upload kits \S+/kits-history\.tsv \S+/kits-history\.tsv\.sig --repo owner/kits --clobber')
        self.assertIn('2 uploaded', r.stdout)

    def test_first_publish_of_a_kit_not_seeded(self):
        files = dict(self.t.files[A], **{f'dm/games/{A}/shader_map.tsv': b'k9\n'})
        self.t.profile(A, files)
        self.git('commit', '-qam', 'a new table')
        (self.t.d / self.t.rows[A]['file']).unlink()
        self.t.kit(A, rev=2)
        self.t.manifest()
        r = self.run_script()
        self.assertNotEqual(r.returncode, 0)
        self.assertIn('kits.py seed', r.stderr)

    def test_broken_kit_stops_before_anything(self):
        (self.t.d / self.t.rows[A]['file']).write_bytes(b'broken')
        r = self.run_script()
        self.assertNotEqual(r.returncode, 0)
        self.assertNotIn('would run', r.stdout)

    def test_profiles_must_be_committed(self):
        (self.t.root / f'dm/games/{A}/README.md').write_text('notes changed\n')   # in neither tools.zip nor the kit, so verify passes
        r = self.run_script()
        self.assertNotEqual(r.returncode, 0)
        self.assertIn('is not as committed', r.stderr)
        self.assertIn(f'dm/games/{A}/README.md', r.stderr)

    def published(self):
        old = {g: dict(r) for g, r in self.t.rows.items()}
        self.online({r['file']: None for r in old.values()} | {f'kits-{V}.tsv': None, 'kits-history.tsv': (self.t.root / kits.HISTORY).read_bytes()})
        files = dict(self.t.files[A], **{f'dm/games/{A}/shader_map.tsv': b'k1\nk2\nk3\n'})
        self.t.profile(A, files)
        self.git('commit', '-qam', 'a fix of the table')
        (self.t.d / old[A]['file']).unlink()
        self.t.kit(A, rev=2)
        self.t.manifest()
        return old

    def test_fix(self):
        old = self.published()
        r = self.run_script()
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn(f'{A}\t2\t', r.stdout)
        self.assertIn('\tbuild\tNew shader list.', r.stdout)
        self.assertIn(f'release download kits --repo owner/kits --pattern {old[A]["file"]}', (self.gh / 'log').read_text(), 'the previous kit, to compare with')
        self.assertIn(f'would run: gh release upload kits android/app/build/nxkits/{self.t.rows[A]["file"]}', r.stdout)
        self.assertNotIn(f'upload kits android/app/build/nxkits/{old[B]["file"]}', r.stdout, 'an unchanged kit is not uploaded again')
        self.assertIn('1 uploaded', r.stdout)

    def test_fix_outside_the_profiles(self):
        self.published()
        (self.t.root / 'dm/tools').mkdir(parents=True)
        (self.t.root / 'dm/tools/tool.py').write_text('# a tool\n')
        self.git('add', '-A')
        self.git('commit', '-qm', 'a tool')
        r = self.run_script()
        self.assertNotEqual(r.returncode, 0)
        self.assertIn('dm/tools/tool.py', r.stderr)
        self.assertEqual(self.run_script('--allow').returncode, 0)

    def test_a_publish_needs_the_key(self):
        r = self.run_script(dry=False)
        self.assertNotEqual(r.returncode, 0)
        self.assertIn('PN_KITS_KEY', r.stderr)
        self.assertIn('would sign with PN_KITS_KEY', self.run_script().stdout, 'a dry run without it says what it would sign')

    @unittest.skipUnless(shutil.which('openssl'), 'no openssl')
    def test_signed_with_the_key(self):
        key = Path(self.tmp.name) / 'kits.pem'
        kits.keygen(self.t.root, key)
        r = self.run_script(key=key)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn('signed 3 files', r.stdout)
        self.assertRegex(r.stdout, rf'would run: gh release upload kits \S+/kits-{V}\.tsv \S+/kits-{V}\.tsv\.sig')
        stranger = Path(self.tmp.name) / 'other'
        kits.keygen(stranger, Path(self.tmp.name) / 'other.pem')   # another repository's key: not the pair of this tree's public key
        r = self.run_script(key=Path(self.tmp.name) / 'other.pem')
        self.assertNotEqual(r.returncode, 0)
        self.assertIn('not its pair', r.stderr)
        self.assertNotIn('would run: gh release upload', r.stdout, 'a key that is not the pair stops before anything is uploaded')

    def test_fix_that_changes_code(self):
        self.published()
        (self.t.root / f'dm/games/{A}/patches.py').write_text('# a new cut\n')
        self.git('add', '-A')
        self.git('commit', '-qm', 'a cut')
        r = self.run_script('--only', A)
        self.assertNotEqual(r.returncode, 0)
        self.assertIn(f'dm/games/{A}/patches.py', r.stderr)
        self.assertIn('only an app release brings', r.stderr)

    def test_only(self):
        r = self.run_script('--only', A)
        self.assertNotEqual(r.returncode, 0, 'the first publish of a version takes every game')
        self.assertIn('first publish', r.stderr)
        self.published()
        r = self.run_script('--only', A)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn('1 uploaded', r.stdout)
        self.assertRegex(r.stdout, rf'would run: gh release upload kits \S+/kits-index-{V}\.tsv')
        self.online({f'kits-index-{V}.tsv': (self.t.d / f'kits-index-{V}.tsv').read_bytes()})
        r = self.run_script('--only', A)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn(f'--pattern kits-index-{V}.tsv', (self.gh / 'log').read_text(), 'a published index is the base of a fix\'s')

    def test_history_must_hold_the_published_rows(self):
        self.published()
        extra = f'{C}\t1\t2026-11-29\t{V}\t{"5" * 64}\tfirst\tFirst build kit.\n'
        (self.gh / 'assets/kits-history.tsv').write_bytes((self.t.root / kits.HISTORY).read_bytes() + extra.encode())
        r = self.run_script()
        self.assertNotEqual(r.returncode, 0)
        self.assertIn(C, r.stderr)

    def test_prune(self):
        """Kits that no manifest of the last three versions names go; this version's manifest counts, and so do the two before it"""
        self.online({r['file']: None for r in self.t.rows.values()})
        gone, kept = f'kit-{C}-{"a" * 12}.zip', f'kit-{C}-{"b" * 12}.zip'
        row = lambda f: f'{C}\t1\t{f}\t9\t{"0" * 64}\t{"1" * 64}\t{"2" * 64}\n'
        for v, f in (('0.1.7', gone), ('0.1.8', kept), ('0.1.9', kept)):
            self.online({f'kits-{v}.tsv': f'# build kits\tformat 1\tapp {v}\tcommit 0\n{row(f)}'.encode(), f: b'old kit'})
        r = self.run_script()
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn(f'would run: gh release delete-asset kits {gone} --repo owner/kits -y', r.stdout)
        self.assertNotIn(f'delete-asset kits {kept}', r.stdout)
        self.assertIn('1 old ones deleted', r.stdout)


if __name__ == '__main__':
    unittest.main()
