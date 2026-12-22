"""The aarch64 Linux AppImage's game window additions (linux/peanuts/pn_launcher.py), without Qt: install() over a stand-in of the base window's globals
(linux/appimage/launcher.py), a stand-in nximport_cli that prints probe lines and counts its runs, and temporary folders for ~/Games and the settings.
What is checked: which game files are found (.xci .nsp .xcz .nsz in any case, and files chosen with Add a game file); a file the importer could not read is
not read again at the next refresh with the same keys file, and is with another one; a title with its base game file is prepared through the builder even
when a .nup of it is there (an update or DLC added later goes in), one with only an update or DLC says that its base game is missing, and the files of a
title whose .nup was made before but whose base file is gone are named as not included; the window's refresh reads new files in the background (a
stand-in QProcess) and lists them when that is done; the style sheet gets text colours. Skipped on Windows (the stand-in importer is a shell script)."""
import hashlib
import importlib.util
import os
import shutil
import stat
import subprocess
import tempfile
import textwrap
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
SRC = REPO / 'linux/peanuts/pn_launcher.py'

BASE, UPD, DLC, OTHER = '0100AAAA00000000', '0100AAAA00000800', '0100AAAA00001001', '0100BBBB00000000'


def load():
    spec = importlib.util.spec_from_file_location('pn_launcher_under_test', SRC)
    m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
    return m


class Window:   # the base window's methods pn_launcher.py wraps (each a stand-in)
    def __init__(self): pass
    def card(self, i, e, runnable, chain): return (i, e, runnable)
    def refresh(self): pass
    def prepare(self, nup, *a, **k): self.prepared = nup
    def run_pack(self): pass
    def pack_done(self, ok): pass
    def tools_done(self, ok): self.tools_ok = ok
    def add_nup(self): pass
    def choose_nup(self, i): pass
    def start(self, script, done): pass
    def stop(self): pass
    def stop_now(self): pass


class Glob:   # the real glob, without the computer's removable media (/run/media, /media): only the test's folders are searched
    @staticmethod
    def glob(pattern):
        import glob
        return [] if pattern.startswith(('/run/media/', '/media/')) else glob.glob(pattern)


class Signal:
    def __init__(self): self.fns = []
    def connect(self, fn): self.fns.append(fn)
    def emit(self, *a): [fn(*a) for fn in self.fns]


class QProcess:   # a stand-in: start() runs the command at once, finished is emitted when the test says so (as the event loop would, later)
    class ProcessChannelMode: MergedChannels = 1
    class ExitStatus: NormalExit, CrashExit = 0, 1
    class ProcessError: FailedToStart = 0
    made = []
    def __init__(self, parent=None):
        self.finished, self.errorOccurred, self.out = Signal(), Signal(), b''; QProcess.made.append(self)
    def setProcessChannelMode(self, m): pass
    def start(self, prog, args): self.out = subprocess.run([prog] + args, stdout=subprocess.PIPE, stderr=subprocess.STDOUT).stdout
    def readAll(self): return self.out
    def finish(self): self.finished.emit(0, QProcess.ExitStatus.NormalExit)


