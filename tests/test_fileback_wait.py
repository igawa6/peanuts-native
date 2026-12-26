"""File-backed pools (engine/gfx/vk_android/vka_mem.c "File-backed pools", DM_MEM_FILEBACK): a small SHADER_CODE pool goes to the file only once it has lived for a few seconds.
Unreal Engine makes and finalizes several such pools a frame for data the GPU reads; each was copied to flash at Initialize, on the game's thread, and copied back out for
its placement (GitHub issues #3145, #2452: 45 to 57 ms a frame).

The section of vka_mem.c and its gpb_pool_del are compiled as they are, over stand-ins for the system calls, the swap and the clock, and driven as a game drives them."""
from pathlib import Path
import os
import re
import shutil
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
VKA = ROOT / 'engine/gfx/vk_android'

PRE = r'''
#define _GNU_SOURCE 1
#include <errno.h>
#include <fcntl.h>
#include <pthread.h>
#include <stdatomic.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/mman.h>
#include <time.h>
#include <unistd.h>
#include "vka_pend.h"
@WAIT_H@
static _Atomic int g_red;
#define VLOG(...) do { if (0) printf(__VA_ARGS__); } while (0)
#define VRED(...) do { g_red++; printf("[RED] " __VA_ARGS__); printf("\n"); } while (0)
#define DM_GAME_MEM_FILEBACK 1
enum { VKFB_PG = 4096 };
// The clock is the test's. A timed wait looks again every 0.2 ms of real time
static _Atomic uint64_t g_clock = 1000000000ull;
static uint64_t mono_ns(void) { return atomic_load(&g_clock); }
static int timedwait(pthread_mutex_t *m) { pthread_mutex_unlock(m); usleep(200); pthread_mutex_lock(m); return 0; }
#define pthread_cond_timedwait(c, m, t) ((void)(t), timedwait(m))
#undef pthread_setname_np
#define pthread_setname_np(t, n) ((void)0)
#define pthread_condattr_setclock(a, c) ((void)0)
#define sync_file_range(...) ((void)0)
#define off64_t long long
// The table of placed memory, the locks, the swap: the section only has to use them in the right order
static pthread_mutex_t g_pl = PTHREAD_MUTEX_INITIALIZER, g_pmu = PTHREAD_MUTEX_INITIALIZER; static pthread_rwlock_t g_rw = PTHREAD_RWLOCK_INITIALIZER; static pthread_cond_t g_lzcv = PTHREAD_COND_INITIALIZER;
typedef struct { uintptr_t lo, hi; } seg_t; static seg_t g_sg[4]; static int g_nsg;
static int sg_find(uintptr_t a) { int h = -1; for (int i = 0; i < g_nsg; i++) if (g_sg[i].lo <= a) h = i; return h; }
static vkpd_tab g_pend = VKPD_INIT;
typedef struct { uintptr_t lo, hi; int prot; } prun; enum { MAXRUN = 64 };
static int prot_runs(uintptr_t lo, uintptr_t hi, prun *o, int m) { (void)m; o[0] = (prun){lo, hi, PROT_READ | PROT_WRITE}; return 1; }
static int prot_known(prun *p, int *n, uintptr_t lo, uintptr_t hi) { (void)p; (void)n; (void)lo; (void)hi; return 1; }
static int g_held, g_unlocked, g_inswap;   // the dirty tracker's hold; swaps made without g_pl or without the hold
static void nvn_dirty_hold(const void *a, uint64_t n) { (void)a; (void)n; g_held++; }
static void nvn_dirty_unhold(void) { g_held--; }
static int nvn_shader_pools_deferred(void) { return 1; }
static void swap_begin(uintptr_t lo, uintptr_t hi) { (void)lo; (void)hi; if (!pthread_mutex_trylock(&g_pl)) { g_unlocked++; pthread_mutex_unlock(&g_pl); } g_inswap++; }
static void swap_end_ok(int x) { (void)x; }
static void swap_end(void) { g_inswap--; }
static void prot_readonly(prun *p, int n) { (void)p; (void)n; }
static void prot_apply(prun *p, int n) { (void)p; (void)n; }
static long sw_mprotect(uintptr_t a, size_t n, int p) { (void)a; (void)n; (void)p; return 0; }
static void plat_mem_name_guest(void *a, size_t n) { (void)a; (void)n; }
// The file: what was moved, when and by which thread
@RUN@
typedef struct { uintptr_t lo, hi; uint64_t at; int game; } mv; static mv g_mv[4096]; static _Atomic int g_nmv, g_moving; static int g_slow_ms, g_full; static pthread_t g_game;
static _Atomic uint64_t g_punched, g_back;
static int vkfb_open(const char *d, int *e) { (void)d; (void)e; return 1000; }
static int64_t vkfb_disk(int fd) { (void)fd; return 0; }
static int64_t vkfb_alloc(int fd, uint64_t *next, uint64_t n) { (void)fd; if (g_full) return -ENOSPC; uint64_t o = *next; *next += n; return (int64_t)o; }
static int vkfb_punch(int fd, uint64_t off, uint64_t n) { (void)fd; (void)off; atomic_fetch_add(&g_punched, n); return 0; }
static int vkfb_to_file(int fd, uint64_t off, uintptr_t lo, size_t n, const vkfb_run *r, int nr, int pm, uint64_t *copied, int *lost) {
    (void)fd; (void)off; (void)r; (void)nr; (void)pm; if (!g_held || !g_inswap) g_unlocked++;
    atomic_store(&g_moving, 1); if (g_slow_ms) usleep((useconds_t)g_slow_ms * 1000); atomic_store(&g_moving, 0);
    int k = atomic_load(&g_nmv); g_mv[k & 4095] = (mv){lo, lo + n, mono_ns(), pthread_equal(pthread_self(), g_game)}; atomic_store(&g_nmv, k + 1); *copied = n; *lost = 0; return 0; }
static int vkfb_to_anon(int fd, uint64_t off, uintptr_t lo, size_t n, const vkfb_run *r, int nr, uint64_t *copied, int *lost) {
    (void)fd; (void)off; (void)lo; (void)r; (void)nr; atomic_fetch_add(&g_back, n); *copied = n; *lost = 0; return 0; }
@TAB@
// What gpb_pool_del uses beside the section
typedef struct { uintptr_t *lo; int n, cap; } seglist; typedef struct { int n; } segvec;
typedef struct { uintptr_t mem; uint64_t size; seglist segs; int lazy; uint64_t pbytes; uint64_t *gmap; } pool_ent;
static pool_ent g_pool[4096]; static int g_npool; static _Atomic int g_nlazy; static uint64_t g_lazy_bytes; static _Atomic uint64_t g_give_ns; static struct { _Atomic uint64_t gb_pl_ns; } g_pg;
static int g_async; static uintptr_t g_job_lo, g_job_hi;
static void uncover(seglist *l, segvec *v) { v->n = l->n; }
static void unplace_all(segvec *v) { (void)v; }
static int giveback_async(void) { return g_async; }
static int giveback_queue(segvec *v, uintptr_t lo, uintptr_t hi) { (void)v; g_job_lo = lo; g_job_hi = hi; return 1; }
static int pend_add(uintptr_t lo, uintptr_t hi) { return vkpd_add(&g_pend, lo, hi); }
static void pend_done(uintptr_t lo, uintptr_t hi) { vkpd_done(&g_pend, lo, hi); }
static void fb_placed(uintptr_t lo, uintptr_t hi); static void fb_gone(uintptr_t lo, uintptr_t hi, int back);
'''

