#!/usr/bin/env python3
"""The shader split reads id Tech 6's IDCL archives (GitHub issue #4130: Wolfenstein II: The New Colossus, "The app found no shaders in the game files"). Their version is 12
like id Tech 7's (DOOM Eternal, packer/tests/test_idcl.py), but the header is 4 bytes shorter and its fields are 8 bytes later. The map's source labels of both are fixed here:
a kit's shader_map.tsv has them, and the app refuses a build whose shaders do not match it. Synthetic archives, no game data."""
import atexit
import contextlib
import io
import os
import shutil
import struct
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / 'packer'))
GAME = '0100F00DF00D0000'   # a profile only this test has
BUILD = bytes(range(0x10, 0x20))
PROFILES = Path(tempfile.mkdtemp(prefix='split-idcl6-'))
atexit.register(shutil.rmtree, PROFILES, ignore_errors=True)
PROFILE = PROFILES / GAME
PROFILE.mkdir()
(PROFILE / 'game.tsv').write_text(f'title_id\t{GAME}\nbuild\tv0\t1.0.0\tmain={BUILD.hex()}\nshader_groups\t/base/=base\nshader_note\tTest shaders\n')
with mock.patch.dict(os.environ, {'DM_GAMES_DIR': str(PROFILES), 'DM_GAME': GAME}):   # shader_split loads a profile at import
    import shader_split as ss
import romfs   # noqa: E402  after the path above

TABLES = ('shader_map.tsv', 'shader_facts.tsv', 'shader_pairs.tsv', 'pso_pairs.tsv')
KRAKEN = b'\xcc\x06'   # an Oodle Kraken block that is kept whole: this, then the bytes (up to 0x40000)
RED = 'the IDCL index cannot be read'


def stage(sph, n):
    """(control section, code area) of one stage, with n in an instruction word: each n is another shader"""
    code = ss.GFX_MAGIC + bytes(0x2c) + struct.pack('<I', sph) + bytes(0x4c) + bytes.fromhex('0f00000000000000') * 7 + struct.pack('<Q', n)
    ctl = bytearray(0x880); ctl[:4] = ss.CTL_MAGIC
    struct.pack_into('<I', ctl, 0x20, len(ctl)); struct.pack_into('<I', ctl, 0x704, len(code))
    return bytes(ctl), code


def vs(n): return stage(0x0461, n)
def ps(n): return stage(0x1462, n)


def glslc(*stages):
    """A GLSLC output: +0x44 its length, +0x4c the section count, a 0x90-byte header per section from +0x90, each section's data its control section and code area"""
    d = bytearray(0x90 * (len(stages) + 1)); d[:4] = b'\x91\x68\x86\x19'; struct.pack_into('<I', d, 0x4c, len(stages))
    for i, (ctl, code) in enumerate(stages):
        struct.pack_into('<III', d, 0x90 + 0x90 * i, len(ctl) + len(code), len(d), 0); struct.pack_into('<4I', d, 0xc0 + 0x90 * i, 0, len(ctl), len(code), len(ctl))
        d += ctl + code
    struct.pack_into('<I', d, 0x44, len(d))
    return bytes(d)


def unpack(comp, n):
    """The Oodle decoder's stand-in: only a Kraken block that is kept whole"""
    if comp[:2] != KRAKEN or len(comp) != n + 2: raise ValueError('not a Kraken block of that length')
    return bytes(comp[2:])


