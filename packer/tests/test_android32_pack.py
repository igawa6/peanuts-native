"""The AArch32 packer's own integration test, without game data: a synthetic
multi-program dump with an AArch32 program 3, a minimal profile, and a stub
translator.  It checks the default pack folder the launcher's program relay and
Prepare look for, the selected program's offline HTML tree, and the manifest
removal that keeps a failed rebuild from looking complete.

The translation wrapper (tools/arm32_thumb.py) still runs, so the test skips
without Capstone, as the A64 pack tests do.  The fixture's NSO text has no Thumb
roots, so the wrapper never needs Clang."""
import hashlib
import io
import os
import shutil
import struct
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

REPO = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(REPO / 'packer'), str(REPO / 'scripts'), str(REPO / 'packer/tests')]
import pack_android32
import pack_dump
import test_nup

APP = 0x010049900F546000
TID = APP + 3
VER = 262144


def npdm(tid):
    return test_nup.npdm(tid, 0)   # the 64-bit instruction flag clear: AArch32


def module(tag):
    """A valid NSO0 with a zero text segment: no Thumb BLX root for arm32_thumb.py to follow, so no Clang run"""
    hdr, body, mo = bytearray(0x100), b'', 0
    hdr[:4] = b'NSO0'; hdr[0x40:0x60] = hashlib.sha256(tag).digest()
    for i, s in enumerate((bytes(0x1000), b'read-only ' * 8, b'\x01\x02' * 8)):
        struct.pack_into('<III', hdr, 0x10 + i * 0x10, 0x100 + len(body), mo, len(s))
        struct.pack_into('<I', hdr, 0x60 + 4 * i, len(s))
        hdr[0xa0 + 0x20 * i:0xc0 + 0x20 * i] = hashlib.sha256(s).digest()
        body += s; mo = (mo + len(s) + 0xfff) & ~0xfff
    struct.pack_into('<I', hdr, 0xc, 0x38)
    struct.pack_into('<I', hdr, 0x3c, 0x5000)
    return bytes(hdr + body)


def html(d, text):
    p = d / 'html/html1/html-document/launcher_pause_menu.htdocs'
    p.mkdir(parents=True)
    (p / 'index.html').write_text(text)


def dump(root):
    """Program 0's base and a program 3 update: the update's exefs, romfs and its own page, plus program 0's page that the pack must not take"""
    base = root / 'base'
    (base / 'exefs').mkdir(parents=True); (base / 'romfs').mkdir()
    (base / 'exefs/main').write_bytes(module(b'program0'))
    (base / 'exefs/main.npdm').write_bytes(npdm(APP))
    (base / 'romfs/which.txt').write_text('0-base')
    for v, sub, text in ((0, 'base/program/3', '3-base-html'), (VER, f'updates/{VER}/program/3', '3-update-html')):
        p3 = root / sub
        (p3 / 'exefs').mkdir(parents=True); (p3 / 'romfs').mkdir()
        for m in ('main', 'subsdk0', 'sdk'):
            (p3 / f'exefs/{m}').write_bytes(module((m + str(v)).encode()))
        (p3 / 'exefs/main.npdm').write_bytes(npdm(TID))
        (p3 / 'romfs/which.txt').write_text(f'3-{"base" if v == 0 else "update"}')
        html(p3, text)
    p0 = root / f'updates/{VER}/program/0'
    p0.mkdir(parents=True)
    html(p0, '0-update-html')
    (p0 / 'html/html1/html-document/launcher_pause_menu.htdocs/only-program-0.txt').write_text('0')


def stub(path, fail=False):
    path.write_text(
        '#!/usr/bin/env python3\n'
        'import sys\n'
        + ('sys.exit(1)\n' if fail else
           'out = sys.argv[2]\n'
           'for s in (".bin", ".tr.bin", ".tr.idx", ".fixups.tsv"):\n'
           '    with open(out + s, "wb") as f: f.write(b"x")\n'))
    path.chmod(0o755)
    return path


