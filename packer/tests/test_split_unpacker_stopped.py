"""A decoder that refuses a stream goes on; one whose process ends is another failure, and the split told neither apart: it started the decoder again for every file it
could not read (GitHub #2706: 322 starts of the game's host in one split), and the card called both a format the app cannot unpack (GitHub #3376, #3625). The decoders are
stand-in programs that speak the host's pipe protocol and write down each start. No game files."""
import os
import sys
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
PACK = REPO / 'app/src/ondevice/java/dev/peanuts/app/PackService.java'
TEXT = REPO / 'app/src/main/java/dev/peanuts/app/PrepareText.java'
sys.path[:0] = [str(REPO / 'packer')]
ENV = ('DM_GAME', 'DM_UE_HOST', 'DM_UE_HOST_LIB', 'DM_UE_MODULES', 'DM_OODLE_HOST', 'DM_OODLE_MODULES', 'DM_SPLIT_DECODER_OFF', 'DM_OODLE_OOZ', 'DM_OODLE_OOZ_LIB')
HEAD = """#!%s
import os, struct, sys
open(sys.argv[0] + '.starts', 'a').write('x')
i, o = sys.stdin.buffer, sys.stdout.buffer
"""
# a stream that starts with 8C is decoded, one with EE ends the process, any other is refused
WORKS = HEAD + """while len(h := i.read(16)) == 16:
    c, n = struct.unpack('<QQ', h); b = i.read(c)
    if b[:1] == b'\\xee': print('[dm] FATAL in the decoder', file=sys.stderr, flush=True); os._exit(3)
    if b[:1] == b'\\x8c': o.write(struct.pack('<Q', n) + b'D' * n)
    else: print('OODLE ERROR : corrupt', file=sys.stderr, flush=True); o.write(struct.pack('<Q', 0))
    o.flush()
"""
DEAD = HEAD + "print('starting\\nCANNOT LINK EXECUTABLE: library not found', file=sys.stderr); sys.exit(3)\n"
NONE = HEAD + "print('[dm] FATAL DM_OODLE_JOB: main has no decoder', file=sys.stderr); sys.exit(3)\n"
GOOD, BAD, ENDS = b'\x8c' * 40, b'\x11' * 40, b'\xee' * 40


class SplitSide(unittest.TestCase):
    def setUp(self):
        self.old = {k: os.environ.get(k) for k in ENV}
        for k in ENV: os.environ.pop(k, None)
        self.tmp = tempfile.TemporaryDirectory(prefix='split_stopped_'); self.path = Path(self.tmp.name) / 'host'
        os.environ.update(DM_OODLE_HOST=str(self.path), DM_OODLE_MODULES=self.tmp.name, DM_SPLIT_DECODER_OFF='1', DM_GAME='0100000000010000')
        import shader_split
        self.ss = shader_split; self.fresh()

    def fresh(self):
        if self.ss._OODLE is not None: self.ss.oodle_close()
        if hasattr(self.ss, '_OODLE_LOST'): self.ss._OODLE_LOST.clear()

    def tearDown(self):
        self.fresh()
        for k, v in self.old.items():
            if v is None: os.environ.pop(k, None)
            else: os.environ[k] = v
        self.tmp.cleanup()

    def ask(self, body, *streams):
        """→ (each stream's bytes or its error's first line, how often the decoder was started)"""
        self.path.write_text(body % sys.executable, encoding='utf-8'); self.path.chmod(0o755)
        out = []
        for s in streams:
            try: out.append(self.ss.oodle(s, 64))
            except SystemExit as e: out.append(str(e).splitlines()[0])
        return out, len(Path(str(self.path) + '.starts').read_text())

    def test_a_decoder_that_refuses_goes_on(self):
        got, starts = self.ask(WORKS, *[BAD] * 6, GOOD)
        self.assertEqual(starts, 1)
        self.assertEqual(got[6], b'D' * 64)
        for why in got[:6]: self.assertIn("own decoder (run by the app's host) failed on a 40 → 64 byte stream: OODLE ERROR : corrupt; ", why); self.assertNotIn('stopped', why)

    def test_a_decoder_that_cannot_run_is_not_started_for_every_file(self):
        got, starts = self.ask(DEAD, *[GOOD] * 6)
        self.assertEqual(starts, 3)
        for why in got: self.assertIn('the decoder itself stopped (exit code 3): CANNOT LINK EXECUTABLE: library not found', why)
        self.assertIn('not started again', got[3]); self.assertNotIn('not started again', got[2])

    def test_a_game_without_a_known_decoder(self):   # the host ends there too, but at every try: the app's limit, whose card offers no Retry
        got, _ = self.ask(NONE, GOOD)
        self.assertIn("own decoder (run by the app's host) failed on a 40 → 64 byte stream: the host found no decoder it knows in the game's code: [dm] FATAL DM_OODLE_JOB: main has no decoder; ", got[0])
        src = (REPO / 'engine/host/hle_oodle.c').read_text(encoding='utf-8')
        self.assertEqual(src.count('die("DM_OODLE_JOB: main has no'), 2, "the host's words"); self.assertIn('dec_find("DM_OODLE_SERVE");', src)

    def test_a_decoder_that_ran_is_started_again(self):   # those streams end it, the others are read
        got, starts = self.ask(WORKS, GOOD, *[ENDS, GOOD] * 5)
        self.assertEqual((got[0::2], starts), ([b'D' * 64] * 6, 6))
        for why in got[1::2]: self.assertIn('the decoder itself stopped (exit code 3): [dm] FATAL in the decoder', why)

    def test_empty_blocks_say_nothing_about_the_decoder(self):
        got, starts = self.ask(WORKS.replace("b'\\xee'", "b'\\0'"), *[bytes(40)] * 4, GOOD)
        self.assertEqual((got[4], starts), (b'D' * 64, 5))
        for why in got[:4]: self.assertIn('the game file is damaged: ', why)


class AppSide(unittest.TestCase):
    def test_its_own_card(self):
        import uepak
        self.assertIn(f'static final String UNPACKER_STOPPED = "{uepak.STOPPED}";', TEXT.read_text(encoding='utf-8'), "the split's words")
        src = PACK.read_text(encoding='utf-8')
        m = src[src.index('private String splitUnread('):src.index('static List<String> splitSkipped(')]
        self.assertLess(m.index('w.contains(PrepareText.DAMAGED)'), m.index('w.contains(PrepareText.UNPACKER_STOPPED)'))
        self.assertLess(m.index('w.contains(PrepareText.UNPACKER_STOPPED)'), m.index('w.contains("own decoder")'), 'its line names the decoder too')
        self.assertLess(m.index('PrepareText.unpackerStopped('), m.index('a format this app version cannot unpack'))


if __name__ == '__main__':
    unittest.main()
