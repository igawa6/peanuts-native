"""The crash report's "[dm] bt names:" line (engine/host/crash_names.h, printed by crash.c after its backtrace) and what the log digest keeps of it. The report used to name the game's and the
SDK's code only as module+offset, so a stop inside the SDK (#1544, #2108) did not say which SDK function it was. The code is compiled here as the host has it: the header, dm.h's module and
symbol types, loader.c's module_of and crash.c's walk over the frames, on modules made up in memory. No game files needed."""
import re
import shutil
import struct
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'packer'))
import log_digest as L   # noqa: E402

HOST = ROOT / 'engine/host'
FUNC, OBJECT, NOTYPE = 2, 1, 0
SIZE, SYMS, CHUNK, MAX, LONGEST = 0x8000, 0x4000, 128, 12, 240   # a module's image, its symbol table's place; crash_names.h's sizes
HARNESS = r'''
#include <stdio.h>
#include <stdint.h>
#include <stdlib.h>
#include <string.h>
%s
static module_t g_mod[4]; static int g_nmod;
%s
static uint64_t g_ok[8][2], g_bad[2]; static int g_nok, g_reads;   // the memory there is (the modules, the frames), the part of it that cannot be read; reads made
static int plat_mem_read(uint64_t a, void *out, size_t n) {
    g_reads++;
    if (a < g_bad[1] && a + n > g_bad[0]) return -1;
    for (int i = 0; i < g_nok; i++) if (a >= g_ok[i][0] && a + n <= g_ok[i][1]) { memcpy(out, (void *)(uintptr_t)a, n); return 0; }
    return -1;
}
#include "crash_names.h"
static void off(const char *tag, uint64_t a) { module_t *m = module_of((void *)(uintptr_t)a); (void)tag; if (m) fprintf(stderr, " %%s+%%#llx", m->name, (unsigned long long)(a - (uint64_t)(uintptr_t)m->base)); else fprintf(stderr, " %%#llx", (unsigned long long)a); }
%s
static uint64_t num(const char *s) { return strtoull(s, 0, 0); }
static uint64_t address(char *s) {   // <module>:<offset>, or a plain number
    char *c = strchr(s, ':'); if (!c) return num(s);
    for (int i = 0; i < g_nmod; i++) if (!strncmp(g_mod[i].name, s, (size_t)(c - s)) && !g_mod[i].name[c - s]) return (uint64_t)(uintptr_t)g_mod[i].base + (uint64_t)strtoll(c + 1, 0, 0);
    abort();
}
int main(int n, char **a) {
    int i = 1; static uint64_t frame[64][2];
    for (; i < n && !strcmp(a[i], "-m"); i += 7) {   // name, image file, symbol table, string table, symbols, patch area before the base
        module_t *m = &g_mod[g_nmod++]; size_t lead = num(a[i + 6]); static char buf[1 << 20]; FILE *f = fopen(a[i + 2], "rb"); size_t len = fread(buf, 1, sizeof buf, f); fclose(f);
        uint8_t *p = calloc(1, lead + len); memcpy(p + lead, buf, len);
        snprintf(m->name, sizeof m->name, "%%s", a[i + 1]); m->base = p + lead; m->size = len; m->patch_off = -(int64_t)lead; m->patch_len = lead;
        m->symtab = (const Elf64_Sym *)(m->base + num(a[i + 3])); m->strtab = (const char *)(m->base + num(a[i + 4])); m->nsym = (unsigned)num(a[i + 5]);
        g_ok[g_nok][0] = (uint64_t)(uintptr_t)m->base; g_ok[g_nok++][1] = (uint64_t)(uintptr_t)m->base + len;
    }
    if (i < n && !strcmp(a[i], "-bad")) { g_bad[0] = address(a[i + 1]); g_bad[1] = g_bad[0] + num(a[i + 2]); i += 3; }
    g_ok[g_nok][0] = (uint64_t)(uintptr_t)frame; g_ok[g_nok++][1] = (uint64_t)(uintptr_t)(frame + 64);
    uint64_t pc = address(a[i]), lr = address(a[i + 1]); int k = 0;
    for (i += 2; i < n; i++, k++) { frame[k][0] = i + 1 < n ? (uint64_t)(uintptr_t)frame[k + 1] : 0; frame[k][1] = address(a[i]); }
    uint64_t fp = k ? (uint64_t)(uintptr_t)frame[0] : 0;
    dm_backtrace(fp); g_reads = 0; bt_names(pc, lr, fp); printf("%%d\n", g_reads);
    return 0;
}
'''