class A32Pack(unittest.TestCase):
    def setUp(self):
        try: import capstone, lz4.block   # noqa: F401
        except ImportError: self.skipTest('no capstone / lz4 (android/environment.yml)')
        self.td = tempfile.TemporaryDirectory(); self.root = Path(self.td.name)
        self.src = self.root / 'Game'; dump(self.src)
        self.games = self.root / 'games'; (self.games / f'{TID:016X}').mkdir(parents=True)
        (self.games / f'{TID:016X}' / 'game.tsv').write_text(
            f'title_id\t{TID:016X}\nprogram_id\t{TID:016X}\narch\t32\nname\tGalaxy test\nmodules\tmain subsdk0 sdk\n')
        self.good = stub(self.root / 'xlate-good')
        self.bad = stub(self.root / 'xlate-bad', fail=True)

    def tearDown(self):
        self.td.cleanup()

    def run_pack(self, target, out=None, xlate=None):
        argv = ['pack_android32.py', str(target), '--program', '3', '--xlate', str(xlate or self.good)]
        if out is not None: argv += ['--out', str(out)]
        with mock.patch.dict(os.environ, {'DM_GAMES_DIR': str(self.games)}), \
             mock.patch.object(sys, 'argv', argv), mock.patch('sys.stdout', io.StringIO()), \
             mock.patch('sys.stderr', io.StringIO()):
            pack_android32.main()

    def test_default_folder_and_program_html(self):
        self.run_pack(self.src)
        out = self.root / f'{TID:016X}-work' / 'android-pack'
        self.assertTrue((out / 'pack.tsv').is_file(), 'the relay and Prepare look for <id>-work/android-pack')
        rows = (out / 'pack.tsv').read_text().splitlines()
        for want in ('arch\t32', 'program\t3', 'application\t010049900F546000',
                     f'romfs\tupdates/{VER}/program/3/romfs'):
            self.assertIn(want, rows)
        self.assertEqual((out / 'html/html1/html-document/launcher_pause_menu.htdocs/index.html').read_text(), '3-update-html')
        self.assertFalse((out / 'html/html1/html-document/launcher_pause_menu.htdocs/only-program-0.txt').exists())
        self.assertEqual(sorted(p.name for p in out.iterdir() if p.is_file()),
                         sorted([f'{m}{s}' for m in ('main', 'subsdk0', 'sdk')
                                 for s in ('.android.key', '.bin', '.tr.bin', '.tr.idx', '.fixups.tsv')] + ['game.tsv', 'pack.tsv']))

    def test_nup_gets_the_program_package_and_page(self):
        nup = test_nup.write_nup(self.src, self.root / 'Game.nup', '--raw')
        out = self.root / 'nup-pack'
        self.run_pack(nup, out)
        rows = (out / 'pack.tsv').read_text().splitlines()
        self.assertIn(f'romfs\tGame.nup:program/3/update/{VER}/romfs', rows)
        self.assertEqual((out / 'html/html1/html-document/launcher_pause_menu.htdocs/index.html').read_text(), '3-update-html')

    def test_failed_rebuild_has_no_manifest(self):
        out = self.root / 'failed-pack'; out.mkdir()
        (out / 'pack.tsv').write_text('old\n')
        with self.assertRaises(SystemExit):
            self.run_pack(self.src, out, self.bad)
        self.assertFalse((out / 'pack.tsv').exists(), 'a failed rebuild must not leave the previous manifest')

    def test_no_page_removes_a_stale_tree(self):
        out = self.root / 'stale-pack'; self.run_pack(self.src, out)
        self.assertTrue((out / 'html').is_dir())
        shutil.rmtree(self.src / f'updates/{VER}/program/3/html')
        self.run_pack(self.src, out)
        self.assertFalse((out / 'html').exists())


if __name__ == '__main__':
    unittest.main()