MAIN = r'''
#define MB(x) ((uint64_t)((x) * 1048576.0))
static int g_bad;
#define CHECK(c, ...) do { if (!(c)) { g_bad++; printf("  line %d: ", __LINE__); printf(__VA_ARGS__); printf("\n"); } } while (0)
static uintptr_t A(double mb) { return 0x100000000ull + MB(mb); }
static void init(uintptr_t a, uint64_t n) { pthread_mutex_lock(&g_pmu); g_pool[g_npool++] = (pool_ent){.mem = a, .size = n, .lazy = 1}; pthread_mutex_unlock(&g_pmu); dm_gfx_pool_fileback((void *)a, n, 1); }
static void fini(uintptr_t a) { gpb_pool_del((void *)a); }
static void placed(uintptr_t lo, uintptr_t hi) { pthread_mutex_lock(&g_pl); fb_placed(lo, hi); pthread_mutex_unlock(&g_pl); }   // as place() ends: under g_pl
// The clock goes on by ms; then the thread that moves pools has as much real time as it needs to have nothing due
static void go(int ms) {
    atomic_fetch_add(&g_clock, (uint64_t)ms * 1000000ull);
#ifdef HAVE_WAIT
    for (int i = 0; i < 5000; i++) { pthread_mutex_lock(&g_pl); pthread_mutex_lock(&g_fbmu); int f = vkfw_first(&g_fbw), due = f >= 0 && g_fbw.p[f].due <= mono_ns(); pthread_mutex_unlock(&g_fbmu); pthread_mutex_unlock(&g_pl); if (!due) return; usleep(1000); }
    CHECK(0, "a pool that is due was not moved in 5 s");
#endif
}
static int moves(uintptr_t lo, uintptr_t hi) { int n = 0; for (int i = 0; i < atomic_load(&g_nmv); i++) n += g_mv[i].lo < hi && lo < g_mv[i].hi; return n; }   // moves that touched the range
static uint64_t moved(uintptr_t lo, uintptr_t hi) { uint64_t b = 0; for (int i = 0; i < atomic_load(&g_nmv); i++) { uintptr_t a = g_mv[i].lo > lo ? g_mv[i].lo : lo, e = g_mv[i].hi < hi ? g_mv[i].hi : hi; if (a < e) b += e - a; } return b; }
static uint64_t inplace(uintptr_t lo, uintptr_t hi) { uint64_t b = 0; for (int i = 0; i < g_fb.n; i++) { uintptr_t a = g_fb.p[i].lo > lo ? g_fb.p[i].lo : lo, e = g_fb.p[i].hi < hi ? g_fb.p[i].hi : hi; if (a < e) b += e - a; } return b; }

static void t_unreal(void) {   // 4 pools a frame of 1 to 2 MiB at 50 ms a frame, each given to the GPU in part and finalized 4 frames later, for 30 s
    enum { FR = 600 };
    for (int f = 0; f < FR; f++) {
        for (int i = 0; i < 4; i++) { uintptr_t a = A(2 * ((f % 8) * 4 + i)); init(a, MB(i & 1 ? 1 : 2)); if (i < 2) placed(a, a + MB(0.5)); }
        go(50);
        if (f >= 4) for (int i = 0; i < 4; i++) fini(A(2 * (((f - 4) % 8) * 4 + i)));
    }
    CHECK(atomic_load(&g_nmv) == 0, "%d moves of %.1f MiB for %d pools that live 0.2 s", atomic_load(&g_nmv), moved(0, UINTPTR_MAX) / 1048576.0, FR * 4);
}
static void t_lives(void) {   // a pool of shader code: once, after 5 s, by slices of at most 4 MiB, not on the game's thread; one piece of the file afterwards
    uintptr_t a = A(100); init(a, MB(10)); go(4900);
    CHECK(moves(a, a + MB(10)) == 0, "moved before it lived 5 s");
    go(200); CHECK(moved(a, a + MB(10)) == MB(10) && inplace(a, a + MB(10)) == MB(10), "%.1f MiB moved", moved(a, a + MB(10)) / 1048576.0);
    for (int i = 0; i < g_nmv; i++) CHECK(g_mv[i].hi - g_mv[i].lo <= MB(4) && !g_mv[i].game, "a move of %.1f MiB on the %s thread", (g_mv[i].hi - g_mv[i].lo) / 1048576.0, g_mv[i].game ? "game's" : "mover's");
    CHECK(g_fb.n == 1 && g_fbs.pools == 1, "%d pieces, %llu pools", g_fb.n, (unsigned long long)g_fbs.pools);
    go(60000); CHECK(moved(a, a + MB(10)) == MB(10), "moved again");
    fini(a); CHECK(g_fb.n == 0 && atomic_load(&g_back) == MB(10), "finalized: back to anonymous memory");
}
static void t_part(void) {   // the GPU is given the middle of a pool that waits: the rest still goes, that part never
    uintptr_t a = A(100); init(a, MB(6)); go(1000); placed(a + MB(2), a + MB(3)); placed(a, a + MB(0.5)); go(5000);
    CHECK(moves(a + MB(2), a + MB(3)) == 0 && moves(a, a + MB(0.5)) == 0, "a placed part was moved");
    CHECK(moved(a, a + MB(6)) == MB(4.5) && inplace(a, a + MB(6)) == MB(4.5), "%.1f MiB of the rest moved", moved(a, a + MB(6)) / 1048576.0);
}
static void t_finalized(void) {   // finalized while it waits, with and without placed memory in it: never touched afterwards
    uintptr_t a = A(100), b = A(110); init(a, MB(2)); init(b, MB(2)); g_pool[1].segs.n = 1; go(3000); fini(a); fini(b); go(20000);
    CHECK(atomic_load(&g_nmv) == 0, "a pool finalized while it waited was moved");
}
static void *slow_fini(void *p) { fini((uintptr_t)p); return NULL; }
static void t_racing(void) {   // finalized while a slice of it is being moved: Finalize returns after that slice, with it back in anonymous memory, and no other slice starts
    uintptr_t a = A(100); g_slow_ms = 30; init(a, MB(60)); atomic_fetch_add(&g_clock, 5100000000ull);
    for (int i = 0; i < 5000 && !atomic_load(&g_moving); i++) usleep(200);
    CHECK(atomic_load(&g_moving), "no move began");
    pthread_t t; pthread_create(&t, NULL, slow_fini, (void *)a); pthread_join(t, NULL);
    int n = atomic_load(&g_nmv); CHECK(!atomic_load(&g_moving) && g_fb.n == 0 && atomic_load(&g_back) == moved(a, a + MB(60)), "%d pieces left, %.1f MiB moved, %.1f MiB back", g_fb.n, moved(a, a + MB(60)) / 1048576.0, atomic_load(&g_back) / 1048576.0);
    CHECK(n < 15, "all %d slices", n); usleep(100000); CHECK(atomic_load(&g_nmv) == n, "a slice of a finalized pool was moved");
}
static void t_reused(void) {   // a new pool at the address of an old one (finalized, or made again without a Finalize) waits its own 5 s
    uintptr_t a = A(100); init(a, MB(2)); go(4000); fini(a); init(a, MB(2)); go(4000); CHECK(atomic_load(&g_nmv) == 0, "moved at the old pool's time");
    init(a, MB(2)); go(4000); CHECK(atomic_load(&g_nmv) == 0, "made again without a Finalize: moved at the old pool's time");
    go(1500); CHECK(moved(a, a + MB(2)) == MB(2), "%.1f MiB moved", moved(a, a + MB(2)) / 1048576.0);
}
static void t_giveback(void) {   // a pool finalized on the worker thread, and a new one at its address: it waits on, and is not moved until the old one's memory is back
    uintptr_t a = A(100); g_async = 1; init(a, MB(2)); g_pool[0].segs.n = 1; go(100); fini(a); init(a, MB(2)); go(5200);
    CHECK(atomic_load(&g_nmv) == 0, "moved while placed memory there is still being given back");
    fb_gone(g_job_lo, g_job_hi, 1); pend_done(g_job_lo, g_job_hi); go(1100); CHECK(moved(a, a + MB(2)) == MB(2), "%.1f MiB moved", moved(a, a + MB(2)) / 1048576.0);
}
static void t_large(void) {   // 64 MiB and more: at Initialize, in one go
    uintptr_t a = A(100); init(a, MB(64)); CHECK(g_nmv == 1 && g_mv[0].game && moved(a, a + MB(64)) == MB(64), "%d moves", g_nmv);
}
static void t_placed(void) {   // over memory another pool has placed already: stays as it is, the rest of the pool goes
    uintptr_t a = A(100); g_sg[0] = (seg_t){a, a + MB(4)}; g_nsg = 1; init(a, MB(6)); go(5100); CHECK(moves(a, a + MB(4)) == 0 && moved(a, a + MB(6)) == MB(2), "%.1f MiB moved", moved(a, a + MB(6)) / 1048576.0);
}
static void t_full(void) {   // no room on the disk: the pool stays anonymous memory and is not tried again
    uintptr_t a = A(100); g_full = 1; init(a, MB(2)); go(5100); for (int i = 0; i < 5000 && !g_red; i++) usleep(1000); g_full = 0; go(60000); CHECK(g_nmv == 0 && g_fbs.fails == 1 && g_red == 1, "%d moves, %llu failures", g_nmv, (unsigned long long)g_fbs.fails); g_red = 0;
}
static void t_line(void) {   // the totals line tells the pools that were spared
    char b[512]; uintptr_t a = A(100); CHECK(!dm_gfx_fileback_line(b, sizeof b), "a line with no pool"); init(a, MB(2)); init(a + MB(2), MB(2)); init(a + MB(4), MB(2)); go(100); fini(a); fini(a + MB(2));
    CHECK(dm_gfx_fileback_line(b, sizeof b) && strstr(b, "1 small pools wait for their move, 2 went before it") && strstr(b, "moved 0.0 MiB in 0 pools"), "%s", b);
}
int main(int argc, char **argv) {
    static const struct { const char *n; void (*f)(void); } T[] = {{"unreal", t_unreal}, {"lives", t_lives}, {"part", t_part}, {"finalized", t_finalized}, {"racing", t_racing}, {"reused", t_reused},
        {"giveback", t_giveback}, {"large", t_large}, {"placed", t_placed}, {"full", t_full}, {"line", t_line}};
    g_game = pthread_self();
    for (size_t i = 0; argc > 1 && i < sizeof T / sizeof *T; i++) if (!strcmp(argv[1], T[i].n)) { T[i].f(); CHECK(!g_unlocked, "%d swaps without the lock or the tracker's hold", g_unlocked); CHECK(!g_red, "%d [RED] lines", g_red); fflush(stdout); _exit(g_bad != 0); }
    return 2;
}
'''


