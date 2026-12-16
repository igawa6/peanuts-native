"""Settings mods for Unreal games (dev.peanuts.mods.UeCvarMods, UePak): plain Java, javac/java only, the same pattern as test_mod_store.py. The paks the Java reads are built here (stored
and Zlib-compressed entries, a patch pak over a base pak, as a game's update makes them); the pak the Java writes is read back with dm/gfx/tools/uepak.py, the reader the shader tools use."""
import hashlib
import shutil
import struct
import subprocess
import sys
import tempfile
import unittest
import zlib
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
JAVA = REPO / 'android/app/src/main/java/dev/peanuts/mods'
sys.path.insert(0, str(REPO / 'dm/gfx/tools'))

INI = ('[Switch DeviceProfile]\r\nDeviceType=Switch\r\nBaseProfileName=\r\n+CVars=r.ViewDistanceScale=0.5\r\n+CVars=r.MaxAnisotropy=1\r\n+CVars=r.Shadow.MaxResolution=512\r\n'
       '+CVars=r.Shadow.MaxCSMResolution=512\r\n\r\n[SwitchConsole DeviceProfile]\r\nDeviceType=Switch\r\nBaseProfileName=Switch\r\n+CVars=r.Shadow.MaxResolution=512\r\n'
       '+CVars=r.setres=1920x1080\r\n')
FILE = 'Biomutant/Config/Switch/SwitchDeviceProfiles.ini'
PAKPATH = 'Biomutant/Content/Paks/Biomutant-Switch_99_P.pak'


def fstr(s):
    b = s.encode() + b'\0'
    return struct.pack('<i', len(b)) + b


def make_pak(files, compress=False, block=2048):
    """A version 11 pak as the engine's tools write it (no path hash index): files {path: bytes}; compress: Zlib in blocks of `block` bytes"""
    data, enc, offs = bytearray(), bytearray(), {}
    for path in sorted(files):
        c = files[path]; off = len(data); offs[path] = len(enc)
        if compress:
            blocks = [zlib.compress(c[i:i + block]) for i in range(0, len(c), block)] or [zlib.compress(b'')]
            head = 53 + 4 + 16 * len(blocks)
            starts, cur = [], head
            for b in blocks: starts.append((cur, cur + len(b))); cur += len(b)
            hdr = struct.pack('<qqqI', 0, sum(len(b) for b in blocks), len(c), 2) + hashlib.sha1(c).digest() + struct.pack('<i', len(blocks)) + b''.join(struct.pack('<qq', s, e) for s, e in starts) + b'\0' + struct.pack('<I', block)
            data += hdr + b''.join(blocks)
            bits = (block >> 11) | (len(blocks) << 6) | (2 << 23) | (1 << 29) | (1 << 30) | (1 << 31)
            enc += struct.pack('<III', bits, off, len(c)) + struct.pack('<I', sum(len(b) for b in blocks))
            if len(blocks) > 1: enc += b''.join(struct.pack('<I', len(b)) for b in blocks)
            else: pass   # one block: its size is the compressed size
        else:
            data += struct.pack('<qqqI', 0, len(c), len(c), 0) + hashlib.sha1(c).digest() + b'\0' + struct.pack('<I', 0) + c
            enc += struct.pack('<III', (1 << 29) | (1 << 30) | (1 << 31), off, len(c))
    dirs = {'/': {}}
    for p in sorted(files):
        parts = p.split('/')
        for i in range(1, len(parts)): dirs.setdefault('/'.join(parts[:i]) + '/', {})
        dirs['/'.join(parts[:-1]) + '/' if len(parts) > 1 else '/'][parts[-1]] = offs[p]
    di = struct.pack('<i', len(dirs))
    for dn in sorted(dirs):
        di += fstr(dn) + struct.pack('<i', len(dirs[dn]))
        for fn in sorted(dirs[dn]): di += fstr(fn) + struct.pack('<i', dirs[dn][fn])
    pi = fstr('../../../') + struct.pack('<iQi', len(files), 0, 0) + struct.pack('<i', 1) + struct.pack('<QQ', len(data), len(di)) + hashlib.sha1(di).digest() + struct.pack('<i', len(enc)) + bytes(enc) + struct.pack('<i', 0)
    names = b''.join(n.encode().ljust(32, b'\0') for n in (['Oodle', 'Zlib'] + ['', '', '']))
    foot = b'\0' * 17 + struct.pack('<II', 0x5A6F12E1, 11) + struct.pack('<QQ', len(data) + len(di), len(pi)) + hashlib.sha1(pi).digest() + names
    assert len(foot) == 0xdd
    return bytes(data) + di + pi + foot


