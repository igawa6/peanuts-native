"""Splatoon 2's encrypted RomFS files (nisasyst.py): the key from a string of main and the file's path, CBC, the padding. Synthetic files and a made-up string; no game files. The
AES is a stand-in (its own tests are uepak's), so the test runs where no AES module is built."""
import contextlib
import io
import os
import random
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import nisasyst
import uepak
_game = os.environ.get('DM_GAME')
os.environ.setdefault('DM_GAME', '0100000000010000')   # shader_split.py takes a profile when it is imported
import shader_split
if _game is None: del os.environ['DM_GAME']

DIGITS = ''.join(random.Random(1).choices('0123456789abcdef', k=256)).encode()
IMAGE = b'\0' * 64 + b'0123456789abcdef' * 4 + b'\0' + DIGITS + b'\0'   # a shorter string of digits beside it
PATH = 'Model/Test_000.Nin_NX_NVN.szs'


def ecb(key, d): return bytes(c ^ key[i % 16] for i, c in enumerate(d))   # its own inverse


def xor(a, b): return bytes(x ^ y for x, y in zip(a, b))


def encrypted(plain, path=PATH):
    key, iv = nisasyst.key_iv(DIGITS, path)
    n = 16 - len(plain) % 16; plain += bytes([n]) * n
    out, prev = b'', iv
    for i in range(0, len(plain), 16): prev = ecb(key, xor(plain[i:i + 16], prev)); out += prev
    return out + b'nisasyst'


@mock.patch.object(uepak, 'aes_decrypt', ecb)
class Nisasyst(unittest.TestCase):
    def test_round_trip(self):
        for n in (1, 11, 12, 13, 15, 16, 17, 28, 1000):
            plain = b'Yaz0' + bytes(i * 7 & 255 for i in range(n))
            self.assertEqual(nisasyst.decrypt(encrypted(plain), [PATH], IMAGE), plain)

    def test_in_chunks(self):
        plain = b'SARC' + random.Random(2).randbytes(400)
        for size in (16, 48, 400, 416):
            with mock.patch.object(nisasyst, 'CHUNK', size): self.assertEqual(nisasyst.decrypt(encrypted(plain), [PATH], IMAGE), plain)

    def test_the_right_string_and_path_of_several(self):
        other = ''.join(random.Random(3).choices('0123456789abcdef', k=256)).encode()
        plain = b'Yaz0' + bytes(99)
        self.assertEqual(nisasyst.decrypt(encrypted(plain), ['v1/' + PATH, PATH], other + b'\0' + IMAGE), plain)

    def test_an_unknown_head_is_refused(self):   # good padding is not enough
        with self.assertRaises(nisasyst.Error): nisasyst.decrypt(encrypted(b'none' + bytes(40)), [PATH], IMAGE)

    def test_the_path_is_part_of_the_key(self):
        self.assertNotEqual(nisasyst.key_iv(DIGITS, PATH), nisasyst.key_iv(DIGITS, 'Model/Test_001.Nin_NX_NVN.szs'))

    def test_refused(self):
        d = encrypted(b'Yaz0' + bytes(40))
        for bad, img in ((d, b'\0' * 64), (d[:-1], IMAGE), (d[1:], IMAGE), (b'nisasyst', IMAGE)):
            with self.assertRaises(nisasyst.Error): nisasyst.decrypt(bad, [PATH], img)

    def test_the_generator(self):   # sead::Random seeded with 0
        r = nisasyst._random(0)
        st = [1, 0x6C078967, 0x714ACB41, 0x48077044]
        t = (st[0] ^ st[0] << 11) & 0xffffffff
        self.assertEqual(next(r), t ^ t >> 8 ^ st[3] ^ st[3] >> 19)


class Split(unittest.TestCase):
    """shader_split.plain_blob on an encrypted file"""
    PLAIN = b'SARC' + bytes(60)

    def read(self, rel, aes=ecb, mains='main'):
        out = io.StringIO()
        with tempfile.TemporaryDirectory() as t:
            p = os.path.join(t, 'f.szs')
            with open(p, 'wb') as f: f.write(encrypted(self.PLAIN))
            with mock.patch.object(uepak, 'aes_decrypt', aes), mock.patch.dict(os.environ, {'DM_SPLIT_MAINS': mains}), \
                 mock.patch.object(shader_split, 'ea_main_image', lambda: IMAGE), contextlib.redirect_stdout(out):
                d, kind = shader_split.plain_blob(p, rel, encrypted(self.PLAIN)[:16])
        return d, kind, out.getvalue()

    def test_the_scan_s_tag_is_not_part_of_the_path(self):
        for rel in (PATH, 'v327680/' + PATH, 'aoc/101/' + PATH): self.assertEqual(self.read(rel), (self.PLAIN, None, ''), rel)

    def test_left_as_it_is_with_a_note(self):
        def no_module(key, d): raise ModuleNotFoundError("No module named '_nxaes'", name='_nxaes')
        for kw, why in (({'mains': ''}, 'DM_SPLIT_MAINS'), ({'aes': no_module}, '_nxaes module'), ({'rel': 'Model/Other.szs'}, 'no string')):
            d, _, out = self.read(**{'rel': PATH, **kw})
            self.assertEqual(d, encrypted(self.PLAIN)); self.assertIn(why, out); self.assertEqual(out.count('note:'), 1)


if __name__ == '__main__':
    unittest.main()
