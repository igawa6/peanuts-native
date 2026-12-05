"""shader_split.vpak_shaders and vpak_dumps: the VPAK shader archives of Metal Gear Solid 4 (Master Collection Vol. 2). Synthetic archives, no game files needed."""
import contextlib
import io
import os
import struct
import sys
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO / 'dm/gfx/tools'))
_had = os.environ.get('DM_GAME'); os.environ['DM_GAME'] = '0100620012D6E000'   # shader_split loads a profile at import; other tests expect no default game
import shader_split as ss
if _had is None: del os.environ['DM_GAME']
else: os.environ['DM_GAME'] = _had


def code_area(tag, blocks=2):
    """A code area: the graphics magic, then bytes that tell the shaders apart, a whole number of 256-byte blocks"""
    return (ss.GFX_MAGIC + bytes([tag]) * 8).ljust(256 * blocks, bytes([tag]))


def ctl_section(tag, n=0x100):
    """A control section: the control magic and its own length at +0x20"""
    c = bytearray(ss.CTL_MAGIC + bytes([tag]) * (n - 4))
    struct.pack_into('<I', c, 0x20, n)
    return bytes(c)


class VpakShaders(unittest.TestCase):
    def test_shaders_in_file_order_each_once(self):
        a, b = (code_area(1), ctl_section(1)), (code_area(2, 3), ctl_section(2))
        d = b'VPAK' + bytes(60) + b'name\0'.ljust(64, b'\0') + a[0] + a[1] + bytes(37) + b[0] + b[1] + bytes(5) + a[0] + a[1]
        got = ss.vpak_shaders(d, 'x')
        self.assertEqual([(c, k) for c, k, _ in got], [(a[1], a[0]), (b[1], b[0])])   # (ctl, code), the repeat of a taken once
        self.assertEqual([d[off:off + 4] for _, _, off in got], [ss.GFX_MAGIC] * 2)   # the offset is where the code area starts
        self.assertLess(got[0][2], got[1][2])

    def test_a_code_area_not_on_a_256_byte_distance_is_not_taken(self):
        code = code_area(1)[:300 - 8]   # the control section starts 292 bytes after the code magic: not a whole number of blocks
        d = bytes(16) + code + ctl_section(1)
        self.assertEqual(ss.vpak_shaders(d, 'x'), [])

    def test_a_control_section_longer_than_the_file_is_not_taken(self):
        d = bytes(16) + code_area(1) + ctl_section(1)[:0x80]
        self.assertEqual(ss.vpak_shaders(d, 'x'), [])


class VpakDumps(unittest.TestCase):
    def run_dumps(self, files):
        with tempfile.TemporaryDirectory() as t:
            for name, data in files.items():
                p = Path(t) / name; p.parent.mkdir(parents=True, exist_ok=True); p.write_bytes(data)
            out = io.StringIO()
            with contextlib.redirect_stdout(out): got = ss.vpak_dumps(t)
        return got, out.getvalue()

    def test_only_vpak_files_are_read(self):
        shader = code_area(1) + ctl_section(1)
        got, said = self.run_dumps({'a/other.pak': b'ZZZZ' + bytes(5000) + shader, 'b/small.pak': b'VPAK' + shader, 'c.txt': b'hello'})
        self.assertEqual((got, said), ([], ''))   # a file that does not start with VPAK, and one under 4096 bytes, are not looked into

    def test_a_shader_that_is_not_consistent_is_left_out_with_a_red_line(self):
        shader = code_area(1) + ctl_section(1)
        got, said = self.run_dumps({'common/shaders/vfp_Switch.1.pak': b'VPAK' + bytes(5000) + shader})
        self.assertEqual(got, [])
        self.assertIn('[RED]', said)


class VpakAndTheBigAntFallback(unittest.TestCase):
    """scan_blob offers a blob no reader took to Big Ant's blob reader (bigant_shaders). A VPAK archive is read by vpak_dumps, so it must not go there: on Metal Gear Solid 4's archive it took
    a stretch of bytes for a shader whose code area held the control magic, and the split stopped on it."""
    def calls(self, blob):
        seen = []
        real = ss.bigant_shaders
        ss.bigant_shaders = lambda d, label: seen.append(label) or []
        try: ss.scan_blob(blob, 'x', [])
        finally: ss.bigant_shaders = real
        return seen

    def test_a_blob_with_the_control_magic_goes_to_the_big_ant_reader(self):
        self.assertEqual(self.calls(bytes(64) + ss.CTL_MAGIC + bytes(64)), ['x'])

    def test_a_vpak_archive_does_not(self):
        self.assertEqual(self.calls(b'VPAK' + bytes(60) + ss.CTL_MAGIC + bytes(64)), [])


if __name__ == '__main__':
    unittest.main()
