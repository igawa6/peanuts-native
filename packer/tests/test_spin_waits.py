"""The rewriter's spin wait search (patch_nso.py "Spin waits") on hand-assembled AArch64 loops, without game files."""
import ast
from array import array   # spin_word (#120)
from pathlib import Path
import re
import struct
import sys
import unittest

from capstone import Cs, CS_ARCH_ARM64, CS_MODE_ARM
from capstone.arm64 import ARM64_OP_IMM, ARM64_OP_MEM, ARM64_OP_REG

TOOLS = Path(__file__).resolve().parents[1]
# patch_nso.py is a command-line program whose top level loads and rewrites an image: compile only the spin wait search and its constants
tree = ast.parse((TOOLS / 'patch_nso.py').read_text())
# with the per-word decode (patch_nso.py spin_word, spin_rw_at) and its tables
FUNCS = {'spin_ins', 'spin_norm', 'spin_rw', 'spin_kind', 'spin_rmw', 'spin_lock', 'spin_store', 'spin_quick', 'spin_region', 'spin_region1',
         'spin_bt', 'spin_cached', 'spin_word_make', 'spin_word', 'spin_rw_at', 'spin_word_lite', 'spin_rn', 'spin_quick_class', 'spin_bare'}
CONSTS = {'SPIN_PATHS', 'SPIN_STEPS', 'SPIN_STORES', 'SPIN_LSE', 'SPIN_BAD', 'SPIN_STOP', 'SPIN_LOCK0', 'SPIN_STR', 'SPIN_MEM', 'spin_rns', 'SPIN_QK', 'spin_wix', 'spin_wtab', 'SPIN_DMB'}
body = [n for n in tree.body if (isinstance(n, ast.FunctionDef) and n.name in FUNCS) or (isinstance(n, ast.ClassDef) and n.name == 'SpinNo')
        or (isinstance(n, ast.Assign) and any(isinstance(t, ast.Tuple) and any(getattr(e, 'id', None) in CONSTS for e in t.elts) or getattr(t, 'id', None) in CONSTS for t in n.targets))]

# A job queue poll (the shape of Breath of the Wild's main+0xef6354): take the queue's spin lock, look whether the wait is over, release the lock, again.
#   0x00 T:  cbz x20, X                 0x2c     str w12, [x20, #0x100]     0x50     ldr w13, [x21, #0x90]      (the wait is over: take an item,
#   0x04     str w11, [x20, #0x100]     0x30     ldrb w14, [x21, #0x98]     0x54     sub w8, w13, w25            store the new cursor, release
#   0x08 L0: ldr w14, [x9]              0x34     cmp w0, #0                 0x58     add w15, w8, w25            and leave)
#   0x0c     cmp w14, #1                0x38     ccmp w14, #0, #4, ne       0x5c     str w15, [x21, #0x94]
#   0x10     b.eq L0                    0x3c     ldr w25, [x21, #0x94]      0x60     cset w13, hs
#   0x14 L1: ldaxr w14, [x9]            0x40     ccmp w25, #0, #0, ne       0x64     b U
#   0x18     cbz w14, L2                0x44     cset w14, gt               0x68 C:  clrex
#   0x1c     clrex                      0x48     cmp w14, #1                0x6c U:  ldxr w15, [x9] / cmp w15, #1 / b.ne C
#   0x20     b L1                       0x4c     b.ne U                     0x78     stlxr w15, wzr, [x9] / cbnz w15, U
#   0x24 L2: stxr w14, w10, [x9] / cbnz w14, L1                             0x80     cbz w14, T          0x84 X: ret
POLL = [0xb4000434, 0xb901028b, 0xb940012e, 0x710005df, 0x54ffffc0, 0x885ffd2e, 0x3400006e, 0xd5033f5f, 0x17fffffd, 0x880e7d2a, 0x35ffff6e, 0xb901028c,
        0x394262ae, 0x7100001f, 0x7a4019c4, 0xb94096b9, 0x7a401b20, 0x1a9fd7ee, 0x710005df, 0x54000101, 0xb94092ad, 0x4b1901a8, 0x0b19010f, 0xb90096af,
        0x1a9f37ed, 0x14000002, 0xd5033f5f, 0x885f7d2f, 0x710005ff, 0x54ffffa1, 0x880ffd3f, 0x35ffff8f, 0x34fffc0e, 0xd65f03c0]