def build(tmp, mem, fileback, wait):   # the harness over one version of the sources; wait: vka_filewait.h, None where there is none
    sec = mem[mem.index('// ---------- File-backed pools (DM_MEM_FILEBACK'):]
    dele = re.search(r'^void gpb_pool_del\(const void \*mem\) \{\n.*?^\}\n', mem, re.S | re.M)[0]
    fwd = ''.join(m[0] + '\n' for m in re.finditer(r'^static (?:void fb_unwait\([^\n]*?\);|_Atomic int g_fbw_n;)', mem, re.M))
    pre = PRE.replace('@WAIT_H@', wait or '').replace('@RUN@', re.search(r'^typedef struct \{[^\n]*\} vkfb_run;', fileback, re.M)[0]).replace('@TAB@', fileback[re.search(r'^typedef struct \{[^\n]*\} vkfb_piece;', fileback, re.M).start():])
    c = Path(tmp, 'w.c'); c.write_text(('#define HAVE_WAIT 1\n' if wait else '') + pre + fwd + dele + sec + MAIN)
    out = Path(tmp, 'w')
    subprocess.run(['cc', '-std=gnu11', '-O1', '-g', '-Wall', '-Werror', '-Wno-unused-function', '-Wno-misleading-indentation', f'-I{VKA}', *os.environ.get('FILEBACK_CFLAGS', '').split(), '-o', str(out), str(c), '-lpthread'], check=True)
    return out