@unittest.skipIf(os.name == 'nt', 'the stand-in importer is a shell script')
class LinuxLauncher(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix='pn-launcher-'))
        self.games, self.conf, self.app = self.tmp / 'Games', self.tmp / 'conf', self.tmp / 'appdir'
        for d in (self.games, self.conf, self.app / 'usr/bin'): d.mkdir(parents=True)
        self.keys = self.tmp / 'prod.keys'; self.keys.write_text('k')
        (self.conf / 'keys.path').write_text(str(self.keys) + '\n')
        self.count = self.tmp / 'probe-count'
        # the stand-in importer: `--keys K probe F...`: a file's titles from the word in its name; a name with "bad" is a file it cannot read
        imp = self.app / 'usr/bin/nximport_cli'
        imp.write_text(textwrap.dedent(f'''\
            #!/bin/sh
            echo x >> "{self.count}"
            shift 3
            for f in "$@"; do
              case "$f" in *bad*) continue ;; esac
              echo "$f  (1 title, 0.1s)"
              case "$f" in
                *base*) echo "  title {BASE}  app {BASE}  kind base  version 0  name \\"Game A\\"  publisher \\"P\\"" ;;
                *upd*)  echo "  title {UPD}  app {BASE}  kind update  version 65536  name \\"Game A\\"  publisher \\"P\\"" ;;
                *dlc*)  echo "  title {DLC}  app {BASE}  kind dlc  version 0  name \\"Game A\\"  publisher \\"P\\"" ;;
                *other*) echo "  title {OTHER}  app {OTHER}  kind update  version 65536  name \\"Game B\\"  publisher \\"P\\"" ;;
              esac
            done
            '''))
        imp.chmod(imp.stat().st_mode | stat.S_IXUSR)
        self.nups = {}   # the base window's own .nup finds, by title
        self.g = {'APPDIR': str(self.app), 'CONF': str(self.conf), 'GAMES': str(self.games), 'PE': str(self.tmp / 'share/packer'),
                  'PACKS': str(self.games / 'PeanutsNative/packs'), 'glob': Glob, 'QMessageBox': None, 'QFileDialog': None,
                  'shq': lambda s: "'" + s + "'", 'SRC': {'chain': 'c', 'commit': 'x'}, 'Window': type('Window', (Window,), {}),   # (a class of its own: install() wraps its methods)
                  'hosts': lambda: {BASE, OTHER},
                  'ID_RE': None, 'yes': None, 'pack_dirs': lambda: [], 'tsv': lambda p: {}, 'QProcess': None, 'STYLE': 'QWidget#root { }',
                  'games': lambda: {i: {'nup': n} for i, n in self.nups.items()}}
        self.m = load(); self.m.install(self.g)

    def tearDown(self):
        import shutil; shutil.rmtree(self.tmp, ignore_errors=True)

    def runs(self): return len(self.count.read_text().splitlines()) if self.count.exists() else 0

    def touch(self, name): p = self.games / name; p.write_bytes(b'x'); return str(p)

    def test_file_kinds_and_case(self):
        a, b, c = self.touch('A base.XCI'), self.touch('A upd.nsz'), self.touch('A dlc.Xcz')
        self.touch('notes.txt')
        e = self.g['games']()[BASE]
        self.assertEqual(sorted(e['pn_files']), sorted([a, b, c]))

    def test_chosen_file_outside_games(self):
        far = self.tmp / 'elsewhere'; far.mkdir(); f = far / 'A base.nsp'; f.write_bytes(b'x')
        (self.conf / 'game-files.txt').write_text(str(f) + '\n')
        self.assertIn(str(f), self.g['games']()[BASE]['pn_files'])

    def test_unreadable_file_is_not_read_again(self):
        self.touch('A base.xci'); bad = self.touch('bad dump.xci')
        gs = self.g['games'](); self.assertEqual(gs['~keys']['pn_keys'], [bad]); n = self.runs()
        gs = self.g['games'](); self.assertEqual(gs['~keys']['pn_keys'], [bad])
        self.assertEqual(self.runs(), n, 'a file already found unreadable with these keys was read again')
        self.keys.write_text('other keys'); os.utime(self.keys, (1, 1))
        self.g['games'](); self.assertEqual(self.runs(), n + 1, 'another keys file should read it again')

    def test_base_goes_through_the_builder_even_with_a_nup(self):
        base = self.touch('A base.xci'); self.touch('A upd.nsp')
        self.nups[BASE] = str(self.games / 'PeanutsNative/Game A [0100AAAA00000000][v65536].nup')
        e = self.g['games']()[BASE]
        self.assertEqual(e['nup'], base); self.assertTrue(e['pn_import'])

    def test_update_alone_says_base_missing(self):
        self.touch('A upd.nsp')
        e = self.g['games']()[BASE]
        self.assertTrue(e.get('pn_nobase')); self.assertNotIn('pn_import', e); self.assertEqual(e['name'], 'Game A')

    def test_update_alone_beside_an_old_nup(self):
        upd = self.touch('A upd.nsp'); self.nups[BASE] = '/x/old.nup'
        e = self.g['games']()[BASE]
        self.assertEqual(e['nup'], '/x/old.nup'); self.assertEqual(e['pn_unused'], [upd]); self.assertNotIn('pn_nobase', e)

    def test_window_refresh_reads_in_the_background(self):
        self.touch('A base.xci')
        QProcess.made.clear(); self.g['QProcess'] = QProcess
        win = type('Win', (), {})(); listed = []   # (not Window(): its __init__, wrapped, makes Qt buttons)
        win.refresh = lambda: listed.append(self.g['games'](win))   # the window's refresh when the read is done
        gs = self.g['games'](win)
        self.assertNotIn(BASE, gs); self.assertEqual(gs['~reading']['pn_reading'], [str(self.games / 'A base.xci')])
        self.g['games'](win); self.assertEqual(len(QProcess.made), 1, 'a second refresh started another read')
        QProcess.made[0].finish()
        self.assertEqual(len(listed), 1); self.assertIn(BASE, listed[0]); self.assertNotIn('~reading', listed[0])
        n = self.runs(); self.g['games'](win); self.assertEqual(self.runs(), n, 'what was read in the background was read again')

    def test_tools_done_checks_the_tools(self):   # kde-inhibit exits 0 even when the download failed
        win = self.g['Window'].__new__(self.g['Window']); win.src = str(self.tmp / 'share/packer/src-x')
        self.g['Window'].tools_done(win, True); self.assertFalse(win.tools_ok, 'no tools, yet getting them counted as done')
        pe = self.tmp / 'share/packer'
        for f in ('src-x/linux/tools/linux-pack.sh', 'venv/bin/python', 'dotnet/dotnet'):
            p = pe / f; p.parent.mkdir(parents=True, exist_ok=True); p.write_text(''); p.chmod(0o755)
        self.g['Window'].tools_done(win, True); self.assertTrue(win.tools_ok)
        self.g['Window'].tools_done(win, False); self.assertFalse(win.tools_ok)

    def test_style_gets_text_colours(self):
        self.assertIn('QPushButton { color:', self.g['STYLE'])
        self.assertIn('QWidget#root > QLabel#detail', self.g['STYLE']); self.assertNotIn('QWidget#root QLabel', self.g['STYLE'])   # (a message box is the window's child: its label keeps the theme's colour)