# The same poll with the short lock form of the game's 1.6.0 build (lock and release: that build's words; what the pass looks at in between is written here after 1.9.0's):
#   0x00 T:  cbz x20, X                 0x14     ldrb w14, [x21, #0x98]     0x28 U:  dmb ish
#   0x04 L1: ldaxr w14, [x9]            0x18     cbz w14, U                 0x2c     str wzr, [x9]
#   0x08     cbnz w14, L1               0x1c     ldr w14, [x21, #0x94]      0x30     b T
#   0x0c     stxr w14, w10, [x9]        0x20     cbz w14, U                 0x34 X:  ret
#   0x10     cbnz w14, L1               0x24     b X
SHORT = [0xb40001b4, 0x885ffd2e, 0x35ffffee, 0x880e7d2a, 0x35ffffae, 0x394262ae, 0x3400008e, 0xb94096ae, 0x3400004e, 0x14000004, 0xd5033bbf, 0xb900013f, 0x17fffff4, 0xd65f03c0]
# and one that begins with the lock: ldaxr / cbnz / stxr / cbnz at 0x00; ldrb w14, [x21, #0x98]; dmb ish; str wzr, [x9]; 0x1c cbz w14, 0x00; ret
SHORT_FIRST = [0x885ffd2e, 0x35ffffee, 0x880e7d2a, 0x35ffffae, 0x394262ae, 0xd5033bbf, 0xb900013f, 0x34ffff2e, 0xd65f03c0]


def region(words, T, bes, scope_only=False):
    md = Cs(CS_ARCH_ARM64, CS_MODE_ARM); md.detail = True
    img = struct.pack('<' + 'I' * len(words), *words) + bytes(64)   # TEXT_END, array and md_lite for spin_word
    scope = {'re': re, 'struct': struct, 'array': array, 'TEXT_END': len(img), 'ARM64_OP_IMM': ARM64_OP_IMM, 'ARM64_OP_MEM': ARM64_OP_MEM, 'ARM64_OP_REG': ARM64_OP_REG,
             'IMG': img, 'md': md, 'md_lite': Cs(CS_ARCH_ARM64, CS_MODE_ARM), 'spin_dec': {}, 'DATA_BLOCKS': [], 'spin_touched': set()}
    exec(compile(ast.Module(body=body, type_ignores=[]), str(TOOLS / 'patch_nso.py'), 'exec'), scope)
    return scope if scope_only else scope['spin_region'](T, bes)


