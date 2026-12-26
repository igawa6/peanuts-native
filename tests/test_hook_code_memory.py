"""Code memory a hook module makes of heap pages (GitHub issues #2998 and #1924): svcMapProcessCodeMemory (0x77) and svcUnmapProcessCodeMemory (0x78).

A Skyline-style hook module (subsdk9) keeps its trampolines in a buffer of libnx's jit.c. On a console without the newer code memory calls that buffer is made of heap
pages: 0x77 moves them to a free address, svcSetProcessMemoryPermission (0x73) opens them r-x there, and 0x78 moves them back each time a hook is added. The host answered
0x77 with the placeholder's success and mapped nothing, so the 0x73 after it was refused (0xD401), and the module aborted before the game's first frame.

The test builds engine/host/hle_svc.c as it is, with stand-ins for the parts of the host it calls, and sends the calls a module sends through svc_dispatch: the address,
size and order are those of the log on #2998. It runs the code it put into the buffer. The processor's own page size counts: 4 KiB on a PC, 16 KiB on an Apple Mac."""
from pathlib import Path
import platform
import shutil
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
HOST = ROOT / 'engine/host'
CC = shutil.which('clang') or shutil.which('cc')

# Every system header comes first, as this machine has it; from there on the host's headers see the one platform they build for (plat.h refuses any other)
PRELUDE = r'''
#define _GNU_SOURCE 1
#include <errno.h>
#include <fcntl.h>
#include <pthread.h>
#include <sched.h>
#include <signal.h>
#include <stdatomic.h>
#include <stddef.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <strings.h>
#include <sys/mman.h>
#include <sys/types.h>
#include <sys/ucontext.h>
#include <sys/uio.h>
#include <time.h>
#include <unistd.h>
#if defined(__x86_64__)
static const uint8_t k_ret42[] = {0xb8, 42, 0, 0, 0, 0xc3}, k_ret7[] = {0xb8, 7, 0, 0, 0, 0xc3};                          /* mov eax, N ; ret */
#elif defined(__aarch64__)
static const uint8_t k_ret42[] = {0x40, 5, 0x80, 0x52, 0xc0, 3, 0x5f, 0xd6}, k_ret7[] = {0xe0, 0, 0x80, 0x52, 0xc0, 3, 0x5f, 0xd6};   /* mov w0, #N ; ret */
#endif
#ifndef __ANDROID__
#define __ANDROID__ 1
#endif
#ifndef __aarch64__
#define __aarch64__ 1
#endif
#ifdef __APPLE__
ssize_t process_vm_readv(pid_t, const struct iovec *, unsigned long, const struct iovec *, unsigned long, unsigned long);
#endif
'''

