"""A hook module that asks Atmosphere's process manager for its own process (GitHub issue #1900): svcGetProcessId (0x24) and pm:dmnt's command 65000.

A Skyline-style hook module (subsdk9) needs a handle of the game's process for the process memory calls. One that does not know GetInfo 65001 asks svcGetProcessId for the ID and
pm:dmnt, a service only Atmosphere extends this way, for the handle. The host gave the process's pseudo handle back as the ID and refused the service, so the module went on
with whatever its handle variable held (0x77 in the log), and the first call that checked it (0xE401) made it abort before the game's first frame.

The test builds engine/host/hle_svc.c and engine/host/hle_sf.c as they are, with stand-ins for the parts of the host they call. A small client writes the messages libnx's client
writes and reads the answers the way it does: by the HIPC header, not by fixed places."""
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
#ifdef __GLIBC__
#if !__GLIBC_PREREQ(2, 38)
static inline size_t strlcpy(char *to, const char *from, size_t n) { size_t len = strlen(from); if (n) { size_t k = len < n ? len : n - 1; memcpy(to, from, k); to[k] = 0; } return len; }
#endif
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
#include "hle.h"
#undef HLE_FORCE
#define HLE_FORCE(mangled, why, ret, cname, ...) static ret cname(__VA_ARGS__)
#undef HLE_FORCE_BIG
#define HLE_FORCE_BIG HLE_FORCE
#include "hle_sf.c"

/* What the two files call in the rest of the host */
static module_t modules[1];
module_t *g_mod = modules; int g_nmod; struct dm_flags g_flag; int g_hook_pack; uint8_t *g_rtld;
Result dm_audren_serve(sf_req *r) { (void)r; return 0; }
int dm_audren_served(void) { return 0; }
uint32_t hle_new_event(uint32_t *write_end) { (void)write_end; return 0x1001; }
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
module_t *module_of(const void *p) { (void)p; return NULL; }
void dm_guest_write_prepare(void *addr, size_t len) { (void)addr; (void)len; }
void *plat_mem_reserve(size_t n) {   /* 2 MiB-aligned, as the host's */
    uint8_t *r = mmap(NULL, n + 0x200000, PROT_NONE, PLAT_GUEST_MAP, -1, 0);
    return r == MAP_FAILED ? NULL : (void *)(((uintptr_t)r + 0x1fffff) & ~(uintptr_t)0x1fffff);
}
int plat_mem_alias_at(void *at, void *addr, size_t len) { (void)at; (void)addr; (void)len; return -1; }
int plat_mem_read(uint64_t addr, void *out, size_t len) { (void)addr; (void)out; (void)len; return -1; }
void plat_mem_name_guest(void *p, size_t n) { (void)p; (void)n; }
int plat_maps_count(int *max) { (void)max; return -1; }
void plat_icache_invalidate(void *p, size_t n) { (void)p; (void)n; }
void plat_thread_stack(uint64_t *top, uint64_t *size) { static char here[0x4000]; *top = (uintptr_t)here + sizeof here; *size = sizeof here; }
#ifdef __APPLE__
ssize_t process_vm_readv(pid_t p, const struct iovec *l, unsigned long ln, const struct iovec *r, unsigned long rn, unsigned long f) {
    (void)p; (void)l; (void)ln; (void)r; (void)rn; (void)f; errno = ENOSYS; return -1;
}
#endif

#define SAYS(got, want) do { uint64_t g_ = (got), w_ = (want); if (g_ != w_) { printf("line %d: %s = %#llx, expected %#llx\n", __LINE__, #got, (unsigned long long)g_, (unsigned long long)w_); fflush(stdout); _exit(1); } } while (0)
enum { SELF = 0xFFFF8001, PID = 0x80 };   /* PID: dm.h DM_PROCESS_ID, the applet resource user ID's number too */
#define TITLE 0x0100453019AA8000ull

/* the SVC stubs: svcGetProcessId stores x1 as it comes back, with success or without */
static uint32_t get_process_id(uint64_t *out, uint32_t handle) { uint64_t r[31] = {(uintptr_t)out, handle}; svc_dispatch(0x24, r, 0); *out = r[1]; return (uint32_t)r[0]; }
static uint32_t set_perm(uint32_t handle, uint64_t addr) { uint64_t r[31] = {handle, addr, 0x1000, 5}; svc_dispatch(0x73, r, 0); return (uint32_t)r[0]; }