@unittest.skipUnless(shutil.which('cc'), 'needs a C compiler')
class FilebackWait(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory(); w = VKA / 'vka_filewait.h'
        cls.mem = (VKA / 'vka_mem.c').read_text(encoding='utf-8')
        cls.bin = build(cls.tmp.name, cls.mem, (VKA / 'vka_fileback.h').read_text(encoding='utf-8'), w.read_text(encoding='utf-8') if w.exists() else None)

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def run_case(self, name, **env):
        e = {k: v for k, v in os.environ.items() if not k.startswith('DM_')} | {'DM_MEM_FILEBACK': '1', 'TMPDIR': self.tmp.name} | env
        r = subprocess.run([str(self.bin), name], capture_output=True, text=True, env=e, timeout=60)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def test_unreal_pools_stay_anonymous(self):
        self.run_case('unreal')

    def test_a_pool_that_lives_moves_once(self):
        self.run_case('lives')

    def test_part_placed_while_waiting(self):
        self.run_case('part')

    def test_finalized_while_waiting(self):
        self.run_case('finalized')

    def test_finalized_during_a_slice(self):
        self.run_case('racing')

    def test_reused_address(self):
        self.run_case('reused')

    def test_give_back_on_the_worker(self):
        self.run_case('giveback')

    def test_large_pool_at_initialize(self):
        self.run_case('large')

    def test_over_placed_memory(self):
        self.run_case('placed')

    def test_disk_full(self):
        self.run_case('full')

    def test_totals_line(self):
        self.run_case('line')

    def test_release_takes_it_off_under_the_lock(self):   # vka_mem_release: the host maps fresh pages there when it returns
        f = re.search(r'^int vka_mem_release\(uintptr_t lo, uintptr_t hi\) \{\n.*?^\}\n', self.mem, re.S | re.M)[0]
        self.assertRegex(f, r'(?s)pthread_mutex_lock\(&g_pl\);.*?fb_unwait\(lo, hi\);.*?pthread_mutex_unlock\(&g_pl\);.*?fb_gone\(lo, hi, 0\);')


if __name__ == '__main__':
    unittest.main()
