# PEANUTS(upstream-candidate): regression test for patch_nso.py reserving the 16K frame-step state page
"""patch_nso.py reserves the frame-step state page when KEY_PAGE_OFF lands 16 KiB before a 64 KiB boundary."""
import os
from pathlib import Path
import struct
import subprocess
import sys
import tempfile
import unittest

REPO = Path(__file__).resolve().parents[3]
NOP, RET = 0xD503201F, 0xD65F03C0


def _make_nso(build_id, bss=0x9000):
    text = bytearray(struct.pack('<I', NOP) * 0x400)
    struct.pack_into('<I', text, 4, 0x10)
    text[0x10:0x14] = b'MOD0'
    struct.pack_into('<iiiii', text, 0x14, 0x1000 - 0x10, 0x3000 - 0x10, 0x3000 + bss - 0x10, 0x30, 0x30)
    struct.pack_into('<I', text, 0x100, RET)
    hdr = bytearray(0x100)
    hdr[:4] = b'NSO0'
    hdr[0x40:0x40 + len(build_id)] = build_id
    body = bytes(text) + bytes(0x1000) + bytes(0x1000)
    for i in range(3):
        struct.pack_into('<III', hdr, 0x10 + i * 0x10, 0x100 + 0x1000 * i, 0x1000 * i, 0x1000)
        struct.pack_into('<I', hdr, 0x60 + 4 * i, 0x1000)
    struct.pack_into('<I', hdr, 0x3c, bss)
    return bytes(hdr) + body


def _fixups(path):
    out = {}
    for line in path.read_text(encoding='utf-8').splitlines():
        if line.startswith('# '):
            parts = line[2:].split('\t', 1)
            if len(parts) == 2:
                out[parts[0]] = parts[1]
    return out


class FrameStepStatePageTest(unittest.TestCase):
    def _rewrite(self, tmp, build_id, with_framestep):
        nso_path = tmp / 'main'
        nso_path.write_bytes(_make_nso(build_id))
        out = tmp / ('out_fs' if with_framestep else 'out_plain')
        env = dict(os.environ)
        env['DM_REWRITE_NATIVE'] = '0'
        env['DM_REWRITE_J'] = '1'
        if with_framestep:
            gdir = tmp / 'games' / '0100deadbeef0000'
            gdir.mkdir(parents=True, exist_ok=True)
            # stubs that read the state page (ctx.state): only then is the page named to the host as FPS_STATE_OFF (#1218)
            (gdir / 'patches.py').write_text(
                f"FRAME_STEP = {{{build_id.hex()!r}: lambda ctx: ctx.state}}\n",
                encoding='utf-8',
            )
            env['DM_GAMES_DIR'] = str(tmp / 'games')
            env['DM_GAME'] = '0100deadbeef0000'   # the rewrite loads only the selected profile's patch files
        else:
            env.pop('DM_GAMES_DIR', None); env.pop('DM_GAME', None)
        subprocess.run(
            [sys.executable, str(REPO / 'dm/tools/patch_nso.py'), str(nso_path), str(out), 'main', '--target', 'android'],
            env=env,
            check=True,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
        )
        return _fixups(out / 'main.fixups.tsv'), (out / 'main.patched.bin').stat().st_size

    def test_reserves_state_page_when_key_page_precedes_64k_boundary(self):
        try: import capstone   # noqa: F401
        except ImportError: self.skipTest('no capstone (android/environment.yml)')
        bid = bytes.fromhex('deadbeefcafebabe0011223344556677')
        with tempfile.TemporaryDirectory() as td:
            tmp = Path(td)
            plain_fx, _ = self._rewrite(tmp, bid, with_framestep=False)
            self.assertEqual(int(plain_fx['KEY_PAGE_OFF'], 16), 0xc000)
            self.assertEqual(int(plain_fx['PATCH_OFF'], 16), 0x10000)
            self.assertNotIn('FPS_STATE_OFF', plain_fx)

            fs_fx, fs_size = self._rewrite(tmp, bid, with_framestep=True)
            self.assertEqual(int(fs_fx['KEY_PAGE_OFF'], 16), 0xc000)
            self.assertEqual(int(fs_fx['FPS_STATE_OFF'], 16), 0x10000)
            self.assertEqual(int(fs_fx['PATCH_OFF'], 16), 0x20000)
            self.assertGreaterEqual(fs_size, 0x20000)


if __name__ == '__main__':
    unittest.main()
