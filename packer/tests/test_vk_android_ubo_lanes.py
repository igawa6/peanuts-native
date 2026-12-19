"""PEANUTS: vk_android_spv.ubo_const_lanes: the component of an LDC read at a 16-byte aligned record plus a constant (word = (id * 96 + 32) >> 2, component
word & 3) becomes a constant in the uniform buffer's access chain; an index whose low bits depend on the input stays, as does one into another storage class, and a
second run replaces nothing."""
import struct
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'packer'))
import vk_android_spv as spv  # noqa: E402


def ins(op, *w): return [(1 + len(w)) << 16 | op, *w]


def module():
    # %3 float, %4 int, %5 vec4, %6 = 16, %7 vec4[16], %8 block, %9 Uniform ptr, %10 the UBO, %11 Uniform float ptr; constants %20..%25: 0 96 32 2 3 5
    # %12 Input int ptr, %13 the input, %14 Private float ptr, %15 a Private vec4[16]* ... (%16 Private array var), %17 Private float ptr
    words = [ins(17, 1), ins(14, 0, 1), ins(15, 4, 40, *spv.lit_string('main'), 13), ins(16, 40, 7),
             ins(71, 7, 6, 16), ins(71, 8, 2), ins(72, 8, 0, 35, 0), ins(71, 10, 34, 0), ins(71, 10, 33, 0), ins(71, 13, 30, 0), ins(71, 13, 14),
             ins(19, 1), ins(33, 2, 1), ins(22, 3, 32), ins(21, 4, 32, 1), ins(23, 5, 3, 4),
             ins(43, 4, 6, 16), ins(43, 4, 20, 0), ins(43, 4, 21, 96), ins(43, 4, 22, 32), ins(43, 4, 23, 2), ins(43, 4, 24, 3), ins(43, 4, 25, 5),
             ins(28, 7, 5, 6), ins(30, 8, 7), ins(32, 9, 2, 8), ins(59, 9, 10, 2), ins(32, 11, 2, 3),
             ins(32, 12, 1, 4), ins(59, 12, 13, 1), ins(32, 15, 6, 7), ins(59, 15, 16, 6), ins(32, 17, 6, 3),
             ins(54, 1, 40, 0, 2), ins(248, 41),
             ins(61, 4, 50, 13),                                   # id, from the input
             ins(132, 4, 51, 50, 21), ins(128, 4, 52, 51, 22),     # id * 96 + 32
             ins(194, 4, 53, 52, 23),                              # word = >> 2   (low 3 bits known: 0)
             ins(128, 4, 54, 53, 25),                              # word + 5      (low bits: 5)
             ins(194, 4, 55, 54, 23), ins(199, 4, 56, 54, 24),     # row, component (= 1)
             ins(65, 11, 57, 10, 20, 55, 56), ins(61, 3, 58, 57),  # → constant 1
             ins(199, 4, 59, 50, 24),                              # id & 3: depends on the input
             ins(65, 11, 60, 10, 20, 55, 59), ins(61, 3, 61, 60),  # → stays
             ins(65, 17, 62, 16, 55, 56), ins(61, 3, 63, 62),      # a Private array: stays
             ins(253), ins(56)]
    flat = [v for x in words for v in x]
    return spv.Module(struct.pack('<%dI' % (5 + len(flat)), spv.MAGIC, 0x10300, 0, 70, 0, *flat))


def chain(m, i): return next(x for x in m.ins if x[0] & 0xffff == spv.OP_ACCESS_CHAIN and x[2] == i)


class UboConstLanes(unittest.TestCase):
    def test_known_component_only(self):
        m = module()
        kb = spv.low_bits(m)
        self.assertEqual(kb[56], (32, 1))
        self.assertNotIn(59, {k for k, (n, _) in kb.items() if n == 32})
        self.assertEqual(spv.ubo_const_lanes(m), 1)
        one = chain(m, 57)[6]
        self.assertEqual(m.consts[one], (4, [1]))
        self.assertEqual(chain(m, 57)[5], 55)
        self.assertEqual(chain(m, 60)[6], 59)
        self.assertEqual(chain(m, 62)[5], 56)
        again = spv.Module(m.data())
        self.assertEqual(spv.ubo_const_lanes(again), 0)
        self.assertEqual(again.data(), m.data())

    def test_low_bits_rules(self):
        m = module()
        kb = spv.low_bits(m)
        self.assertEqual(kb[51], (5, 0))     # * 96: five zeros
        self.assertEqual(kb[52], (5, 0))     # + 32
        self.assertEqual(kb[53], (3, 0))     # >> 2
        self.assertEqual(kb[54], (3, 5))     # + 5
        self.assertEqual(kb[55], (1, 1))     # >> 2: one known bit left
        self.assertEqual(kb[56], (32, 1))    # & 3: both bits known