def archive(members, tech=6, version=12, gap=0):
    """An IDCL archive of members (type, name, data[, the stored bytes]) → (bytes, {field: its offset in the header}, {name: the data's offset}).
    The type and name pairs start at an odd index of the string index table, as in Wolfenstein II's base archive. gap: this many bytes between the header and the file table"""
    later, head = (8, 0x78) if tech == 6 else (0, 0x7c)
    strings = list(dict.fromkeys(s for t, n, *_ in members for s in (t, n)))
    index = [0] + [strings.index(s) for t, n, *_ in members for s in (t, n)] if members else []
    text, offs = b'', []
    for s in strings: offs.append(len(text)); text += s.encode() + b'\0'
    files = head + gap
    names = files + 0x90 * len(members)
    table = struct.pack(f'<{1 + len(offs)}Q', len(offs), *offs) + text
    end = names + len(table)
    deps = struct.pack('<2I', 7, 9) if members else b''   # dependency indices, before the string index table
    ids = end + -end % 4
    meta = bytes(ids - end) + deps + struct.pack(f'<{len(index)}Q', *index)
    data = end + len(meta) + 4
    data += -data % 0x40
    at, blob, entries, where = data, b'', b'', {}
    for i, (_, name, raw, *stored) in enumerate(members):
        body = stored[0] if stored else raw
        e = bytearray(0x90); struct.pack_into('<Q', e, 0x20, 1 + 2 * i); struct.pack_into('<3Q', e, 0x38, at, len(body), len(raw))
        entries += e; blob += body; where[name] = at; at += len(body)
    h = bytearray(files); h[:4] = b'IDCL'; struct.pack_into('<I', h, 4, version)
    struct.pack_into('<4I', h, 0x20 + later, len(members), 0, len(deps) // 4, len(index))
    struct.pack_into('<6Q', h, 0x40 + later, names, end, files, end, ids, data)
    d = bytes(h) + entries + table + meta + b'IDCL'   # the tables end with the magic, before the aligned data
    fields = {f: at + later for f, at in (('files', 0x20), ('indices', 0x2c), ('names', 0x40), ('end', 0x48), ('table', 0x50), ('ids', 0x60), ('data', 0x68))}
    return (d + bytes(data - len(d)) + blob if members else d), fields, where


REL = 'base/gameresources.resources'
STORED, PACKED = glslc(vs(1), ps(2)), glslc(ps(3))
MEMBERS = [('image', 'textures/a', b'pixels'), ('renderProgResource', 'guiblend', STORED), ('renderProgDatabase', 'db', glslc(vs(9))),
           ('renderProgResource', 'ssao/blur', PACKED, KRAKEN + PACKED)]


def shaders(label):   # label(name) → the label of that program's entry
    return {f'{label("guiblend")}#GLSLC@0x0#var': [ss.skey(*vs(1)), ss.skey(*ps(2))], f'{label("ssao/blur")}#GLSLC@0x0': [ss.skey(*ps(3))]}


class Direct(io.RawIOBase):
    """A file as a direct NSP or XCI build gives it (nsp_romfs._NspFile): reads and seeks only; its fileno(), where that class would copy the whole file, is an error"""
    copies_on_fileno = True
    reads: list = []   # the length of every read, all files together
    def __init__(self, path): self.b = io.BytesIO(Path(path).read_bytes())
    def readable(self): return True
    def seekable(self): return True
    def seek(self, *a): return self.b.seek(*a)
    def tell(self): return self.b.tell()
    def readinto(self, m):
        n = self.b.readinto(m); Direct.reads.append(n)
        return n
    def fileno(self): raise AssertionError('a copy of the whole file')


class Files(unittest.TestCase):
    def setUp(self):
        self.dir = Path(tempfile.mkdtemp(prefix='split-idcl6-')); self.addCleanup(shutil.rmtree, self.dir)

    def file(self, rel, data):
        p = self.dir / 'romfs' / rel; p.parent.mkdir(parents=True, exist_ok=True); p.write_bytes(data)
        return str(p), rel

    def scan(self, *files):
        """The split's own way over files: its jobs, then each job's scan → ({source label: [keys]}, the reasons of what could not be read, what was printed)"""
        got, bad = {}, []
        with contextlib.redirect_stdout(io.StringIO()) as log, mock.patch.object(ss, 'oodle', unpack):
            self.jobs, self.rest = ss.scan_jobs(list(files), None)
            for job in self.jobs + self.rest:
                _, keys, _, extra = ss.scan_file(job)
                for key, v in keys.items(): got.setdefault(v[0], []).append(key)
                if isinstance(extra, tuple): bad.append(extra[1])
        return got, bad, log.getvalue()

    def refused(self, data, why):
        """The archive is named with a red line, and its bytes are not searched as a plain file's"""
        got, bad, log = self.scan(self.file(REL, data))
        self.assertEqual((got, bad, self.jobs, self.rest), ({}, [], [], []))
        self.assertRegex(log, rf'^\[RED\] /{REL}: {RED} \(.*{why}.*\); skipped\n$')


class Archives(Files):
    def test_id_tech_6(self):
        data, _, at = archive(MEMBERS)
        got, bad, log = self.scan(self.file(REL, data))
        self.assertEqual((bad, log, self.rest), ([], '', []))
        self.assertEqual(got, shaders(lambda name: f'/{REL}#{name}@{at[name]:#x}'))

    def test_id_tech_7_as_before(self):
        got, bad, log = self.scan(self.file(REL, archive(MEMBERS, tech=7)[0]))
        self.assertEqual((bad, log, self.rest), ([], '', []))
        self.assertEqual(got, shaders(lambda name: f'/{REL}/{name}'))

    def test_archives_without_render_programs(self):
        """The game's 21 sound banks, and an archive of nothing, which ends before the aligned start of its data"""
        empty = archive([])[0]
        self.assertEqual(len(empty), 0x84)
        got, bad, log = self.scan(self.file('sound/soundbanks/nx/a.pack', archive([('sample', 'a.wem', glslc(vs(1)))])[0]), self.file('base/empty.resources', empty))
        self.assertEqual((got, bad, log, self.jobs, self.rest), ({}, [], '', [], []))

    def test_an_entry_that_is_not_what_the_index_says(self):
        got, bad, _ = self.scan(self.file(REL, archive([('renderProgResource', 'a', PACKED, b'\x8c\x06' + PACKED)])[0]))
        self.assertEqual((got, len(bad)), ({}, 1))
        self.assertIn('not a Kraken block', bad[0])

    def test_damaged_id_tech_6_headers(self):
        good, at, where = archive(MEMBERS)
        value = lambda field: struct.unpack_from('<Q', good, at[field])[0]
        neither, no_name = "neither id Tech 6's nor id Tech 7's", 'has no type or no name'
        def with_u64(off, n): return good[:off] + struct.pack('<Q', n) + good[off + 8:]
        for what, data, why in (
                ('cut in its string table', good[:value('names') + 9], neither),
                ('more entries than fit', good[:at['files']] + struct.pack('<I', 1 << 28) + good[at['files'] + 4:], neither),
                ('more string indices than fit', good[:at['indices']] + struct.pack('<I', 1 << 28) + good[at['indices'] + 4:], neither),
                ('a file table inside the header', with_u64(at['table'], 0x70), neither),
                ('a string table that ends before it starts', with_u64(at['end'], value('names') - 8), neither),
                ('a string table that ends after the file', with_u64(at['end'], len(good) + 8), neither),
                ('data before the tables end', with_u64(at['data'], value('ids')), neither),
                ('more strings than fit', with_u64(value('names'), 1 << 40), 'no room for 1099511627776 offsets'),
                ('a string outside the table', with_u64(value('names') + 8, 1 << 40), 'string 0 does not end inside'),
                ('an entry without a type and a name', with_u64(value('table') + 0x20, 1 << 40), 'entry 0 ' + no_name),
                ('a type that is no string', with_u64(value('ids') + 8 + 8, 1 << 40), 'entry 0 ' + no_name),
                ('a program without a name', with_u64(value('ids') + 8 + 8 * 4, 1 << 40), 'entry 1 ' + no_name),
                ('a program past the end', good[:where['ssao/blur'] + 8], 'ssao/blur extends past end')):
            with self.subTest(what): self.refused(data, why)

    def test_id_tech_7_is_never_read_as_id_tech_6(self):
        """An id Tech 7 archive whose file table is not where DOOM Eternal's is would be taken for id Tech 6's: it is refused, whatever it holds"""
        for members in (MEMBERS, MEMBERS[1:2], []):
            for gap in (4, 8, 0x14, 0x100, 0x1000):
                with self.subTest(members=len(members), gap=gap): self.refused(archive(members, tech=7, gap=gap)[0], "neither id Tech 6's nor id Tech 7's")

    def test_it_is_read_by_the_entry(self):
        """Neither the split's plan nor a job copies the archive or reads all of it (a direct NSP or XCI build has it only inside the encrypted file)"""
        data, _, at = archive([('image', 'big', bytes(0x400000)), *MEMBERS])
        f = self.file(REL, data)
        Direct.reads = []
        with mock.patch.object(ss, 'open', lambda path, mode='r', *a, **k: io.BufferedReader(Direct(path)) if 'b' in mode else romfs.open(path, mode, *a, **k)):
            got, bad, _ = self.scan(f)
        self.assertEqual((got, bad), (shaders(lambda name: f'/{REL}#{name}@{at[name]:#x}'), []))
        self.assertLess(sum(Direct.reads), 0x200000)


WORKER = """#!{python}
import struct, sys
r, w = sys.stdin.buffer, sys.stdout.buffer
while h := r.read(16):
    c, n = struct.unpack('<QQ', h); d = r.read(c); ok = d[:2] == {kraken} and c == n + 2
    w.write(struct.pack('<Q', n if ok else 0) + (d[2:] if ok else b'')); w.flush()
"""


class WholeSplit(Files):
    """The program itself, with a stand-in for the decoder process it asks for the Oodle streams (DM_OODLE_HOST)"""
    def split(self, name, targeted):
        out = self.dir / name
        env = {k: v for k, v in os.environ.items() if not k.startswith(('DM_SPLIT_', 'DM_OODLE_', 'DM_UE_', 'PN_REUSE_'))}
        env.update(DM_GAME=GAME, DM_GAMES_DIR=str(self.dir / 'profiles'), J='2', DM_SPLIT_SELECTED='0', DM_OODLE_HOST=str(self.dir / 'worker'), DM_OODLE_MODULES='none')
        if targeted: env['DM_SPLIT_TARGETED'] = '1'
        r = subprocess.run([sys.executable, REPO / 'packer/shader_split.py', self.dir / 'romfs', self.dir / 'main', out / 'pkg', *[out / t for t in TABLES]], capture_output=True, text=True, env=env)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        return out, r.stdout

    def test_full_then_targeted(self):
        data, _, at = archive(MEMBERS)
        self.file(REL, data); self.file('sound/soundbanks/nx/a.pack', archive([('sample', 'a.wem', b'wave')])[0]); self.file('base/notes.txt', b'no shaders')
        (self.dir / 'main').write_bytes(b'NSO0' + bytes(0x3c) + BUILD + bytes(0x100 - 0x50))
        (self.dir / 'worker').write_text(WORKER.format(python=sys.executable, kraken=KRAKEN)); (self.dir / 'worker').chmod(0o755)
        prof = self.dir / 'profiles' / GAME; prof.parent.mkdir(); shutil.copytree(PROFILE, prof)
        full, said = self.split('full', False)
        self.assertNotIn('[RED]', said)
        rows = [ln.split('\t') for ln in (full / 'shader_map.tsv').read_text().splitlines() if not ln.startswith('#')]
        self.assertEqual({(c[4], c[3]) for c in rows if c[0].endswith('.bin')},
                         {(label, key) for label, keys in shaders(lambda name: f'/{REL}#{name}@{at[name]:#x}').items() for key in keys})
        for t in TABLES: shutil.copyfile(full / t, prof / t)   # a kit's tables, made from the same labels
        targeted, said = self.split('targeted', True)
        self.assertIn('targeted split: 1 of 3 RomFS files hold the shaders', said)
        self.assertIn("targeted split: its tables are the profile's, byte for byte", said)
        for t in TABLES: self.assertEqual((full / t).read_bytes(), (targeted / t).read_bytes(), t)


if __name__ == '__main__':
    unittest.main()