@unittest.skipIf(os.name == 'nt', 'AppRun is a shell script')
class FpsLocker(unittest.TestCase):
    """linux/peanuts/pn_fpslocker.sh as AppRun sources it: the pack's game.tsv FPSLocker rows go to the host as the Android app passes them"""
    MAIN = '68edafd68c7bc1a1af50b82aac838018'

    def run_with(self, rows, env='', main=MAIN):
        with tempfile.TemporaryDirectory() as d:
            Path(d, 'pack.tsv').write_text(f'title_id\t010035F022078000\nbuild\tmain={main}\nbuild\tsdk=2aef2cffb104ee7c9e212fd2f4c731e9\n')
            Path(d, 'game.tsv').write_text('fps_target\t60\n' + ''.join('\t'.join(r) + '\n' for r in rows))
            sh = (f'setdef() {{ eval "[ -n \\"\\${{$1+x}}\\" ]" || export "$1=$2"; }}; note() {{ :; }}; PACK={d}; {env} . {REPO}/linux/peanuts/pn_fpslocker.sh; '
                  'env | grep ^DM_FPSLOCKER | sort; set | grep -c ^pn_ || true')
            out = subprocess.run(['sh', '-c', sh], capture_output=True, text=True, check=True).stdout.split('\n')
        self.assertEqual(out[-2], '0')   # its variables are unset again
        return dict(l.split('=', 1) for l in out[:-2] if l)

    def test_rows(self):
        e = self.run_with([('fpslocker', self.MAIN, 'target_f32', '0x8dbfb40/0x0/0x9c8', '1', '0'), ('fpslocker', self.MAIN, 'vsync_u32', '0x99ab2e8', '2', '0')])
        self.assertEqual(e, {'DM_FPSLOCKER': f'{self.MAIN},target_f32,0x8dbfb40/0x0/0x9c8,1,0;{self.MAIN},vsync_u32,0x99ab2e8,2,0', 'DM_FPSLOCKER_INTERVAL': '1'})
        self.assertEqual(self.run_with([]), {})   # no rows: nothing

    def test_plan(self):
        plan = ('fpslocker_plan', self.MAIN, 'clock', '0x1234', '60')
        self.assertEqual(self.run_with([plan]), {'DM_FPSLOCKER_PLAN': f'{self.MAIN},clock,0x1234,60', 'DM_FPSLOCKER_INTERVAL': '1'})
        self.assertEqual(self.run_with([plan], main='0' * 32), {})   # a plan for another main build: the game's own rate (the host would refuse it)

    def test_left_alone(self):
        rows = [('fpslocker', self.MAIN, 'target_f32', '0x10', '1', '0')]
        self.assertEqual(self.run_with(rows + [('fps_plan_120', self.MAIN, 'a', 'b', 'c')]), {})   # the Android app's 120 fps modes
        self.assertEqual(self.run_with(rows, env='DM_FPSLOCKER=; export DM_FPSLOCKER;'), {'DM_FPSLOCKER': ''})   # a settings line wins over all of it


