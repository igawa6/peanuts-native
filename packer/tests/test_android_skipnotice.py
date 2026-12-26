"""The launcher's notice for skipped work (app/README.md, In-game notices; SkipNotice.java with app/src/jvmtest's SkipNoticeJvmTest): the host's status
"<percent> <causes>", the notice text with the driver in use, the cause a draw without a shader is counted under, and the host side's wiring (switch documented, status
exported to the launcher). The JVM part is skipped without a JDK."""
import re
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
SRC = REPO / 'app/src/main/java/dev/peanuts/app/SkipNotice.java'
TEST = REPO / 'app/src/jvmtest/java/dev/peanuts/app/SkipNoticeJvmTest.java'


class Wiring(unittest.TestCase):
    def test_switch_and_status_are_wired(self):
        self.assertIn('DM_VK_SKIP_WARN\t', (REPO / 'peanuts-docs/reference/env_switches.tsv').read_text(encoding='utf-8'))
        self.assertIn('nxhost_skip_status', (REPO / 'engine/gfx/vk_android/vka_exec.c').read_text(encoding='utf-8'))
        self.assertIn('Native_skipStatus', (REPO / 'app/src/main/cpp/nxlaunch.c').read_text(encoding='utf-8'))
        self.assertIn('native String skipStatus', (REPO / 'app/src/main/java/dev/peanuts/app/Native.java').read_text(encoding='utf-8'))


HOST = r'''
#include <pthread.h>
#include <stdatomic.h>
#include <sys/stat.h>
#include <stdlib.h>
#include "engine/gfx/vk_android/vka_skipwarn.h"
#define VKA_NSTAGE 8
#define VRED(...) ((void)0)
typedef struct { uint64_t serial; uint32_t magic, nstage; struct { const void *data, *control; } sd[6]; } prog_t;
typedef struct { int stage; } dmsh_vk_entry;
typedef struct { int x; } vka_shlib;
typedef struct { uint64_t key; } vka_shader;
typedef struct { vka_shader *sh[VKA_NSTAGE]; unsigned bad; } vka_progsh;
typedef struct { vka_progsh ps; } prent;
static pthread_mutex_t g_mu = PTHREAD_MUTEX_INITIALIZER;
static vka_shader made;
// a program's magic is what is wrong with it
enum { FINE = 1, NO_PROGRAM, NO_DATA, NOT_IN_LIBRARY, STAGE_UNKNOWN, REFUSED };
static uint32_t now;
static prent *pr_find(uint64_t s) { (void)s; return NULL; }
static int nvn_prog_is_program(const prog_t *p) { now = p->magic; return now != NO_PROGRAM; }
static int lib_load(void) { return 1; }
static int prog_key(const prog_t *p, unsigned i, uint8_t md[8]) { (void)i; memset(md, 0, 8); return p->magic != NO_DATA; }
static uint64_t vka_shlib_key(const uint8_t *md) { return md[0]; }
static const dmsh_vk_entry *lib_find(uint64_t key, const vka_shlib **L) { static const dmsh_vk_entry e; (void)key; *L = NULL; return now == NOT_IN_LIBRARY ? NULL : &e; }
static int vka_nvn_stage(int s) { return now == STAGE_UNKNOWN ? -1 : s; }
static vka_shader *vka_shader_make(const vka_shlib *L, uint64_t key) { (void)L; (void)key; return now == REFUSED ? NULL : &made; }
static void vka_prog_put(uint64_t s, const vka_progsh *ps) { (void)s; (void)ps; }
static void nvn_ctl_lens(const void *c, uint32_t *a, uint32_t *b) { (void)c; *a = *b = 0; }
static int mem_read(const void *s, void *d, size_t n) { (void)s; (void)d; (void)n; return 0; }
'''

HOST_MAIN = r'''
int main(void) {
    for (uint32_t why = FINE; why <= REFUSED; why++) {
        const prog_t p = {why, why, 1, {{0}}}; vka_shader *s; unsigned bad = 0;
        if (!resolve(&p, 0, &s, &bad)) return 1;
        vka_progsh ps; prog_ps(&p, &ps);
        printf("%s|%d|%d\n", bad ? vks_name[bad_cause(bad)] : "drawn", s != NULL, !(ps.bad & VKA_BAD_MISSING));   // the last: BindProgram knows the program's stages (vka_dstate.c)
    }
    return 0;
}
'''


