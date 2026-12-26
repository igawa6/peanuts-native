"""packer/patch_nso.py disasm_fn (#3927): a function's instructions are decoded a small piece at a time and without capstone's details, which are asked for one
instruction at a time. In one call with details, a stretch of code with no place to cut (pieces) took 1.9 KB an instruction, each in a block of its own, and Android's
allocator ended the worker. disasm_fn and pieces are taken out of patch_nso.py (the script rewrites a module when it runs, so it is not imported). The instructions must
be capstone's own in every field the rewriter reads, and none may be lost where a piece ends. No game files."""
import ast
import bisect
import random
import struct
import sys
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
try:
    import capstone
    from capstone.arm64 import ARM64_OP_MEM
    HAVE_REWRITER = capstone.cs_version()[0] == 5
except ImportError: HAVE_REWRITER = False

NAMES = {'Insn', 'disasm_fn', 'BIG_FN', 'pieces'}
NOP, ADD, LDR, CBZ, RET = 0xD503201F, 0x91000421, 0xF9400641, 0xB4000040, 0xD65F03C0   # add x1, x1, #1; ldr x1, [x18, #8]; cbz x0, +8
TRAP = 0xE7FFDEFE   # no instruction: capstone stops at it
MOST = 0x4000       # the most code one call may take


def borrowed(img, most=None):
    """disasm_fn and what it needs from patch_nso.py, on the image img. most: a decode of more bytes at once fails, as the phone's allocator did"""
    class Decoder(capstone.Cs):
        def disasm(self, code, offset, count=0): return super().disasm(self.held(code), offset, count)
        def disasm_lite(self, code, offset, count=0): return super().disasm_lite(self.held(code), offset, count)
        def held(self, code):
            if most and len(code) > most: raise MemoryError(f'{len(code) // 4} instructions decoded in one call')
            return code
    md, lite = (Decoder(capstone.CS_ARCH_ARM64, capstone.CS_MODE_ARM) for _ in range(2))
    md.detail = True
    names = lambda n: {n.name} if isinstance(n, (ast.FunctionDef, ast.ClassDef)) else {x.id for t in n.targets for x in ast.walk(t) if isinstance(x, ast.Name)} if isinstance(n, ast.Assign) else set()
    ns = {'struct': struct, 'sys': sys, 'bisect': bisect, 'IMG': img, 'md': md, 'md_lite': lite}
    tree = ast.parse((REPO / 'packer/patch_nso.py').read_text(encoding='utf-8'))
    exec(compile(ast.Module(body=[n for n in tree.body if names(n) & NAMES], type_ignores=[]), 'patch_nso.py', 'exec'), ns)
    return ns


def words(ws): return bytearray(struct.pack(f'<{len(ws)}I', *ws))


def one_by_one(img, fa, fb):
    """The instructions of [fa, fb), each word decoded alone by capstone with details: what disasm_fn must give"""
    md = capstone.Cs(capstone.CS_ARCH_ARM64, capstone.CS_MODE_ARM); md.detail = True
    return [i for a in range(fa, fb, 4) for i in md.disasm(bytes(img[a:a + 4]), a)]


def fields(i):
    """Everything the rewriter reads of an instruction"""
    ops = [(o.type, o.reg, o.imm, o.shift.type, o.shift.value, o.ext) + ((o.mem.base, o.mem.index, o.mem.disp) if o.type == ARM64_OP_MEM else ()) for o in i.operands]
    return i.address, i.mnemonic, i.op_str, bytes(i.bytes), ops, [[i.reg_name(r) for r in rs] for rs in i.regs_access()], i.writeback, list(i.groups)


@unittest.skipUnless(HAVE_REWRITER, 'the rewriter needs Capstone 5')
class Decode(unittest.TestCase):
    def test_a_long_stretch_is_decoded_in_small_pieces(self):
        body = [ADD, LDR, CBZ, NOP]
        img = words(body * (0x50000 // 4 // len(body)) + [RET])   # over BIG_FN, and no ret, br or b to cut after
        ns = borrowed(img, most=MOST)
        self.assertGreater(len(img), ns['BIG_FN'])
        self.assertEqual(ns['pieces'](0, len(img))[0], [(0, len(img))], 'the stretch was cut: the test proves nothing')
        got = ns['disasm_fn'](0, len(img))
        self.assertEqual([i.address for i in got], list(range(0, len(img), 4)))
        self.assertEqual({i.mnemonic for i in got}, {'add', 'ldr', 'cbz', 'nop', 'ret'})
        for i in got[-9:]:   # far into it, their details asked for now
            if i.mnemonic == 'cbz': self.assertEqual(i.operands[-1].imm, i.address + 8)

    def test_an_instruction_is_capstones(self):
        rnd = random.Random(3927)
        kinds = [lambda: rnd.getrandbits(32), lambda: 0xF8000000 | rnd.getrandbits(26), lambda: 0x34000000 | rnd.getrandbits(25), lambda: 0x8B000000 | rnd.getrandbits(24),
                 lambda: 0x08000000 | rnd.getrandbits(24) | rnd.randrange(4) << 30, lambda: 0xA9000000 | rnd.getrandbits(23)]   # any word; loads and stores, branches, add, exclusives, pairs
        img = words([rnd.choice(kinds)() for _ in range(6000)])
        got, want = borrowed(img)['disasm_fn'](8, len(img)), one_by_one(img, 8, len(img))
        self.assertGreater(len(want), 2000)
        self.assertEqual(len(got), len(want))
        for g, w in zip(got, want): self.assertEqual(fields(g), fields(w), f'{w.address:#x} {w.mnemonic} {w.op_str}')

    def test_nothing_is_lost_where_a_piece_ends(self):
        n = MOST // 4
        for start in (0, 1):   # the function's first word
            for traps in ((), (0,), (n - 1,), (n,), (n + 1,), (n - 2, n - 1, n, n + 1), (n - 1, 2 * n - 1), (2 * n,), (3 * n + 9,)):
                ws = [ADD] * (3 * n + 10)
                for t in traps: ws[start + t if start + t < len(ws) else -1] = TRAP
                img = words(ws)
                with self.subTest(start=start, traps=traps):
                    self.assertEqual([i.address for i in borrowed(img)['disasm_fn'](4 * start, len(img))], [a for a in range(4 * start, len(img), 4) if ws[a // 4] != TRAP])

    def test_an_instruction_is_found_by_identity(self):   # the recognizers ask insl.index(ins): two equal words are two instructions
        img = words([NOP, NOP, NOP])
        got = borrowed(img)['disasm_fn'](0, len(img))
        self.assertEqual([got.index(i) for i in got], [0, 1, 2])


if __name__ == '__main__':
    unittest.main()