@unittest.skipIf(os.name == 'nt', 'linux-pack.sh is a shell script')
class LargeTables(unittest.TestCase):
    """linux/tools/linux-pack.sh tables: Prepare gets the one game's large tables (kits/tables) before the packer reads them"""
    BLOB = b'a table\n'

    def run_tables(self, title_id, manifests, stored=True):
        """linux-pack.sh with the real scripts/tables.py on a tree of these manifests; stored: their one table is in the store, so nothing is downloaded"""
        blob = hashlib.sha1(b'blob %d\0' % len(self.BLOB) + self.BLOB).hexdigest()
        with tempfile.TemporaryDirectory() as d:
            for f in ('linux/tools/linux-pack.sh', 'scripts/tables.py', 'games/game.py'):
                Path(d, f).parent.mkdir(parents=True, exist_ok=True); shutil.copy2(REPO / f, Path(d, f))
            Path(d, 'kits/tables').mkdir(parents=True)
            for m in manifests: Path(d, 'kits/tables', m + '.tsv').write_text(f'shader_map.tsv\t{blob}\t{len(self.BLOB)}\n')
            if stored: p = Path(d, 'env/tables', blob, 'shader_map.tsv'); p.parent.mkdir(parents=True); p.write_bytes(self.BLOB)
            env = {k: v for k, v in os.environ.items() if k != 'DM_TABLES_STORE'}
            env.update(NX_PACK_ENV=f'{d}/env', GIT_ALLOW_PROTOCOL='none')   # (no download from a test)
            r = subprocess.run(['/bin/sh', f'{d}/linux/tools/linux-pack.sh', 'tables', title_id], capture_output=True, text=True, env=env)
            return r.returncode, r.stdout.replace(d, '<tree>')

    @unittest.skipUnless(shutil.which('git'), 'git is missing')
    def test_this_game_and_its_programs(self):
        rc, out = self.run_tables('0100AAAA00001000', ['0100AAAA00001000', '0100AAAA00001001', '0100AAAA00002000'])
        self.assertEqual(rc, 0, out); self.assertIn('all 2 are in <tree>/env/tables', out)

    def test_no_manifest_gets_nothing(self):
        self.assertEqual(self.run_tables('0100AAAA00001000', ['0100AAAA00002000']), (0, ''))

    @unittest.skipUnless(shutil.which('git'), 'git is missing')
    def test_a_failed_download_stops(self):
        rc, out = self.run_tables('0100AAAA00001000', ['0100AAAA00001000'], stored=False); self.assertEqual(rc, 1, out); self.assertIn("[RED] the game's shader tables", out)

    def test_not_a_title_id(self):
        for t in ('', '../../x', '0100AAAA0000100'): self.assertEqual(self.run_tables(t, [])[0], 1, t)