def patched(words=POLL, **at):
    w = list(words)
    for off, word in at.items(): w[int(off[1:], 16) // 4] = word
    return w


class SpinWaits(unittest.TestCase):
    def test_lock_poll_is_a_wait(self):
        g = region(POLL, 0, [0x80])
        self.assertIsNotNone(g)
        self.assertEqual(g['valid'], {0x80})
        self.assertNotIn(0x5c, g['R'])          # the path that takes an item stores a new cursor: not part of the wait
        self.assertEqual({g['nodes'][a]['kind'] for a in g['R']} >= {'acq', 'rel', 'tst', 'stc'}, True)

    def test_store_of_a_changing_value(self):   # the wait path stores w14, which the pass writes
        self.assertIsNone(region(patched(o2c=0xb901028e), 0, [0x80]))

    def test_lock_not_released(self):           # the wait path skips the release (b.ne U → b.ne to the back-edge)
        self.assertIsNone(region(patched(o4c=0x540001a1), 0, [0x80]))

    def test_nothing_polled(self):              # str xzr, [x8]; b back: stores of a constant and no load
        self.assertIsNone(region([0xf900011f, 0x17ffffff], 0, [4]))

    def test_plain_test_loop(self):             # ldr w8, [x0]; cbz w8, back
        g = region([0xb9400008, 0x34ffffe8], 0, [4])
        self.assertIsNotNone(g)
        self.assertEqual(g['valid'], {4})


class ShortLock(unittest.TestCase):   # ldxr / cbnz / stxr / cbnz, given back by dmb and a plain store of zero (spin_bare)
    def test_poll_is_a_wait(self):
        g = region(SHORT, 0, [0x30])
        self.assertIsNotNone(g)
        self.assertEqual(g['valid'], {0x30})
        self.assertNotIn(0x24, g['R'])          # the way out with the lock taken: not part of the wait
        self.assertEqual([(a, g['nodes'][a]['kind']) for a in g['R'] if g['nodes'][a]['kind'] in ('acq', 'rel', 'stc')], [(4, 'acq'), (0x2c, 'rel')])

    def test_poll_that_begins_with_the_lock(self):   # the pause at the lock's own wait stays, the poll's back-edge gets one too
        self.assertEqual(region(SHORT_FIRST, 0, [4, 0x0c, 0x1c])['valid'], {4, 0x1c})

    def test_the_locks_own_wait_keeps_its_pause(self):
        for name, words, T, bes in (('in the poll', SHORT, 4, [8, 0x10]), ('alone', SHORT[1:5] + [0xd65f03c0], 0, [4, 0x0c]),
                                    ('no release', patched(SHORT_FIRST, o18=0xd503201f), 0, [4, 0x0c, 0x1c])):
            with self.subTest(name): self.assertEqual(region(words, T, bes)['valid'], {T + 4})

    def test_not_a_lock_taken_and_given_back(self):
        for name, at in (('no release', dict(o2c=0xd503201f)), ('no barrier', dict(o28=0xd503201f)), ('a barrier for stores only', dict(o28=0xd5033abf)),   # dmb ishst
                         ('zero to another word', dict(o2c=0xb900017f)), ('zero to the next word', dict(o2c=0xb900053f)),   # str wzr, [x11]; str wzr, [x9, #4]
                         ('64 bits of zero', dict(o2c=0xf900013f)), ('a byte of zero', dict(o2c=0x3900013f)),
                         ('the address changed in between', dict(o1c=0x91001129)),   # add x9, x9, #4
                         ('one path releases', dict(o18=0x340000ce)),   # cbz w14 past the release, to the back-edge
                         ('the lock takes no zero', dict(o0c=0x880e7d3f)), ('two words', dict(o0c=0x880e7d4a)), ('the store waits elsewhere', dict(o10=0x35ffffce))):
            with self.subTest(name): self.assertIsNone(region(patched(SHORT, **at), 0, [0x30]))

    def test_nothing_between_the_barrier_and_the_release(self):   # straight on from the lock: dmb ish at 0x20, two words, the store at 0x2c
        for name, word, wait in (('nop', 0xd503201f, True), ('ldr w14, [x21, #0x94]', 0xb94096ae, False), ('str wzr, [x20]', 0xb900029f, False)):
            with self.subTest(name):
                g = region(patched(SHORT, o18=0xd503201f, o1c=0xd503201f, o20=0xd5033bbf, o24=word, o28=0xd503201f), 0, [0x30])
                self.assertEqual(g and g['valid'], {0x30} if wait else None)


class WordValues(unittest.TestCase):   # spin_word's values without details are the detailed decode's
    def test_lite_is_the_detailed_value(self):
        # the poll's words; a lane index (mov x8, v19.d[1]), an SVE vector base (ld1b {z7.s}, p7/z, [z13.s, #0x1f]) and a MOPS set ([x3]!), which need the details
        words = POLL + [0x4e183e68, 0x843fdda7, 0x19d7b403, 0xf9400008, 0x18000040]
        sc = region(words, 0, [0], scope_only=True)
        lite = {a: (m, op) for a, _, m, op in sc['md_lite'].disasm_lite(sc['IMG'][:4 * len(words)], 0)}
        need = 0
        for a, w in enumerate(words):
            v = sc['spin_word_lite'](*lite[4 * a], w, 4 * a)
            if v is None: need += 1; continue
            self.assertEqual(v, sc['spin_word_make'](next(sc['md'].disasm(struct.pack('<I', w), 4 * a)), 4 * a), hex(w))
        self.assertGreaterEqual(need, 2)   # the SVE and MOPS words at least
        for a, w in enumerate(words):   # and spin_word gives the same through either path
            self.assertEqual(sc['spin_word'](4 * a), sc['spin_word_make'](next(sc['md'].disasm(struct.pack('<I', w), 4 * a)), 4 * a))


if __name__ == '__main__':
    unittest.main()