/* a session's messages, in a thread's 0x100-byte message buffer. The CMIF part starts at the first 16-byte boundary after the HIPC part, and the data words count what is skipped */
static _Alignas(16) uint32_t tls[0x40];
static void message(unsigned type, unsigned cmd, const void *in, size_t n) {
    memset(tls, 0xcc, sizeof tls);              /* what an earlier message left */
    tls[0] = type; tls[1] = (uint32_t)(16 + 16 + n + 3) / 4;
    tls[4] = 0x49434653; tls[5] = 0; tls[6] = cmd; tls[7] = 0;   /* SFCI */
    if (n) memcpy(tls + 8, in, n);
}
typedef struct { uint32_t result; const uint8_t *data; size_t room; unsigned ncopy, nmove; uint32_t copy; } answer_t;
static answer_t answer(void) {
    answer_t a = {0}; const uint32_t *p = tls + 2;
    SAYS(tls[0] & 0xffff0000, 0);               /* no descriptors */
    if (tls[1] >> 31) { uint32_t s = *p++; a.ncopy = s >> 1 & 15; a.nmove = s >> 5 & 15; SAYS(s & 1, 0); a.copy = a.ncopy ? p[0] : 0; p += a.ncopy + a.nmove; }
    const uint8_t *end = (const uint8_t *)(p + (tls[1] & 0x3ff)), *c = (const uint8_t *)(((uintptr_t)p + 15) & ~(uintptr_t)15);
    SAYS(end <= (const uint8_t *)(tls + 0x40), 1);
    SAYS(*(const uint32_t *)c, 0x4f434653);     /* SFCO */
    a.result = *(const uint32_t *)(c + 8); a.data = c + 16; a.room = (size_t)(end - a.data);
    return a;
}
static answer_t request(uint32_t h, unsigned cmd, const void *in, size_t n) { message(4, cmd, in, n); SAYS(h_sf_Send(h, tls, sizeof tls), 0); return answer(); }
static uint32_t used(void) { uint32_t n = 0; for (int i = 0; i < SF_MAX; i++) n += g_sf[i].used; return n; }
static uint32_t open_session(void) {
    uint32_t h = 0;
    SAYS(h_sf_Connect(&h, "pm:dmnt"), 0);
    message(5, 3, NULL, 0);                     /* a new session: how large is its pointer buffer? */
    SAYS(h_sf_Send(h, tls, sizeof tls), 0);
    answer_t a = answer();
    SAYS(a.result, 0); SAYS(a.room >= 2, 1); SAYS(*(const uint16_t *)a.data, 0);
    return h;
}
static void close_session(uint32_t h) { memset(tls, 0, 16); tls[0] = 2; SAYS(h_sf_Send(h, tls, sizeof tls), 0xf601); h_sf_Close(h); }

/* the module's steps, up to the call that aborted it */
static void own_process(void) {
    uint64_t pid = 0; uint32_t handle = 0x77;   /* its variable, as the log shows it */
    SAYS(set_perm(handle, 0x4000000800), 0xE401);
    SAYS(get_process_id(&pid, SELF), 0);
    SAYS(pid, PID);
    uint32_t h = open_session();
    answer_t a = request(h, 65000, &pid, sizeof pid);
    SAYS(a.result, 0); SAYS(a.ncopy, 1); SAYS(a.nmove, 0);
    handle = a.copy;
    struct { uint64_t program; uint8_t storage, pad[7]; uint64_t override_keys, override_flags; } out;
    SAYS(a.room >= sizeof out, 1); memcpy(&out, a.data, sizeof out);
    SAYS(out.program, TITLE); SAYS(out.storage, 5); SAYS(out.override_keys | out.override_flags, 0);
    close_session(h);
    SAYS(used(), 0);
    SAYS(handle, SELF);
    SAYS(set_perm(handle, 0x4000000800), 0xCC01);   /* past the handle: this address is refused for its alignment */
}

static void refusals(void) {
    uint32_t h = open_session();
    for (int k = 0; k < 2; k++) {
        uint64_t other = 0x51 + (uint64_t)k;
        answer_t a = request(h, 65000, &other, sizeof other);
        SAYS(a.result, 0x20f); SAYS(a.ncopy + a.nmove, 0);
        a = request(h, 1, &other, sizeof other);   /* StartProcess, of any process manager */
        SAYS(a.result, 0x1ba0a); SAYS(a.ncopy + a.nmove, 0);
    }
    message(5, 2, NULL, 0); SAYS(h_sf_Send(h, tls, sizeof tls), 0xe401);   /* CloneCurrentObject, not served in a message */
    close_session(h);
}

/* a run without a hook module: the service is refused and the caller's handle left alone, as before; the process has its ID all the same */
static void no_hook_module(void) {
    uint64_t pid = 0; uint32_t h = 0x7df7fce8;
    g_hook_pack = 0;
    SAYS(h_sf_Connect(&h, "pm:dmnt"), 0xe15); SAYS(h, 0x7df7fce8); SAYS(used(), 0);
    SAYS(get_process_id(&pid, SELF), 0); SAYS(pid, PID);
}

/* a handle that is not the process's own: the placeholder, as before */
static void other_handle(void) { uint64_t id = 0; SAYS(get_process_id(&id, 0x1003), 0); SAYS(id, 0x1003); }

int main(int argc, char **argv) {
    static const struct { const char *name; void (*run)(void); } cases[] = {{"own_process", own_process}, {"refusals", refusals}, {"no_hook_module", no_hook_module}, {"other_handle", other_handle}};
    g_hook_pack = 1;
    setenv("DM_PROGRAM_ID", "0100453019AA8000", 1);
    for (size_t i = 0; argc == 2 && i < sizeof cases / sizeof *cases; i++) if (!strcmp(argv[1], cases[i].name)) { cases[i].run(); puts("ok"); return 0; }
    return 2;
}
'''


@unittest.skipUnless(CC and platform.machine().lower() in ('x86_64', 'amd64', 'arm64', 'aarch64'), 'needs a C compiler, on a PC or an ARM machine')
class HookOwnProcess(unittest.TestCase):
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

    def test_the_module_gets_its_own_process(self):
        self.assertNotIn('[RED]', self.run_case('own_process'))

    def test_everything_else_there_is_refused_and_said_once(self):
        log = self.run_case('refusals')
        self.assertEqual(log.count('[RED] sf: pm:dmnt command 1 not served'), 1, log)
        self.assertEqual(log.count('[RED] sf: pm:dmnt: no process 0x51'), 1, log)

    def test_nothing_is_served_without_a_hook_module(self):
        self.assertIn('[RED] sf: the game connects to service pm:dmnt itself', self.run_case('no_hook_module'))

    def test_another_handle_gets_the_placeholder(self):
        self.assertIn('[RED] SVC 0x24', self.run_case('other_handle'))


if __name__ == '__main__':
    unittest.main()