@unittest.skipUnless(shutil.which('javac') and shutil.which('java'), 'no JDK')
class UeCvarModsTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory(prefix='ue_cvars_')
        cls.root = Path(cls.tmp.name)
        cls.classes = cls.root / 'classes'; cls.classes.mkdir()
        runner = cls.root / 'UeCvarModsTest.java'
        runner.write_text('''package dev.peanuts.mods;
import java.io.File;
import java.nio.file.Files;
import java.util.*;
public final class UeCvarModsTest {
    public static void main(String[] a) throws Exception {
        switch (a[0]) {
            case "read": {   // read <pak> <path> <out>
                Map<String, byte[]> m = UePak.read(new File(a[1]), Collections.singletonList(a[2]));
                if (!m.containsKey(a[2])) { System.out.println("absent"); return; }
                Files.write(new File(a[3]).toPath(), m.get(a[2])); System.out.println("ok " + m.get(a[2]).length); return; }
            case "build": {   // build <out> <path> <in>
                Map<String, byte[]> m = new HashMap<>(); m.put(a[2], Files.readAllBytes(new File(a[3]).toPath()));
                Files.write(new File(a[1]).toPath(), UePak.build(m)); System.out.println("ok"); return; }
            case "stage": {   // stage <filesDir> <title> <modsRoot> <romfs>
                List<String> notes = new ArrayList<>();
                File out = UeCvarMods.stage(new File(a[1]), a[2], ModStore.list(new File(a[3]), a[2]), new File(a[4]), notes);
                for (String n : notes) System.out.println("note " + n);
                System.out.println("root " + (out == null ? "none" : out.getPath())); return; }
            case "merge": {   // merge <ini file> name=value...
                Map<String, String> c = new LinkedHashMap<>();
                for (int i = 2; i < a.length; i++) { int e = a[i].indexOf('='); c.put(a[i].substring(0, e), a[i].substring(e + 1)); }
                UeCvarMods.Merged m = UeCvarMods.merge(new String(Files.readAllBytes(new File(a[1]).toPath()), "UTF-8"), c);
                Files.write(new File(a[1] + ".out").toPath(), m.text.getBytes("UTF-8"));
                System.out.println("replaced " + m.replaced + " added " + m.added + " notFound " + m.notFound); return; }
            default: throw new IllegalArgumentException(a[0]);
        }
    }
}
''')
        subprocess.run(['javac', '-d', str(cls.classes), str(JAVA / 'ModStore.java'), str(JAVA / 'UePak.java'), str(JAVA / 'UeCvarMods.java'), str(runner)], check=True)

    @classmethod
    def tearDownClass(cls): cls.tmp.cleanup()

    def run_java(self, *args):
        r = subprocess.run(['java', '-cp', str(self.classes), 'dev.peanuts.mods.UeCvarModsTest', *map(str, args)], capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stderr)
        return r.stdout

    def mod(self, mods, name, text, enabled=True, order=0):
        d = mods / name; d.mkdir(parents=True)
        (d / 'mod.json').write_text('{"name":"%s","version":"1","enabled":%s,"order":%d,"kind":"files"}' % (name, 'true' if enabled else 'false', order))
        (d / 'ue_cvars.txt').write_text(text)

    def test_java_reads_stored_and_zlib_entries(self):
        big = (INI * 400).encode()   # several 2 KiB blocks
        for compress in (False, True):
            pak = self.root / f'read_{compress}.pak'
            pak.write_bytes(make_pak({FILE: INI.encode(), 'Engine/Config/Big.ini': big, 'Root.txt': b'root'}, compress=compress))
            for path, want in ((FILE, INI.encode()), ('Engine/Config/Big.ini', big), ('Root.txt', b'root')):
                out = self.root / 'out.bin'
                self.assertTrue(self.run_java('read', pak, path, out).startswith('ok'), (compress, path))
                self.assertEqual(out.read_bytes(), want, (compress, path))
            self.assertEqual(self.run_java('read', pak, 'Not/There.ini', self.root / 'x').strip(), 'absent')

    def test_what_java_writes_the_shader_tools_reader_reads(self):
        try:
            import uepak
        except Exception as e:   # the reader needs a newer Python or a module this one lacks
            self.skipTest(f'dm/gfx/tools/uepak.py does not import here: {e}')
        src = self.root / 'ini.bin'; src.write_bytes(INI.encode())
        pak = self.root / 'java.pak'
        self.run_java('build', pak, FILE, src)
        p = uepak.Pak(str(pak))
        self.assertEqual((p.version, p.mount, p.count), (11, '../../../', 1))
        self.assertEqual(p.read(FILE), INI.encode())
        self.assertEqual(list(p.files), [FILE])

    def test_merge_sets_every_line_adds_missing_and_keeps_line_ends(self):
        f = self.root / 'merge.ini'; f.write_bytes(INI.encode())
        out = self.run_java('merge', f, 'r.maxanisotropy=16', 'r.Shadow.MaxResolution=1024', 'r.New.Cvar=3')
        self.assertEqual(out.strip(), 'replaced 3 added 1 notFound []')
        got = Path(str(f) + '.out').read_bytes().decode()
        self.assertEqual(got.count('r.MaxAnisotropy=16'), 1)
        self.assertEqual(got.count('r.Shadow.MaxResolution=1024'), 2, 'the base profile and the console profile')
        self.assertIn('r.Shadow.MaxCSMResolution=512', got)
        i = got.index('+CVars=r.New.Cvar=3'); self.assertLess(i, got.index('[SwitchConsole DeviceProfile]'), 'added to the first profile')
        self.assertNotIn('\n+', got.replace('\r\n+', ''), 'every line end is still CR LF')

    def test_stage_merges_mods_in_priority_order_over_the_games_effective_file(self):
        try:
            import uepak
        except Exception as e:
            self.skipTest(f'dm/gfx/tools/uepak.py does not import here: {e}')
        romfs = self.root / 'romfs'; paks = romfs / 'Biomutant/Content/Paks'; paks.mkdir(parents=True)
        patched = INI.replace('r.ViewDistanceScale=0.5', 'r.ViewDistanceScale=0.75')   # the update's pak changes the file: its copy is the one to start from
        (paks / 'Biomutant-Switch.pak').write_bytes(make_pak({FILE: INI.encode(), 'Biomutant/Config/Other.ini': b'x'}))
        (paks / 'Biomutant-Switch_0_P.pak').write_bytes(make_pak({FILE: patched.encode()}, compress=True))
        mods = self.root / 'mods'
        head = f'pak {PAKPATH}\nfile {FILE}\n'
        self.mod(mods, 'AF High', head + '# anisotropy\nr.MaxAnisotropy=16\n', order=0)
        self.mod(mods, 'Shadows Medium', head + 'r.Shadow.MaxResolution=1024\nr.Shadow.MaxCSMResolution=1024\n', order=1)
        self.mod(mods, 'AF Low', head + 'r.MaxAnisotropy=4\n', order=2)   # the same cvar as AF High, lower priority: it loses
        self.mod(mods, 'Off', head + 'r.ViewDistanceScale=2\n', enabled=False, order=3)
        out = self.run_java('stage', self.root / 'files', 'title0', mods, romfs)
        root = [l for l in out.splitlines() if l.startswith('root ')][0][5:]
        self.assertNotEqual(root, 'none', out)
        pak = Path(root) / PAKPATH
        self.assertTrue(pak.is_file(), out)
        got = uepak.Pak(str(pak)).read(FILE).decode()
        self.assertIn('r.MaxAnisotropy=16', got); self.assertNotIn('r.MaxAnisotropy=4', got); self.assertNotIn('MaxAnisotropy=1\r\n', got)
        self.assertEqual(got.count('r.Shadow.MaxResolution=1024'), 2); self.assertIn('r.Shadow.MaxCSMResolution=1024', got)
        self.assertIn('r.ViewDistanceScale=0.75', got, 'the patch pak\'s copy of the file, not the base pak\'s, and a disabled mod changes nothing')
        self.assertIn('ue cvars: ' + FILE + ' read from Biomutant-Switch_0_P.pak', out)
        # no enabled settings mod: nothing is staged, and what an earlier start staged is gone
        for d in mods.iterdir(): (d / 'mod.json').write_text(((d / 'mod.json').read_text()).replace('true', 'false'))
        out = self.run_java('stage', self.root / 'files', 'title0', mods, romfs)
        self.assertIn('root none', out); self.assertFalse(pak.exists())

    def test_a_pak_the_reader_cannot_use_is_a_note_and_the_other_paks_still_apply(self):
        romfs = self.root / 'romfs2'; paks = romfs / 'Biomutant/Content/Paks'; paks.mkdir(parents=True)
        (paks / 'Biomutant-Switch.pak').write_bytes(make_pak({FILE: INI.encode()}))
        (paks / 'Biomutant-Switch_0_P.pak').write_bytes(b'not a pak at all, long enough to hold a footer ' * 10)
        mods = self.root / 'mods2'
        self.mod(mods, 'AF', f'pak {PAKPATH}\nfile {FILE}\nr.MaxAnisotropy=8\n')
        out = self.run_java('stage', self.root / 'files2', 'title1', mods, romfs)
        self.assertIn('Biomutant-Switch_0_P.pak not read', out)
        self.assertNotIn('root none', out)


    def test_a_byte_order_mark_keeps_the_first_profile_header(self):
        f = self.root / 'bom.ini'; f.write_bytes(('\ufeff' + INI).encode())
        self.assertEqual(self.run_java('merge', f, 'r.New.Cvar=3').strip(), 'replaced 0 added 1 notFound []')
        got = Path(str(f) + '.out').read_bytes().decode()
        self.assertTrue(got.startswith('\ufeff['), 'the mark stays in front of the first header')
        self.assertLess(got.index('+CVars=r.New.Cvar=3'), got.index('[SwitchConsole DeviceProfile]'), 'added to the first profile, not the next')

    def test_patch_paks_load_by_their_number(self):
        romfs = self.root / 'romfs3'; paks = romfs / 'Biomutant/Content/Paks'; paks.mkdir(parents=True)
        (paks / 'Biomutant-Switch.pak').write_bytes(make_pak({FILE: INI.encode()}))
        (paks / 'Biomutant-Switch_9_P.pak').write_bytes(make_pak({FILE: INI.encode()}))
        (paks / 'Biomutant-Switch_10_P.pak').write_bytes(make_pak({FILE: INI.encode()}))
        mods = self.root / 'mods3'
        self.mod(mods, 'AF', f'pak {PAKPATH}\nfile {FILE}\nr.MaxAnisotropy=8\n')
        out = self.run_java('stage', self.root / 'files3', 'title3', mods, romfs)
        self.assertIn('read from Biomutant-Switch_10_P.pak', out, '_10_P loads after _9_P')

    def test_a_mod_that_sets_nothing_or_names_the_games_pak_writes_nothing(self):
        romfs = self.root / 'romfs4'; paks = romfs / 'Biomutant/Content/Paks'; paks.mkdir(parents=True)
        (paks / 'Biomutant-Switch.pak').write_bytes(make_pak({FILE: 'no profile here\n'.encode()}))
        mods = self.root / 'mods4'
        self.mod(mods, 'AF', f'pak {PAKPATH}\nfile {FILE}\nr.MaxAnisotropy=8\n')
        out = self.run_java('stage', self.root / 'files4', 'title4', mods, romfs)
        self.assertIn("nothing set, so the game's own file stays", out)
        self.assertIn('root none', out)
        romfs5 = self.root / 'romfs5'; paks = romfs5 / 'Biomutant/Content/Paks'; paks.mkdir(parents=True)
        (paks / 'Biomutant-Switch.pak').write_bytes(make_pak({FILE: INI.encode()}))
        (paks / 'Biomutant-Switch_99_P.pak').write_bytes(make_pak({FILE: INI.encode()}))   # the game's own pak of the mod's name
        out = self.run_java('stage', self.root / 'files5', 'title5', mods, romfs5)
        self.assertIn('is a pak the game has', out)
        self.assertIn('root none', out)

if __name__ == '__main__':
    unittest.main()