@unittest.skipIf(os.name == 'nt', 'AppRun is a shell script')
class AppRunSettings(unittest.TestCase):
    """linux/appimage/AppRun with a stand-in host that prints its environment: the console mode it gets, and the RAM saver's default (AppRun's reads of
    /proc come from files here, through a stand-in awk)"""
    GAME = '0100AAAA00000000'

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix='pn-apprun-')); self.addCleanup(shutil.rmtree, self.tmp)
        self.conf, self.pack = self.tmp / 'conf/banananative', self.tmp / 'pack'
        for d in (self.conf, self.pack, self.tmp / 'bin', self.tmp / 'app/usr/bin'): d.mkdir(parents=True)
        (self.pack / 'pack.tsv').write_text(f'title_id\t{self.GAME}\nname\tA game\n')
        self.exe(self.tmp / f'app/usr/bin/nxhost_{self.GAME}', f'env | grep -E "^(DM|TU)_" > "{self.tmp}/env"\n')
        self.exe(self.tmp / 'bin/awk', f'for a; do shift; case "$a" in /proc/meminfo|/proc/swaps) a="{self.tmp}/${{a#/proc/}}" ;; esac; set -- "$@" "$a"; done; exec {shutil.which("awk")} "$@"\n')
        self.memory(8 << 20, [])

    def exe(self, path, text): path.write_text('#!/bin/sh\n' + text); path.chmod(0o755)

    def memory(self, kb, swaps):
        (self.tmp / 'meminfo').write_text(f'MemTotal: {kb} kB\nMemAvailable: {kb} kB\nSwapTotal: {sum(k for _, k in swaps)} kB\n')
        (self.tmp / 'swaps').write_text('Filename Type Size Used Priority\n' + ''.join(f'{n} partition {k} 0 100\n' for n, k in swaps))

    def run_with(self, conf='', **env):   # -> (what the host got, launcher.log)
        (self.conf / f'{self.GAME}.env').write_text(conf); (self.tmp / 'env').unlink(missing_ok=True)
        e = {k: v for k, v in os.environ.items() if not k.startswith(('DM_', 'NX_', 'TU_')) and k not in ('DISPLAY', 'WAYLAND_DISPLAY', 'APPIMAGE')}
        e.update(HOME=str(self.tmp), XDG_CONFIG_HOME=str(self.tmp / 'conf'), XDG_DATA_HOME=str(self.tmp / 'data'), APPDIR=str(self.tmp / 'app'),
                 PATH=f'{self.tmp}/bin:' + e['PATH'], NX_GOVERNOR='0', **env)
        r = subprocess.run(['sh', str(REPO / 'linux/appimage/AppRun'), str(self.pack)], env=e, stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=30)
        self.assertEqual(r.returncode, 0, r.stderr)
        return dict(l.split('=', 1) for l in (self.tmp / 'env').read_text().splitlines()), (self.tmp / 'data/banananative/launcher.log').read_text()

    def test_docked_reaches_the_host_as_a_number(self):
        for conf, env, want in (('', {}, '0'), ('DM_OPMODE=handheld\n', {}, '0'), ('DM_OPMODE=docked\n', {}, '1'), ('DM_OPMODE=1\n', {}, '1'), ('DM_OPMODE=0\n', {}, '0'),
                                ('', {'DM_OPMODE': 'docked'}, '1'), ('DM_OPMODE=docked\n', {'DM_OPMODE': '0'}, '0')):
            with self.subTest(conf=conf, env=env): self.assertEqual(self.run_with(conf, **env)[0]['DM_OPMODE'], want)
        got, log = self.run_with('DM_OPMODE=tv\n'); self.assertEqual(got['DM_OPMODE'], '0'); self.assertIn('DM_OPMODE=tv is not handheld or docked', log)

    def test_fix_flashing_sets_turnips_switch(self):
        for conf, env, want in (('', {}, None), ('DM_VK_TU_FLUSHALL=0\n', {}, None), ('DM_VK_TU_FLUSHALL=1\n', {}, 'flushall'), ('DM_VK_TU_FLUSHALL=1\n', {'TU_DEBUG': 'sysmem'}, 'sysmem')):
            with self.subTest(conf=conf, env=env): self.assertEqual(self.run_with(conf, **env)[0].get('TU_DEBUG'), want)

    def test_ram_saver_is_off_only_with_memory_and_zram(self):
        G, page = 1 << 20, os.sysconf('SC_PAGESIZE') // 1024; big = int(10.9 * G)   # (/proc/swaps: a device's size less the page of its swap header)
        for mem, swaps, conf, env, want in ((big, [('/dev/zram0', 11 * G - page)], '', {}, '0'), (big, [('/dev/zram0', 4 * G - page)], '', {}, '0'),
                                            (big, [('/dev/zram0', 2 * G - page), ('/dev/zram1', 2 * G - page)], '', {}, '0'), (big, [('/dev/zram0', 3 * G - page)], '', {}, '1'),
                                            (big, [], '', {}, '1'), (big, [('/home/swapfile', 16 * G)], '', {}, '1'), (int(7.4 * G), [('/dev/zram0', 11 * G - page)], '', {}, '1'),
                                            (big, [('/dev/zram0', 11 * G - page)], 'DM_MEM_FILEBACK=1\n', {}, '1'), (big, [], 'DM_MEM_FILEBACK=0\n', {}, '0'),
                                            (big, [], 'DM_MEM_FILEBACK=1\n', {'DM_MEM_FILEBACK': '0'}, '0')):
            with self.subTest(mem=mem, swaps=swaps, conf=conf, env=env):
                self.memory(mem, swaps); self.assertEqual(self.run_with(conf, **env)[0]['DM_MEM_FILEBACK'], want)


if __name__ == '__main__':
    unittest.main()
