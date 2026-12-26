"""A job queue's poll that takes its lock with ldxr / cbnz / stxr / cbnz and gives it back with dmb and a plain store of zero (Breath of the Wild 1.6.0, #3906): the rewriter's spin
wait search did not know that form as a lock (packer/patch_nso.py spin_bare), so the poll ran without a pause and its workers kept the lock from the thread they waited for. Here two
such loops go through the real rewriter, and the code before and after runs on a small model of a thread whose memory another thread changes: the new code must reach the host's pause on
every pass but the first, never with the lock taken, and do the same loads, stores and barriers in the same order. No game files."""
import os
import struct
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / 'packer/tests'))
try:
    import capstone
    from capstone.arm64 import ARM64_OP_IMM, ARM64_OP_MEM
    HAVE_REWRITER = capstone.cs_version()[0] == 5
except ImportError: HAVE_REWRITER = False

START = 0x100
LOCK, QUEUE = 0x9000, 0xA000   # x9, x21: the poll looks at the byte QUEUE + 0x98 and the word QUEUE + 0x94
STP, BLR, LDP = 0xA9BF7BFD, 0xD63F03C0, 0xA8C17BFD   # stp x29, x30, [sp, #-16]!; blr x30; ldp x29, x30, [sp], #16: the call of the host's pause
READY = {QUEUE + 0x94: 1, QUEUE + 0x98: 1}


def rewrite(words):
    from test_nso import make_nso
    from test_nso_match import image
    raw = image({START: words})
    with tempfile.TemporaryDirectory() as tmp:
        src = Path(tmp) / 'main'; src.write_bytes(make_nso((raw[:0x1000], raw[0x1000:0x3000], raw[0x3000:])))
        r = subprocess.run([sys.executable, str(REPO / 'packer/patch_nso.py'), str(src), tmp, 'main', '--target', 'android'],
                           env=dict(os.environ, DM_GAME='', DM_REWRITE_J='1', DM_REWRITE_NATIVE='0'), capture_output=True, text=True)
        if r.returncode: raise AssertionError(r.stdout + r.stderr)
        return bytes(raw), (Path(tmp) / 'main.patched.bin').read_bytes()


def run(code, world, lost=(), limit=4000):
    """(what the thread does to memory in order, its registers at the ret, the trace's length at each pause). world: {n: {address: value}}, what another thread writes before this thread's
    n-th load. lost: the store-exclusives, by number, that fail although the word did not change"""
    md = capstone.Cs(capstone.CS_ARCH_ARM64, capstone.CS_MODE_ARM); md.detail = True
    word = lambda a: struct.unpack_from('<I', code, a)[0]
    x = {n: 0x1111 * (n + 1) for n in range(31)}; x[9], x[20], x[21], x[10] = LOCK, 1, QUEUE, 1
    mem, trace, pauses, held, reserved, pc, loads, stores = {}, [], [], False, False, START, 0, 0
    reg = lambda i, r: 0 if i.reg_name(r) == 'wzr' else x[int(i.reg_name(r)[1:])]
    for _ in range(limit):
        if word(pc) == STP:
            while word(pc) != BLR: pc += 4
            while word(pc) != LDP: pc += 4
            pc += 4; pauses.append((len(trace), held)); continue
        i = next(md.disasm(code[pc:pc + 4], pc)); pc += 4; o, m = i.operands, i.mnemonic
        at = next((reg(i, q.mem.base) + q.mem.disp for q in o if q.type == ARM64_OP_MEM), None)
        if m == 'ret': return trace, x, pauses
        if m == 'b': pc = o[0].imm
        elif m in ('cbz', 'cbnz'): pc = o[1].imm if (reg(i, o[0].reg) != 0) == (m == 'cbnz') else pc
        elif m in ('ldr', 'ldrb', 'ldxr', 'ldaxr'):
            loads += 1; new = world.get(loads, {}); mem.update(new)
            v = mem.get(at, 0); x[int(i.reg_name(o[0].reg)[1:])] = v; trace.append((m, at, v))
            if 'x' in m: reserved = True
        elif m in ('stxr', 'stlxr'):
            stores += 1; ok = reserved and stores not in lost; reserved = False
            if ok: mem[at] = reg(i, o[1].reg); held = True
            x[int(i.reg_name(o[0].reg)[1:])] = int(not ok); trace.append((m, at, mem.get(at, 0), ok))
        elif m == 'str':
            mem[at] = reg(i, o[0].reg); trace.append((m, at, mem[at]))
            if at == LOCK: held = False
        elif m == 'dmb': trace.append((m, i.op_str))
        elif m != 'nop': raise AssertionError(f'{i.address:#x} {m} {i.op_str}')
    raise AssertionError('the loop did not end')


@unittest.skipUnless(HAVE_REWRITER, 'the rewriter needs Capstone 5')
class ShortLock(unittest.TestCase):
    def test_every_pass_pauses_and_does_the_same(self):
        from test_spin_waits import SHORT, SHORT_FIRST
        for name, words in (('poll', SHORT), ('poll that begins with the lock', SHORT_FIRST)):
            before, after = rewrite(words)
            for case, world, lost in (('the lock is free', {30: READY}, ()), ('store-exclusives fail', {30: READY}, (2, 3, 6)),
                                      ('another thread has the lock', {1: {LOCK: 1}, 9: {LOCK: 0}, 21: {LOCK: 1}, 26: {LOCK: 0}, 40: READY}, (4,))):
                with self.subTest(name, case=case):
                    want, regs, none = run(before, world, lost)
                    got, regs2, pauses = run(after, world, lost)
                    self.assertEqual(none, [])
                    self.assertEqual((got, regs2), (want, regs))
                    self.assertFalse(any(held for _, held in pauses), 'a pause with the lock taken')
                    # a pass ends with the release (the poll) or with a look at a lock that another thread has (the lock's own wait): each is followed by a pause, but for the first pass
                    # (the way into the copy) and one pass where the thread first waits for the lock and then for the job
                    ends = [k + 1 for k, e in enumerate(want) if e[0] == 'str' or e[0] == 'ldaxr' and e[2]]
                    self.assertGreater(len(ends), 8)
                    missing = [k for k in ends[:-1] if k not in {n for n, _ in pauses}]
                    self.assertLessEqual(len(missing), 2 if 1 in world else 1, 'passes without a pause')


if __name__ == '__main__':
    unittest.main()