HARNESS = r'''
#include "hle_svc.c"

/* What hle_svc.c calls in the rest of the host */
static module_t modules[2];
module_t *g_mod = modules; int g_nmod; struct dm_flags g_flag; int g_hook_pack; uint8_t *g_rtld;
static int prepared, flushed;
void hlecount_svc(int num) { (void)num; }
int svc_thread(int num, uint64_t *regs) { (void)num; (void)regs; return 0; }
void dm_backtrace(uint64_t fp) { (void)fp; }
void guest_clock_read_wait(void) {}
uint64_t guest_ns(void) { return 1; }
uint64_t guest_ticks(void) { return 1; }
uint64_t dm_entropy64(void) { return 0; }
int thr_limit_used(void) { return 0; }
int dm_ue_heap_owns(uint64_t a, uint64_t n) { (void)a; (void)n; return 0; }
void dm_ue_heap_why(uint64_t a, uint64_t n, char *buf, size_t len) { (void)a; (void)n; if (len) *buf = 0; }
void gate_obs_set(int id, void (*fn)(uint64_t *, int)) { (void)id; (void)fn; }
int dm_hook_guard(const module_t *m, uint64_t off, uint8_t *view, const uint8_t *before, size_t n) { (void)m; (void)off; (void)view; (void)before; (void)n; return 0; }
int dm_program_return(int index) { (void)index; return 0; }
void *module_sym(module_t *m, const char *name) { (void)m; (void)name; return NULL; }
module_t *module_of(const void *p) {
    for (int i = 0; i < g_nmod; i++) if ((const uint8_t *)p >= g_mod[i].base && (const uint8_t *)p < g_mod[i].base + g_mod[i].size) return &g_mod[i];
    return NULL;
}
void dm_guest_write_prepare(void *addr, size_t len) { (void)addr; (void)len; prepared++; }
void *plat_mem_reserve(size_t n) {   /* 2 MiB-aligned, as the host's */
    uint8_t *r = mmap(NULL, n + 0x200000, PROT_NONE, PLAT_GUEST_MAP, -1, 0);
    return r == MAP_FAILED ? NULL : (void *)(((uintptr_t)r + 0x1fffff) & ~(uintptr_t)0x1fffff);
}
int plat_mem_alias_at(void *at, void *addr, size_t len) { (void)at; (void)addr; (void)len; return -1; }
int plat_mem_read(uint64_t addr, void *out, size_t len) { (void)addr; (void)out; (void)len; return -1; }
void plat_mem_name_guest(void *p, size_t n) { (void)p; (void)n; }
int plat_maps_count(int *max) { (void)max; return -1; }
void plat_icache_invalidate(void *p, size_t n) { __builtin___clear_cache((char *)p, (char *)p + n); flushed++; }
void plat_thread_stack(uint64_t *top, uint64_t *size) { static char here[0x4000]; *top = (uintptr_t)here + sizeof here; *size = sizeof here; }
#ifdef __APPLE__
ssize_t process_vm_readv(pid_t p, const struct iovec *l, unsigned long ln, const struct iovec *r, unsigned long rn, unsigned long f) {
    (void)p; (void)l; (void)ln; (void)r; (void)rn; (void)f; errno = ENOSYS; return -1;
}
#endif

#define CHECK(c) do { if (!(c)) { printf("line %d: %s\n", __LINE__, #c); fflush(stdout); _exit(1); } } while (0)
#define SAYS(got, want) do { uint64_t g_ = (got), w_ = (want); if (g_ != w_) { printf("line %d: %s = %#llx, expected %#llx\n", __LINE__, #got, (unsigned long long)g_, (unsigned long long)w_); fflush(stdout); _exit(1); } } while (0)
enum { SELF = 0xFFFF8001, SIZE = 0x64000, BAD = 0xD401 };
static uint64_t heap, alias, stack, as;
static uint64_t svc(int num, uint64_t x0, uint64_t x1, uint64_t x2, uint64_t x3) { uint64_t r[31] = {x0, x1, x2, x3}; svc_dispatch(num, r, 0); return (uint32_t)r[0]; }
static uint64_t map_code(uint64_t dst, uint64_t src, uint64_t n) { return svc(0x77, SELF, dst, src, n); }
static uint64_t unmap_code(uint64_t dst, uint64_t src, uint64_t n) { return svc(0x78, SELF, dst, src, n); }
static uint64_t perm_code(uint64_t a, uint64_t n, uint64_t perm) { return svc(0x73, SELF, a, n, perm); }
typedef struct { uint64_t base, size; uint32_t state, attr, perm, ipc, device, pad; } info_t;
static info_t query(uint64_t a) { info_t m; uint64_t r[31] = {(uintptr_t)&m, 0, a}; svc_dispatch(6, r, 0); CHECK(!r[0]); return m; }
static void is(int line, uint64_t a, uint64_t base, uint64_t size, unsigned state, unsigned attr, unsigned perm) {
    info_t m = query(a);
    if (m.base == base && m.size == size && m.state == state && m.attr == attr && m.perm == perm) return;
    printf("line %d: QueryMemory: base %+lld size %#llx state %u attr %u perm %u, expected base %+lld size %#llx state %u attr %u perm %u\n", line, (long long)(m.base - as),
           (unsigned long long)m.size, m.state, m.attr, m.perm, (long long)(base - as), (unsigned long long)size, state, attr, perm);
    fflush(stdout); _exit(1);
}
#define IS(...) is(__LINE__, __VA_ARGS__)
/* what the kernel lets the process do with the byte at a: it fails a pipe's write or read with an error where an access would fault */
static int can_read(uint64_t a) { int p[2]; CHECK(!pipe(p)); int ok = write(p[1], (void *)(uintptr_t)a, 1) == 1; close(p[0]); close(p[1]); return ok; }
static int can_write(uint64_t a) { int p[2]; CHECK(!pipe(p)); CHECK(write(p[1], "\0", 1) == 1); int ok = read(p[0], (void *)(uintptr_t)a, 1) == 1; close(p[0]); close(p[1]); return ok; }
static int run_at(uint64_t a) { return ((int (*)(void))(uintptr_t)a)(); }
static uint8_t *at(uint64_t a) { return (uint8_t *)(uintptr_t)a; }

/* the calls of the log, then the ones each further hook makes */
static void hooks(void) {
    uint64_t dst = as, src = heap + 0x5000;   /* the source is aligned to 4 KiB only, as malloc's is */
    memset(at(src), 0x11, SIZE); memcpy(at(src), k_ret42, sizeof k_ret42);
    uint64_t free_size = query(dst).size;
    SAYS(map_code(dst, src, SIZE), 0);
    IS(dst + 0x8000, dst, SIZE, 8, 0, 0);            /* code memory, no access yet */
    IS(src + 0x3000, src, SIZE, 5, 1, 0);            /* its source: borrowed, no access */
    CHECK(!can_read(dst));
    SAYS(perm_code(dst, SIZE, 5), 0);                /* refused before: the module aborts here */
    IS(dst, dst, SIZE, 8, 0, 5);
    CHECK(flushed == 1 && !can_write(dst));
    SAYS(run_at(dst), 42);
    for (int hook = 0; hook < 3; hook++) {           /* a further hook: back to the heap, written there, and mapped again */
        SAYS(unmap_code(dst, src, SIZE), 0);
        IS(dst, as, free_size, 0, 0, 0);
        CHECK(!can_read(dst));
        CHECK(query(src).attr == 0 && query(src).perm == 3 && !memcmp(at(src), hook & 1 ? k_ret7 : k_ret42, sizeof k_ret42) && at(src)[SIZE - 1] == 0x11);
        memcpy(at(src), hook & 1 ? k_ret42 : k_ret7, sizeof k_ret7);
        SAYS(map_code(dst, src, SIZE), 0);
        SAYS(perm_code(dst, SIZE, 5), 0);
        SAYS(run_at(dst), hook & 1 ? 42 : 7);
    }
    CHECK(!prepared);                                /* nothing was written there, so nothing went back over the heap's bytes */
    SAYS(unmap_code(dst, src, SIZE), 0);
    /* two buffers at once */
    uint64_t src2 = src + SIZE + 0x3000, dst2 = dst + 0x200000;
    memcpy(at(src), k_ret42, sizeof k_ret42); memcpy(at(src2), k_ret7, sizeof k_ret7);
    SAYS(map_code(dst, src, SIZE), 0); SAYS(map_code(dst2, src2, SIZE), 0);
    SAYS(perm_code(dst2, SIZE, 5), 0); SAYS(perm_code(dst, SIZE, 5), 0);
    CHECK(run_at(dst) == 42 && run_at(dst2) == 7);
    SAYS(unmap_code(dst, src, SIZE), 0); SAYS(run_at(dst2), 7); SAYS(unmap_code(dst2, src2, SIZE), 0);
}

/* code memory written at its own address: those pages go back to the source, and the part opened is the part that changes */
static void written(void) {
    uint64_t dst = as + 0x100000, src = heap + 0x1000, n = 0x10000;
    memset(at(src), 0x22, n);
    SAYS(map_code(dst, src, n), 0);
    SAYS(perm_code(dst + 0x4000, 0x4000, 3), 0);
    IS(dst + 0x5000, dst + 0x4000, 0x4000, 9, 0, 3);
    IS(dst, dst, 0x4000, 8, 0, 0); IS(dst + 0xF000, dst + 0x8000, 0x8000, 8, 0, 0);
    CHECK(!can_read(dst) && can_read(dst + 0x4000) && !can_read(dst + 0x8000));
    memcpy(at(dst + 0x4000), k_ret7, sizeof k_ret7);
    SAYS(perm_code(dst + 0x4000, 0x4000, 5), 0);
    IS(dst + 0x4000, dst + 0x4000, 0x4000, 9, 0, 5);   /* data once written, for good */
    SAYS(run_at(dst + 0x4000), 7);
    SAYS(perm_code(dst, n, 1), 0);
    CHECK(can_read(dst) && !can_write(dst + 0x4000));
    SAYS(unmap_code(dst, src, n), 0);
    CHECK(prepared && !memcmp(at(src + 0x4000), k_ret7, sizeof k_ret7) && at(src + 0x3FFF)[0] == 0x22 && at(src + 0x8000)[0] == 0x22 && at(src + n - 1)[0] == 0x22);
}

/* what the kernel refuses; nothing changes */
static void refusals(void) {
    uint64_t dst = as + 0x100000, src = heap + 0x8000, n = 0x10000, free_size = query(dst).size;
    SAYS(svc(0x77, 0x1234, dst, src, n), 0xE401);
    SAYS(map_code(dst + 0x800, src, n), 0xCC01); SAYS(map_code(dst, src + 0x10, n), 0xCC01);
    SAYS(map_code(dst, src, 0), 0xCA01); SAYS(map_code(dst, src, 0x4800), 0xCA01);
    SAYS(map_code(dst, src, 0ull - 0x4000), BAD);
    SAYS(map_code(heap + 0x40000, src, n), 0xDC01); SAYS(map_code(alias, src, n), 0xDC01);   /* the heap and the alias region are no place for code */
    SAYS(map_code(dst, heap + g_heap_cur - 0x4000, n), BAD);      /* past the heap's end */
    SAYS(map_code(dst, alias, n), BAD);                           /* nothing is mapped there */
    static uint8_t data[0x4000 * 3];                              /* a module's own pages are no heap memory */
    modules[0] = (module_t){.name = "main", .base = data, .size = sizeof data, .loaded = 1}; g_nmod = 1;
    SAYS(map_code(dst, ((uintptr_t)data + 0x3FFF) & ~0x3FFFull, 0x4000), BAD);
    g_nmod = 0;
    if (getpagesize() > 0x1000) SAYS(map_code(dst + 0x1000, src, n), BAD);
    CHECK(!g_nmap && query(dst).size == free_size && query(src).attr == 0);
    SAYS(perm_code(dst, n, 5), BAD); SAYS(unmap_code(dst, src, n), BAD);   /* not mapped */

    SAYS(map_code(dst, src, n), 0);
    SAYS(map_code(dst, src + n, n), BAD); SAYS(map_code(dst + 0xC000, src + n, n), BAD);   /* the address is taken */
    SAYS(map_code(dst + 0x40000, src, n), BAD); SAYS(map_code(dst + 0x40000, src + 0xF000, 0x4000), BAD);   /* the source is borrowed */
    SAYS(perm_code(dst, n, 7), 0xD801); SAYS(perm_code(dst + 0x8000, n, 5), BAD); SAYS(svc(0x73, 0x1234, dst, n, 5), 0xE401);   /* never w and x; never past the end */
    SAYS(unmap_code(dst, src + 0x4000, n), BAD); SAYS(unmap_code(dst, src, 0x4000), BAD); SAYS(svc(0x78, 0x1234, dst, src, n), 0xE401);
    SAYS(svc(0x75, dst, SELF, src, n), BAD);                      /* UnmapProcessMemory is for views of a module */
    CHECK(g_nmap == 1);
    SAYS(perm_code(dst, n, 5), 0); SAYS(unmap_code(dst, src, n), 0);
    CHECK(!g_nmap && query(dst).size == free_size);
}

/* a borrowed source stays where it is until it is given back; code in the stack region is no thread's stack */
static void borrowed(void) {
    uint64_t n = 0x10000, src = heap + g_heap_cur - n, low = as + 0x100000;
    SAYS(map_code(low, src, n), 0);
    SAYS(svc(1, 0, g_heap_cur - 0x200000, 0, 0), BAD);            /* SetHeapSize: the heap cannot shrink under it */
    SAYS(svc(4, stack, src, 0x4000, 0), BAD);                     /* MapMemory: no thread's stack of it */
    SAYS(unmap_code(low, src, n), 0);
    SAYS(svc(0x2c, alias, n, 0, 0), 0);                           /* the alias region's mapped pages are heap memory too */
    memcpy(at(alias), k_ret42, sizeof k_ret42);
    SAYS(map_code(stack, alias, n), 0);
    SAYS(svc(0x2d, alias, n, 0, 0), BAD);                         /* UnmapPhysicalMemory */
    SAYS(svc(5, stack, alias, n, 0), BAD);                        /* UnmapMemory */
    SAYS(perm_code(stack, n, 5), 0); SAYS(run_at(stack), 42);
    SAYS(unmap_code(stack, alias, n), 0);
    SAYS(svc(0x2d, alias, n, 0, 0), 0);
    SAYS(svc(1, 0, g_heap_cur - 0x200000, 0, 0), 0);
}

/* a run without a hook module: the placeholder's answer, as before */
static void no_hook_module(void) {
    g_hook_pack = 0;
    uint64_t dst = as + 0x100000, size = query(dst).size;
    SAYS(map_code(dst, heap, 0x10000), 0); SAYS(unmap_code(dst, heap, 0x10000), 0);
    CHECK(!g_nmap && query(dst).size == size && query(heap).attr == 0);
}

int main(int argc, char **argv) {
    static const struct { const char *name; void (*run)(void); } cases[] = {{"hooks", hooks}, {"written", written}, {"refusals", refusals}, {"borrowed", borrowed}, {"no_hook_module", no_hook_module}};
    g_hook_pack = 1;
    CHECK(argc == 2 && !svc(1, 0, 0x400000, 0, 0));               /* SetHeapSize, 4 MiB */
    heap = (uintptr_t)g_heap; alias = (uintptr_t)g_alias; stack = (uintptr_t)g_stack; as = (uintptr_t)g_as;
    for (size_t i = 0; i < sizeof cases / sizeof *cases; i++) if (!strcmp(argv[1], cases[i].name)) { cases[i].run(); CHECK(!g_nmap); puts("ok"); return 0; }
    return 2;
}
'''