def cut(path, start, end):
    s = path.read_text(encoding='utf-8'); i = s.index(start)
    return s[i:s.index(end, i) + len(end)]


class Module:
    """An image with a symbol table and its string table behind it, as an NSO has them. syms: (name, offset, size[, type[, section]])"""
    def __init__(self, name, syms, size=SIZE, lead=0):
        self.name, self.lead, self.n = name, lead, len(syms) + 1
        tab, strs = bytes(24), b'\0'
        for nm, value, length, *rest in syms:
            kind, shndx = rest[0] if rest else FUNC, rest[1] if len(rest) > 1 else 1
            tab += struct.pack('<IBBHQQ', len(strs) if isinstance(nm, (str, bytes)) else nm, 0x10 | kind, 0, shndx, value, length)
            if not isinstance(nm, int): strs += (nm.encode() if isinstance(nm, str) else nm) + b'\0'
        self.strs = SYMS + len(tab)
        self.image = (bytes(SYMS) + tab + strs).ljust(size, b'\0')


@unittest.skipUnless(shutil.which('cc'), 'no C compiler')
class CrashNames(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp = tempfile.TemporaryDirectory(prefix='crash-names-')
        cls.dir = Path(cls.temp.name)
        types = '\n'.join((cut(HOST / 'dm.h', 'typedef struct { uint32_t st_name;', 'Elf64_Sym;'), cut(HOST / 'dm.h', 'typedef struct { int64_t d_tag;', 'Elf64_Dyn;'),
                           cut(HOST / 'dm.h', 'typedef struct {\n    char name[16];\n    uint8_t *base;', '} module_t;')))
        walk = cut(HOST / 'crash.c', '#define BT_MAX', '\nstatic void bt_names(') + cut(HOST / 'crash.c', '\nstatic void bt_names(', '\n}\n')[len('\nstatic void bt_names('):]
        c, cls.exe = cls.dir / 'names.c', cls.dir / 'names'
        c.write_text(HARNESS % (types, cut(HOST / 'loader.c', 'module_t *module_of(const void *p) {', '\n}\n'), walk), encoding='utf-8')
        subprocess.run(['cc', '-std=gnu11', '-O1', '-Wall', '-Wextra', '-Werror', '-I', str(HOST), str(c), '-o', str(cls.exe)], check=True)

    @classmethod
    def tearDownClass(cls):
        cls.temp.cleanup()

    def report(self, mods, pc, lr, *frames, bad=None):
        """(the names line's entries, the bt: line, the reads of the names line) for a crash at pc with these return addresses"""
        args = []
        for m in mods:
            p = self.dir / m.name; p.write_bytes(m.image)
            args += ['-m', m.name, str(p), str(SYMS), str(m.strs), str(m.n), str(m.lead)]
        if bad: args += ['-bad', bad[0], str(bad[1])]
        r = subprocess.run([str(self.exe), *args, *map(str, (pc, lr, *frames))], capture_output=True, text=True, check=True)
        lines = r.stderr.splitlines()
        self.assertTrue(lines[0].startswith('[dm] bt:') and len(lines) < 3, lines)
        if len(lines) == 2: self.assertTrue(lines[1].startswith('[dm] bt names: '), lines)
        return lines[1][len('[dm] bt names: '):].split(' ') if len(lines) == 2 else [], lines[0], int(r.stdout)

    def one(self, mods, pc, **kw): return self.report(mods, pc, 0, **kw)[0]

    def test_where_a_function_starts_and_ends(self):
        m = [Module('sdk', [('_ZN2nn1a1fEv', 0x100, 0x40), ('data', 0x180, 0x40, OBJECT), ('label', 0x1c0, 0, FUNC), ('elsewhere', 0x200, 0x40, FUNC, 0), ('asm', 0x240, 0x40, NOTYPE), ('g', 0x300, 0x20)])]
        for off, want in ((0x100, '_ZN2nn1a1fEv+0'), (0x104, '_ZN2nn1a1fEv+0x4'), (0x13f, '_ZN2nn1a1fEv+0x3f'), (0x140, None), (0xfc, None), (0x160, None),   # start, inside, last byte, behind it, before, between
                          (0x180, None), (0x1c0, None), (0x1c4, None), (0x210, None), (0x250, None),   # an object, a size of 0, an undefined symbol, one of no type
                          (0x2ff, None), (0x300, 'g+0'), (0x31f, 'g+0x1f'), (0x320, None)):
            with self.subTest(hex(off)): self.assertEqual(self.one(m, f'sdk:{off:#x}'), [f'sdk+{off:#x}={want}'] if want else [])

    def test_a_return_address_belongs_to_its_call(self):
        """An abort never returns, so the call is often its function's last instruction, and the return address is the next function's first"""
        m = [Module('sdk', [('caller', 0x100, 0x40), ('next', 0x140, 0x40)])]
        self.assertEqual(self.report(m, 0, 'sdk:0x140', 'sdk:0x180')[0], ['sdk+0x140=caller+0x40', 'sdk+0x180=next+0x40'])
        self.assertEqual(self.report(m, 'sdk:0x140', 0)[0], ['sdk+0x140=next+0'])
        self.assertEqual(self.report(m, 0, 0, 'sdk:0x100', 'sdk:0', 'sdk:0x104')[0], ['sdk+0x104=caller+0x4'])   # no call lies in front of 0x100 or 0

    def test_the_report(self):
        """pc, lr and the frames, in that order, of each module; what lies in no function has only its place in bt:, whose text stays as it was"""
        main, sdk = Module('main', [('_Znwm', 0x500, 0x10)]), Module('sdk', [('_ZN2nn4diag6detail10VAbortImplEv', 0x100, 0x80), ('_ZN2nn2os9LockMutexEv', 0x180, 0x80)])
        names, bt, _ = self.report([main, sdk], 0x7a00001234, 'sdk:0x110', 'sdk:0x110', 'sdk:0x1a0', 'main:0x300', 'main:0x508', 0x55)
        self.assertEqual(names, ['sdk+0x110=_ZN2nn4diag6detail10VAbortImplEv+0x10', 'sdk+0x1a0=_ZN2nn2os9LockMutexEv+0x20', 'main+0x508=_Znwm+0x8'])   # lr is the first frame too: once
        self.assertEqual(bt, '[dm] bt: sdk+0x110 sdk+0x1a0 main+0x300 main+0x508 0x55')
        self.assertEqual(self.report([main], 'main:0x300', 'main:0x304', 'main:0x308')[0::2], ([], self.report([main], 'main:0x300', 0)[2] + 1))   # a game without exports there: no line
        self.assertEqual(self.report([main, sdk], 0, 0)[1:], ('[dm] bt:', 0))

    def test_names_that_share_a_place(self):
        m = [Module('sdk', [('all', 0, 0x3000), ('first', 0x100, 0x40), ('second', 0x100, 0x40), ('inner', 0x120, 0x10)])]
        self.assertEqual([self.one(m, f'sdk:{o:#x}')[0].split('=')[1] for o in (0x110, 0x124, 0x138, 0x200)], ['first+0x10', 'inner+0x4', 'first+0x38', 'all+0x200'])

    def test_one_pass_for_all_addresses(self):
        """Every symbol is found on both sides of the pieces the table is read in, and 34 addresses cost no more reads of the table than one"""
        n = 3 * CHUNK + 5
        m = [Module('sdk', [(f'f{i}', i * 16, 16) for i in range(n)])]
        for i in (0, CHUNK - 2, CHUNK - 1, CHUNK, 2 * CHUNK, n - 1): self.assertEqual(self.one(m, f'sdk:{i * 16 + 4:#x}'), [f'sdk+{i * 16 + 4:#x}=f{i}+0x4'])
        passes = -(-m[0].n // CHUNK)
        self.assertLessEqual(self.report(m, 'sdk:0x4', 0)[2], passes + 2)   # the name's own bytes: 2 pieces at most
        names, _, reads = self.report(m, 'sdk:0x4', 'sdk:0x18', *(f'sdk:{i * 16 + 8:#x}' for i in range(2, 34)))
        self.assertEqual([x.split('=')[1] for x in names], ['f0+0x4'] + [f'f{i}+0x8' for i in range(1, MAX)])
        self.assertLessEqual(reads, passes + 33 + 2 * MAX)

    def test_a_damaged_table_ends_nothing(self):
        ok, far = ('ok', 0x100, 0x40), 0x7fffffff
        for name, syms, pc in (('a name outside the module', [(far, 0x200, 0x40), ok], 0x210), ('bytes that are no name', [(b'\x01\xff', 0x200, 0x40), ok], 0x210), ('an empty name', [('', 0x200, 0x40), ok], 0x210),
                               ('a name with a space', [('a b', 0x200, 0x40), ok], 0x210), ('a size past the end', [('f', 0x200, (1 << 64) - 0x100), ok], 0x210), ('a place past the end', [('f', 1 << 40, 0x40), ok], 0x210)):
            with self.subTest(name):
                self.assertEqual(self.one([Module('sdk', syms)], f'sdk:{pc:#x}'), [])
                self.assertEqual(self.report([Module('sdk', syms)], f'sdk:{pc:#x}', 0, 'sdk:0x120')[0], ['sdk+0x120=ok+0x20'])
        many = [Module('sdk', [(f'f{i}', i * 16, 16) for i in range(3 * CHUNK)])]
        self.assertEqual(self.report(many, 'sdk:0x4', 0, f'sdk:{CHUNK * 16 + 8:#x}', f'sdk:{(3 * CHUNK - 1) * 16 + 8:#x}', bad=(f'sdk:{SYMS + CHUNK * 24:#x}', 8))[0],
                         ['sdk+0x4=f0+0x4', f'sdk+{(3 * CHUNK - 1) * 16 + 8:#x}=f{3 * CHUNK - 1}+0x8'])   # a piece of the table that cannot be read: the rest still names
        self.assertEqual(self.one(many, 'sdk:0x4', bad=(f'sdk:{many[0].strs:#x}', 0x1000)), [])   # nor the names
        many[0].n = 1 << 30
        self.assertEqual(self.report(many, 'sdk:0x4', 0)[0::2], ([], 0))   # a count the module cannot hold

    def test_a_long_name_is_cut(self):
        for n in (1, 63, 64, 65, LONGEST, LONGEST + 1, 3000):
            m = Module('sdk', [('n' * n, 0x100, 0x40)])
            self.assertEqual(self.one([m], 'sdk:0x100'), [f'sdk+0x100={"n" * min(n, LONGEST)}{"..." if n > LONGEST else ""}+0'])
        m.image = m.image[:SYMS + m.n * 24 + 60]   # the module ends inside the name
        self.assertEqual(self.one([m], 'sdk:0x100'), [])

    def test_the_patch_area_has_no_names(self):
        m = [Module('main', [('f', 0, 0x4000)], lead=0x4000)]
        self.assertEqual(self.report(m, 'main:-0x3000', 'main:-0x4', 'main:0', 'main:0x4')[0], ['main+0x4=f+0x4'])

    def test_the_line_follows_the_backtrace(self):
        src = (HOST / 'crash.c').read_text(encoding='utf-8')
        self.assertRegex(src[src.index('static void on_crash('):], r'\n    dm_backtrace\(PLAT_UC_FP\(uc\)\);\n    bt_names\(PLAT_UC_PC\(uc\), PLAT_UC_LR\(uc\), PLAT_UC_FP\(uc\)\);\n')

    def test_the_digest_keeps_it(self):
        """The line as the host prints it, in the digest's crash section under bt:; the crash itself reads as without it"""
        sdk = Module('sdk', [('_ZN2nn4diag6detail10VAbortImplEv', 0x9ac00, 0x80), ('_ZN2nn3fooEv', 0x9ad00, 0x80)], size=0xa0000)
        names = self.report([sdk], 0x7a00001234, 0x7a00001238, 0x7a00001240, 'sdk:0x9ac64', 'sdk:0x9ad54')[0]
        crash = ['[dm] CRASH sig=6 addr=0x27ab00004056 pc=abort+0xa8 lr=abort+0x7c sp=0x6ef28f2ee0', 'x0=0 x1=0x4095', '[dm] bt: 0x7a00001240 sdk+0x9ac64 sdk+0x9ad54', '[dm] bt names: ' + ' '.join(names),
                 '[dm] fp=0x6ef28f2f80  0x100 bytes below sp:', '[dm] stack scan sp=0x6ef28f2ee0: [+248]sdk+0x9ac64']
        out = []
        for lines in (crash, crash[:3] + ['[dm] another line'] + crash[4:]):
            d = L.Digest(L.load_rules(), [])
            for x in lines: d.feed(x)
            out.append(L.render(d.result('x.log', 1, {})).split('\n-- tail')[0].split('\n'))
        new = [x for x in out[0] if x not in out[1]]
        self.assertEqual(new, ['  names: sdk+0x9ac64=_ZN2nn4diag6detail10VAbortImplEv+0x64 sdk+0x9ad54=_ZN2nn3fooEv+0x54'])
        self.assertEqual(out[0].index(new[0]), out[0].index('  bt: 0x7a00001240 sdk+0x9ac64 sdk+0x9ad54') + 1)
        self.assertEqual([x for x in out[0] if x != new[0]], out[1])
        self.assertFalse([r['id'] for r in L.load_rules() if re.search(r['regex'], crash[3])])   # no rule of the digest takes a function's name for something else


if __name__ == '__main__':
    unittest.main()