@unittest.skipUnless(shutil.which('cc'), 'no C compiler')
class Cause(unittest.TestCase):
    def test_why_a_draw_has_no_shader(self):
        """The host's own lookup (vka_shader.c vka_prog_shaders, vka_draw.c resolve) with each thing that can be wrong with a program"""
        vk = REPO / 'engine/gfx/vk_android'
        read = lambda n: (vk / n).read_text(encoding='utf-8')
        cut = lambda s, a, b: s[s.index(a):s.index(b, s.index(a))]
        code = HOST + '\n'.join(re.findall(r'^#define VKA_BAD_\w+ .*$', read('vka.h'), re.M)) + '\n' \
            + 'static const char *stage_name(int s) { (void)s; return ""; }\n' \
            + cut(read('vka_shader.c'), 'int vka_prog_shaders(', "// A task / mesh shader's base words") \
            + cut(read('vka_draw.c'), 'static struct { uint64_t serial; vka_progsh ps; } g_pm[64];', '// Vertex input:') + HOST_MAIN
        with tempfile.TemporaryDirectory(prefix='skipcause_') as tmp:
            c, exe = Path(tmp) / 'cause.c', Path(tmp) / 'cause'
            c.write_text(code, encoding='utf-8')
            r = subprocess.run(['cc', '-std=gnu11', '-I', str(REPO), str(c), '-o', str(exe), '-lpthread'], capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stderr)
            out = subprocess.run([str(exe)], capture_output=True, text=True, check=True).stdout.splitlines()
        self.assertEqual(out, ['drawn|1|1',
                               'shaders unreadable|0|0',    # the draw names memory that holds no program
                               'shaders unreadable|0|0',    # a stage has no shader data
                               'shaders missing|0|0',       # the build's library does not have it
                               'shaders unreadable|0|0',    # of a stage the host does not know
                               'shaders refused|0|1'])      # the driver's fault


@unittest.skipUnless(shutil.which('javac') and shutil.which('java'), 'no JDK')
class Notice(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = Path(tempfile.mkdtemp(prefix='skipnotice_'))
        subprocess.run(['javac', '-Xlint:all', '-Werror', '-encoding', 'UTF-8', '-d', str(cls.tmp / 'classes'), str(SRC), str(TEST)], check=True, capture_output=True, text=True)

    @classmethod
    def tearDownClass(cls): shutil.rmtree(cls.tmp, ignore_errors=True)

    def java(self, *a):
        r = subprocess.run(['java', '-Dstdout.encoding=UTF-8', '-cp', str(self.tmp / 'classes'), 'dev.peanuts.app.SkipNoticeJvmTest', *map(str, a)],
                           capture_output=True, text=True, encoding='utf-8')
        self.assertEqual(r.returncode, 0, r.stderr)
        return r.stdout.rstrip('\n').split(' ', 1)[1] if ' ' in r.stdout else ''

    def test_status(self):
        s = '12 pipelines not made 480, mesh draws without VK_EXT_mesh_shader 20'
        self.assertEqual(self.java('percent', s), '12')
        self.assertEqual(self.java('causes', s), 'pipelines not made 480, mesh draws without VK_EXT_mesh_shader 20')
        self.assertEqual(self.java('percent', '7'), '7')
        self.assertEqual(self.java('causes', '7'), '')

    def test_no_mesh_shading(self):
        r = self.java('nomesh', '30 mesh draws without VK_EXT_mesh_shader 900, shaders refused 49', 30)
        self.assertTrue(r.startswith('true This GPU has no mesh shading, so some models are missing'), r)
        self.assertTrue(self.java('nomesh', '9 pipelines not made 50, mesh draws without VK_EXT_mesh_shader 5', 9).startswith('false'))

    def test_notice_names_the_largest_cause(self):
        # GitHub #1151: a game version the shaders were not made for; the notice sent the player to other drivers. Every cause in the host's own words
        names = re.findall('"(.*?)"', re.search(r'vks_name\[VKS_N\] = \{(.*?)\};', (REPO / 'engine/gfx/vk_android/vka_skipwarn.h').read_text(encoding='utf-8')).group(1))
        for own, text in (
                ('mesh draws without VK_EXT_mesh_shader', self.java('nomesh', '-', 61).split(' ', 1)[1]),
                ('shaders missing', "Part of the picture is missing: this game's build has no shaders for it (61 % of draws skipped). Another GPU driver does not change this."),
                ('shaders unreadable', "Part of the picture is missing: the app could not read the game's shaders for it (61 % of draws skipped). Another GPU driver does not change this.")):
            self.assertEqual(self.java('notice', f'61 {own} 54415, pipelines not made 12'), text)
            names.remove(own)
        self.assertEqual(names, ['shaders refused', 'pipelines not made', 'features the device lacks'])
        for driver in names:
            self.assertEqual(self.java('notice', f'61 {driver} 54415, shaders missing 12, shaders unreadable 5'), self.java('text', 61, '-'))

    def test_no_warning(self):
        for s in ('-', '', '0 x', 'abc', '101 x', '-3 x'):
            self.assertEqual(self.java('percent', s), '0', s)

    def test_text(self):
        t = self.java('text', 18, 'Mesa Turnip (26.1)')
        self.assertEqual(t, "Part of the picture is not drawn on this GPU driver (18 % of draws skipped). Another driver may draw it: Settings › GPU driver, "
                            "or this game's Game settings. Driver now: Mesa Turnip (26.1).")
        self.assertTrue(self.java('text', 6, '-').endswith('Driver now: System.'))


if __name__ == '__main__':
    unittest.main()