@unittest.skipUnless(CC and platform.machine().lower() in ('x86_64', 'amd64', 'arm64', 'aarch64'), 'needs a C compiler, on a PC or an ARM machine')
class HookCodeMemory(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        tmp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(tmp.cleanup)
        d = Path(tmp.name)
        (d / 'asm').mkdir()
        (d / 'asm/sigcontext.h').write_text('#pragma once\n')                             # plat.h's; only an ARM Linux has the one it wants
        (d / 'ucontext.h').write_text('#pragma once\n#include <sys/ucontext.h>\n')        # Apple's refuses to be included without a switch
        (d / 'prelude.h').write_text(PRELUDE)
        (d / 'harness.c').write_text(HARNESS, encoding='utf-8')
        cls.exe = d / 'harness'
        r = subprocess.run([CC, '-std=gnu11', '-O1', '-Wall', '-Wno-unused-function', '-include', str(d / 'prelude.h'), '-I', str(d), '-I', str(HOST / 'tests/memory_profile'), '-I', str(HOST),
                            '-pthread', '-o', str(cls.exe), str(d / 'harness.c')], capture_output=True, text=True)
        if r.returncode:
            raise AssertionError(r.stderr[-4000:])

    def run_case(self, name):
        r = subprocess.run([str(self.exe), name], capture_output=True, text=True, timeout=120)
        self.assertEqual((r.returncode, r.stdout.strip()), (0, 'ok'), r.stderr[-3000:])
        return r.stderr

    def test_a_skyline_module_adds_its_hooks(self):
        log = self.run_case('hooks')
        self.assertNotIn('[RED]', log)
        self.assertNotIn('placeholder', log)

    def test_pages_written_as_code_memory_go_back(self):
        self.run_case('written')

    def test_refused_as_on_the_console(self):
        self.run_case('refusals')

    def test_the_source_stays_borrowed(self):
        self.run_case('borrowed')

    def test_nothing_changes_without_a_hook_module(self):
        self.assertIn('placeholder', self.run_case('no_hook_module'))


if __name__ == '__main__':
    unittest.main()
