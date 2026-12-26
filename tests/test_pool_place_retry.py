"""A memory pool whose Vulkan allocation is refused once is placed at a later ask (engine/gfx/vk_android/vka_mem.c pool_need).

The whole of vka_mem.c is compiled as it is, with the real vka.h, and driven through its entry points: gpb_pool_add, gpb_pool_need, gpb_pool_del, vka_addr.
The stand-ins are the Vulkan driver (device memory is a file, mapped where the call says; vkAllocateMemory refuses while the test says so), the clock (moved by
the test, so no case waits) and the few functions of other files that vka_mem.c calls. Linux's memory calls run as they are; elsewhere (a Mac) the ones vka_mem.c
makes by number go to the system's own mmap, munmap and mprotect.
"""
import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CC = shutil.which('clang') or shutil.which('cc')   # (the app is built with clang)

# engine/host/plat/plat.h builds on Android arm64 only: the three functions of it that vka_mem.c calls
PLAT_H = r'''
#pragma once
#include <pthread.h>
#include <signal.h>
#include <stddef.h>
#include <stdint.h>
#include <sys/types.h>
#include <time.h>
void plat_mem_name_guest(void *p, size_t n);
int plat_maps_count(int *max);
int plat_mem_read(uint64_t addr, void *out, size_t len);
'''

VULKAN_ANDROID_H = r'''
#pragma once
typedef struct VkAndroidSurfaceCreateInfoKHR VkAndroidSurfaceCreateInfoKHR;
typedef VkResult (VKAPI_PTR *PFN_vkCreateAndroidSurfaceKHR)(VkInstance, const VkAndroidSurfaceCreateInfoKHR *, const VkAllocationCallbacks *, VkSurfaceKHR *);
'''

HARNESS = r'''
#ifndef _GNU_SOURCE
#define _GNU_SOURCE
#endif
#include <fcntl.h>
#include <pthread.h>
#include <stdarg.h>
#include <stdatomic.h>
#include <stddef.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/mman.h>
#include <sys/syscall.h>
#include <sys/types.h>
#include <time.h>
#include <unistd.h>
static uint8_t *g_guest; static const size_t GUEST = 256u << 20;   // the guest address block
#ifdef __APPLE__   // what vka_mem.c takes from Linux
typedef unsigned long linux_u64;
#define uint64_t linux_u64
#define off64_t off_t
enum { MREMAP_MAYMOVE = 1, MREMAP_FIXED = 2, SYNC_FILE_RANGE_WAIT_BEFORE = 1, SYNC_FILE_RANGE_WRITE = 2, SYNC_FILE_RANGE_WAIT_AFTER = 4, POSIX_FADV_DONTNEED = 4 };
#define MAP_FIXED_NOREPLACE MAP_FIXED
#define sync_file_range(...) (-1)
#define posix_fadvise(...) (-1)
#define fallocate(...) (-1)
#define pthread_setname_np(t, n) ((void)0)
static long gettid(void) { return (long)pthread_mach_thread_np(pthread_self()); }
static long mac_mmap(void *a, size_t n, int prot, int fl, int fd, off_t off) { return (long)mmap(a, n, prot, fl, fd, off); }
static long mac_munmap(void *a, size_t n) { return munmap(a, n); }
static long mac_mprotect(void *a, size_t n, int prot) { return mprotect(a, n, prot); }
#define syscall(nr, ...) mac_syscall##nr(__VA_ARGS__)
#define mac_syscall__NR_mmap(a, ...) mac_mmap((void *)(a), __VA_ARGS__)
#define mac_syscall__NR_munmap(a, n) mac_munmap((void *)(a), n)
#define mac_syscall__NR_mprotect(a, n, prot) mac_mprotect((void *)(a), n, prot)
#define mac_syscall__NR_mremap(...) (-1l)
static FILE *mac_fopen(const char *path, const char *mode) {   // /proc/self/maps: the guest block, readable and writable
    static char line[80];
    if (strcmp(path, "/proc/self/maps")) return fopen(path, mode);
    snprintf(line, sizeof line, "%lx-%lx rw-p 00000000 00:00 0\n", (unsigned long)(uintptr_t)g_guest, (unsigned long)(uintptr_t)g_guest + GUEST);
    return fmemopen(line, strlen(line), "r");
}
#define fopen mac_fopen
#endif

// The clock: the test's
static _Atomic unsigned long long g_now = 1000000000ull;
static int test_clock(clockid_t c, struct timespec *t) { (void)c; unsigned long long n = atomic_fetch_add(&g_now, 1000) + 1000; t->tv_sec = (time_t)(n / 1000000000ull); t->tv_nsec = (long)(n % 1000000000ull); return 0; }
static void later(double s) { atomic_fetch_add(&g_now, (unsigned long long)(s * 1e9)); }

// vka_mem.c defines mmap, munmap, mprotect and mremap for the whole host: here they keep their own names, so the test's calls stay the system's
void *host_mmap(void *a, size_t n, int prot, int fl, int fd, off_t off);
int host_munmap(void *a, size_t n);
int host_mprotect(void *a, size_t n, int prot);
#define mmap host_mmap
#define mmap64 host_mmap64
#define munmap host_munmap
#define mprotect host_mprotect
#define mremap host_mremap
#define clock_gettime test_clock
#define __builtin_thread_pointer() ((void *)pthread_self())
#include "gfx/vk_android/vka_mem.c"
#undef mmap
#undef mmap64
#undef munmap
#undef mprotect
#undef mremap

// ---------- The rest of the host ----------
vka_dev V; vka_fns vk; _Atomic uint32_t vka_env_gen = 1; dm_game_profile_t g_profile;
double vka_env_slow(vka_envc *c, const char *key, double def) {
    const char *e = getenv(key); double v = e && *e ? strtod(e, NULL) : def;
    atomic_store(&c->v, v); atomic_store(&c->gen, atomic_load(&vka_env_gen)); return v;
}
double vka_env_opt_slow(vka_envc *c, const char *key, const char *opt, double def) { (void)c; (void)key; (void)opt; return def; }
int vka_env_str(const char *key, char *out, size_t n) { (void)key; (void)out; (void)n; return 0; }
void svc_guest_range(uint8_t **base, size_t *size) { *base = g_guest; *size = GUEST; }
int vka_init(void) { return 1; }
int vka_ok(void) { return 1; }
int vka_hung(void) { return 0; }
uint64_t vka_hang_ns(void) { return 6000000000ull; }
uint64_t vka_fence_last(void) { return 0; }
int vka_wait_done(uint64_t fence, uint64_t ns) { (void)fence; (void)ns; return 1; }
int vka_queue_idle(void) { return 1; }
void vka_after(uint64_t fence, void (*fn)(void *), void *arg) { (void)fence; fn(arg); }
void vka_up_flush(void) {}
void vka_mem_grew(uint64_t bytes) { (void)bytes; }
uint32_t vka_mem_type(uint32_t bits, VkMemoryPropertyFlags want, VkMemoryPropertyFlags avoid) { (void)bits; (void)want; (void)avoid; return 0; }
void vka_pso_builds_log(void) {}
void vka_tex_drop_pool(const void *pool) { (void)pool; }
void vka_tex_join_mem(uint64_t *avail, uint64_t *reserve, int *pressed) { *avail = 0; *reserve = 0; *pressed = 0; }
int vks_buf_bind(VkBuffer buf, VkDeviceSize at, VkDeviceSize n, VkDeviceMemory mem, VkDeviceSize moff) { (void)buf; (void)at; (void)n; (void)mem; (void)moff; return 0; }
int vks_timeline(void) { return 0; }
module_t *module_of(const void *p) { (void)p; return NULL; }
void dm_fault_hook_register(int (*fn)(void *, int, void *)) { (void)fn; }
void dm_fault_explain_register(void (*fn)(void *)) { (void)fn; }
void dm_guest_write_prep_register(void (*fn)(void *, size_t)) { (void)fn; }
uint64_t dm_guest_unmapped(uintptr_t a, size_t n) { (void)a; (void)n; return 0; }
void nvn_dirty_hold(const void *a, size_t n) { (void)a; (void)n; }
void nvn_dirty_unhold(void) {}
void nvn_dirty_release_all(void) {}
size_t nvn_dirty_block_at_least(size_t n) { return n; }
size_t nvn_dirty_block_bytes(void) { return 0; }
int nvn_shader_pools_deferred(void) { return 0; }
uint64_t nvn_sparse_gen(void) { return 0; }
int nvn_sparse_has(void) { return 0; }
uint64_t nvn_sparse_run(uint64_t a, uint64_t n, uint64_t *phys) { (void)a; (void)n; (void)phys; return 0; }
int nvn_sparse_runs(uint64_t *vlo, uint64_t *vhi, uint64_t *plo, int max) { (void)vlo; (void)vhi; (void)plo; (void)max; return 0; }
int plat_maps_count(int *max) { *max = 65530; return 100; }
void plat_mem_name_guest(void *p, size_t n) { (void)p; (void)n; }
int plat_mem_read(uint64_t a, void *out, size_t n) { memcpy(out, (const void *)(uintptr_t)a, n); return 0; }

// ---------- The driver ----------
typedef struct { int fd; size_t size; void *map; } dmem;   // map: where the memory is mapped now
typedef struct { size_t size; dmem *mem; } dbuf;
static _Atomic int g_tries, g_ok, g_live;   // vkAllocateMemory calls, those that gave memory, memory not freed yet
static _Atomic int g_refuse, g_refuse_nth; static size_t g_refuse_over;   // the calls that still fail (-1: every one), a call that fails by its number, the bytes above which every call fails
static uint32_t g_bits = 1;   // the memory types a buffer takes
static pthread_mutex_t g_gate = PTHREAD_MUTEX_INITIALIZER;   // held by the test: vkAllocateMemory waits
static VkResult d_create(VkDevice d, const VkBufferCreateInfo *i, const VkAllocationCallbacks *a, VkBuffer *o) { (void)d; (void)a; dbuf *b = calloc(1, sizeof *b); b->size = i->size; *o = (VkBuffer)b; return VK_SUCCESS; }
static void d_destroy(VkDevice d, VkBuffer b, const VkAllocationCallbacks *a) { (void)d; (void)a; free((void *)b); }
static void d_req(VkDevice d, VkBuffer b, VkMemoryRequirements *r) { (void)d; *r = (VkMemoryRequirements){((dbuf *)b)->size, 65536, g_bits}; }
static VkResult d_alloc(VkDevice d, const VkMemoryAllocateInfo *i, const VkAllocationCallbacks *a, VkDeviceMemory *o) {
    (void)d; (void)a; int nth = atomic_fetch_add(&g_tries, 1) + 1, r = atomic_load(&g_refuse);
    pthread_mutex_lock(&g_gate); pthread_mutex_unlock(&g_gate);
    if (r > 0) atomic_fetch_sub(&g_refuse, 1);
    if (r || nth == g_refuse_nth || (g_refuse_over && i->allocationSize > g_refuse_over)) return VK_ERROR_OUT_OF_DEVICE_MEMORY;
    char path[] = "device-memory-XXXXXX"; dmem *m = calloc(1, sizeof *m);
    m->fd = mkstemp(path); if (m->fd < 0 || unlink(path) || ftruncate(m->fd, (off_t)i->allocationSize)) abort();
    m->size = i->allocationSize; *o = (VkDeviceMemory)m; atomic_fetch_add(&g_ok, 1); atomic_fetch_add(&g_live, 1); return VK_SUCCESS;
}
static void d_free(VkDevice d, VkDeviceMemory h, const VkAllocationCallbacks *a) { (void)d; (void)a; dmem *m = (dmem *)h; if (m->map) munmap(m->map, m->size); close(m->fd); free(m); atomic_fetch_sub(&g_live, 1); }
static VkResult d_bind(VkDevice d, VkBuffer b, VkDeviceMemory m, VkDeviceSize o) { (void)d; (void)o; ((dbuf *)b)->mem = (dmem *)m; return VK_SUCCESS; }
static VkResult d_map_at(dmem *m, void *at, void **p) {
    if (m->map) abort();   // (one map at a time, as the API has it)
    m->map = mmap(at, m->size, PROT_READ | PROT_WRITE, MAP_SHARED | (at ? MAP_FIXED : 0), m->fd, 0);
    if (m->map == MAP_FAILED) abort();
    *p = m->map; return VK_SUCCESS;
}
static VkResult d_map(VkDevice d, VkDeviceMemory m, VkDeviceSize o, VkDeviceSize n, VkMemoryMapFlags f, void **p) { (void)d; (void)o; (void)n; (void)f; return d_map_at((dmem *)m, NULL, p); }
static VkResult d_map2(VkDevice d, const VkMemoryMapInfoKHR *i, void **p) { (void)d; return d_map_at((dmem *)i->memory, ((const VkMemoryMapPlacedInfoEXT *)i->pNext)->pPlacedAddress, p); }
static void d_unmap(VkDevice d, VkDeviceMemory h) { (void)d; dmem *m = (dmem *)h; munmap(m->map, m->size); m->map = NULL; }
static VkResult d_unmap2(VkDevice d, const VkMemoryUnmapInfoKHR *i) {   // (V.unmap_reserve: the range stays reserved, with no access)
    (void)d; dmem *m = (dmem *)i->memory;
    if (mmap(m->map, m->size, PROT_NONE, MAP_PRIVATE | MAP_ANONYMOUS | MAP_NORESERVE | MAP_FIXED, -1, 0) != m->map) abort();
    m->map = NULL; return VK_SUCCESS;
}
// a driver without placed maps (V.fd_alias): its memory is exported and mapped over the pool
static void d_ext(VkPhysicalDevice d, const VkPhysicalDeviceExternalBufferInfo *i, VkExternalBufferProperties *p) { (void)d; (void)i; p->externalMemoryProperties.externalMemoryFeatures = VK_EXTERNAL_MEMORY_FEATURE_EXPORTABLE_BIT; }
static VkResult d_fd(VkDevice d, const VkMemoryGetFdInfoKHR *i, int *fd) { (void)d; *fd = dup(((dmem *)i->memory)->fd); return VK_SUCCESS; }
static VkResult d_nopool(VkDevice d, const VkCommandPoolCreateInfo *i, const VkAllocationCallbacks *a, VkCommandPool *o) { (void)d; (void)i; (void)a; (void)o; return VK_ERROR_OUT_OF_HOST_MEMORY; }   // (ends the GPU probe of the first placement)

// ---------- The cases ----------
#define CHECK(c, ...) do { if (!(c)) { fprintf(stderr, "FAILED at line %d: ", __LINE__); fprintf(stderr, __VA_ARGS__); fputc('\n', stderr); exit(1); } } while (0)
static const uint64_t MB = 1u << 20;
static int seen(const uint8_t *p, uint64_t n) { return vka_addr((uintptr_t)p, n, NULL, NULL, NULL); }   // the GPU sees [p, p + n)
static uint8_t *pool(uint64_t at, uint64_t size) { uint8_t *p = g_guest + at; for (uint64_t i = 0; i < size; i += MB) p[i + 5] = (uint8_t)(i / MB + 1); gpb_pool_add(p, size); return p; }
static void bytes_kept(const uint8_t *p, uint64_t size) { for (uint64_t i = 0; i < size; i += MB) CHECK(p[i + 5] == (uint8_t)(i / MB + 1), "the pool's bytes at +%llu MiB were lost", (unsigned long long)(i / MB)); }
static void device_holds(const uint8_t *p, uint8_t want) {   // the memory behind the buffer the GPU is given for p has the byte
    VkBuffer b; VkDeviceSize off; uint8_t v = 0;
    msync((void *)((uintptr_t)p & ~(uintptr_t)65535), 65536, MS_SYNC);
    CHECK(vka_addr((uintptr_t)p, 1, &b, &off, NULL) && pread(((dbuf *)b)->mem->fd, &v, 1, (off_t)off) == 1 && v == want, "the GPU's memory has %d, not %d", v, want);
}
static void books(int nlazy, uint64_t lazy_bytes, const char *when) {
    CHECK(atomic_load(&g_nlazy) == nlazy && g_lazy_bytes == lazy_bytes, "%s: %d pools and %llu bytes not placed, not %d and %llu", when, atomic_load(&g_nlazy), (unsigned long long)g_lazy_bytes, nlazy, (unsigned long long)lazy_bytes);
}
// One refusal, then memory again: the same thread asks for the same buffer and no pool is added
static void refused_once(uint64_t size, uint64_t placed) {
    uint8_t *p = pool(0, size), *buf = p + 3 * MB;
    atomic_store(&g_refuse, 1);
    gpb_pool_need(buf, 4096, "a buffer");
    CHECK(!seen(buf, 4096) && g_tries == 1 && !g_ok, "the refused allocation was not the pool's");
    int nlazy = atomic_load(&g_nlazy); uint64_t bytes = g_lazy_bytes; bytes_kept(p, size);
    later(60);
    gpb_pool_need(buf, 4096, "a buffer");
    CHECK(seen(buf, 4096), "60 s after one refused allocation the same ask placed nothing: %d allocation tried in all, the GPU does not see the buffer", g_tries);
    CHECK(g_tries == 2 && g_ok == 1, "%d allocations tried, %d given", g_tries, g_ok);
    CHECK(nlazy == 1 && bytes == size, "after the refusal: %d pools and %llu bytes not placed", nlazy, (unsigned long long)bytes);
    books(size > placed, size - placed, "after the placement"); bytes_kept(p, size); device_holds(p + 3 * MB + 5, 4);
    gpb_pool_del(p);
    books(0, 0, "after the pool is finalized"); bytes_kept(p, size); CHECK(!g_live, "%d allocations left", g_live);
}
// Memory stays short for a minute while a buffer in each of n pools is asked for at every draw (1 ms apart), then comes back
static void short_for_long(int n, uint64_t size) {
    for (int k = 0; k < n; k++) pool(k * size, size);
    atomic_store(&g_refuse, -1);
    for (int i = 0; i < 60000; i++) { for (int k = 0; k < n; k++) gpb_pool_need(g_guest + k * size + 4096, 4096, "a buffer"); later(0.001); }
    CHECK(g_tries > n, "no pool was tried again in 60 s");
    CHECK(g_tries <= n + 20, "%d allocations tried in 60 s for %d pools", g_tries, n);   // (one each at the first ask)
    books(n, n * size, "while memory is short");
    int t = g_tries, ms = 0, left = n; atomic_store(&g_refuse, 0);
    for (; left && ms < 60000; ms++, later(0.001)) { left = 0; for (int k = 0; k < n; k++) { uint8_t *buf = g_guest + k * size + 4096; gpb_pool_need(buf, 4096, "a buffer"); left += !seen(buf, 4096); } }
    CHECK(!left && ms <= 9000, "%d buffers not placed %d ms after memory came back", left, ms);
    CHECK(g_tries == t + n, "%d allocations tried after memory came back", g_tries - t);
    for (int k = 0; k < n; k++) gpb_pool_del(g_guest + k * size);
    books(0, 0, "after the pools are finalized");
}
static uint8_t *g_buf; static _Atomic int g_back;
static void *asker(void *arg) { (void)arg; gpb_pool_need(g_buf, 4096, "a buffer"); atomic_fetch_add(&g_back, 1); return NULL; }
static void *finalizer(void *arg) { gpb_pool_del(arg); atomic_fetch_add(&g_back, 1); return NULL; }

int main(int argc, char **argv) {
    const char *t = argc > 1 ? argv[1] : "";
    alarm(100);   // (a thread nothing wakes ends the test)
    setenv("DM_VK_PLACE_PART_MB", "32", 1);   // pools of 32 MiB and more by parts of 16 MiB (1024 in a game: only the size of the test's pool)
    g_guest = mmap(NULL, GUEST + 65536, PROT_READ | PROT_WRITE, MAP_PRIVATE | MAP_ANONYMOUS | MAP_NORESERVE, -1, 0);
    if (g_guest == MAP_FAILED) return 2;
    g_guest = (uint8_t *)(((uintptr_t)g_guest + 65535) & ~(uintptr_t)65535);
    V.placed = V.placed_range = V.unmap_reserve = 1; V.placed_align = 65536; V.max_alloc = 1u << 30; V.guest_type = 0;
    vk.vkCreateBuffer = d_create; vk.vkDestroyBuffer = d_destroy; vk.vkGetBufferMemoryRequirements = d_req; vk.vkAllocateMemory = d_alloc; vk.vkFreeMemory = d_free;
    vk.vkBindBufferMemory = d_bind; vk.vkMapMemory = d_map; vk.vkUnmapMemory = d_unmap; vk.vkMapMemory2KHR = d_map2; vk.vkUnmapMemory2KHR = d_unmap2;
    if (!strcmp(t, "whole")) refused_once(8 * MB, 8 * MB);
    else if (!strcmp(t, "parts")) refused_once(64 * MB, 16 * MB);
    else if (!strcmp(t, "short")) short_for_long(1, 8 * MB);
    else if (!strcmp(t, "short-parts")) short_for_long(1, 64 * MB);
    else if (!strcmp(t, "short-pools")) short_for_long(24, MB);
    else if (!strcmp(t, "threads")) {   // two threads ask for one pool and a third finalizes it while its allocation is under way, which is then refused: all return
        for (int parts = 0; parts < 2; parts++) {
            uint64_t size = parts ? 64 * MB : 8 * MB; uint8_t *p = pool(0, size); g_buf = p + 3 * MB; pthread_t th[3];
            int before = g_tries; atomic_store(&g_back, 0); atomic_store(&g_refuse, 1); pthread_mutex_lock(&g_gate);
            pthread_create(&th[0], NULL, asker, NULL);
            while (g_tries == before) usleep(1000);
            pthread_create(&th[1], NULL, asker, NULL); pthread_create(&th[2], NULL, finalizer, p);
            usleep(100000); CHECK(!g_back, "a thread did not wait for the placement");
            pthread_mutex_unlock(&g_gate);
            for (int i = 0; i < 3; i++) pthread_join(th[i], NULL);
            CHECK(!seen(g_buf, 4096) && !g_live, "memory left of a pool that is gone"); books(0, 0, "after the pool is finalized");
        }
    } else if (!strcmp(t, "lasting")) {   // no memory type fits the pool: it can never be placed, and the driver is not asked for memory
        uint8_t *p = pool(0, 8 * MB); g_bits = 2;
        for (int i = 0; i < 100; i++) { gpb_pool_need(p, 4096, "a buffer"); later(60); }
        CHECK(!g_tries && !seen(p, 1), "placed in a memory type the buffer does not take"); books(0, 0, "after a failure that lasts");
        gpb_pool_del(p); books(0, 0, "after the pool is finalized");
    } else if (!strcmp(t, "pieces")) {   // a pool larger than one allocation can be goes in pieces of 8 MiB; the second is refused, and only that one is asked for again
        V.max_alloc = g_refuse_over = 8 * MB; g_refuse_nth = 3;   // (the first call is for the whole pool)
        uint8_t *p = pool(0, 24 * MB);
        gpb_pool_need(p, 4096, "a buffer");
        CHECK(g_tries == 4 && g_ok == 2 && seen(p, 8 * MB) && !seen(p + 8 * MB, 1) && seen(p + 16 * MB, 8 * MB), "%d allocations tried, %d given", g_tries, g_ok);
        later(60); gpb_pool_need(p + 9 * MB, 4096, "a buffer");
        CHECK(seen(p + 8 * MB, 8 * MB), "60 s later the refused piece is still not placed"); CHECK(g_tries == 5 && g_ok == 3, "%d allocations tried, %d given", g_tries, g_ok);
        books(0, 0, "after the last piece"); bytes_kept(p, 24 * MB); device_holds(p + 9 * MB + 5, 10);
        gpb_pool_del(p); bytes_kept(p, 24 * MB); CHECK(!g_live, "%d allocations left", g_live);
    } else if (!strcmp(t, "exported")) {
        V.placed = 0; V.fd_alias = 1; V.memp.memoryTypeCount = 1; V.memp.memoryTypes[0].propertyFlags = VK_MEMORY_PROPERTY_HOST_VISIBLE_BIT | VK_MEMORY_PROPERTY_HOST_COHERENT_BIT;
        vk.vkGetPhysicalDeviceExternalBufferProperties = d_ext; vk.vkGetMemoryFdKHR = d_fd; vk.vkCreateCommandPool = d_nopool;
        g_refuse_nth = 3;   // (the probe makes the first two)
        uint8_t *p = pool(0, 8 * MB); gpb_pool_need(p, 4096, "a buffer"); CHECK(g_tries == 3 && !seen(p, 1), "%d allocations tried", g_tries);
        later(60); gpb_pool_need(p, 4096, "a buffer");
        CHECK(seen(p, 8 * MB), "60 s after one refused allocation the same ask placed nothing: the GPU does not see the buffer"); CHECK(g_tries == 4, "%d allocations tried", g_tries);
        books(0, 0, "after the placement"); bytes_kept(p, 8 * MB); device_holds(p + 5, 1); gpb_pool_del(p); bytes_kept(p, 8 * MB); CHECK(!g_live, "%d allocations left", g_live);
    } else if (!strcmp(t, "sizes")) {   // a range too large for the memory there is does not keep a smaller one, refused once, from its turn
        uint8_t *p = pool(0, 64 * MB), *buf = p + 3 * MB; int ms = 0; g_refuse_over = 32 * MB; atomic_store(&g_refuse, 2);
        for (; ms < 60000 && !seen(buf, 4096); ms++) { gpb_pool_need(p, 64 * MB, "the pool"); gpb_pool_need(buf, 4096, "a buffer"); later(0.001); }
        CHECK(seen(buf, 4096) && ms <= 1000, "the smaller range was not placed for %d ms", ms);
    } else return 2;
    puts("ok");
    return 0;
}
'''


@unittest.skipUnless(CC, 'needs a C compiler')
class PoolPlaceRetryTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        tmp = tempfile.TemporaryDirectory(prefix='pool-place-')
        cls.addClassCleanup(tmp.cleanup)
        cls.dir = d = Path(tmp.name)
        # the sources where vka_mem.c's includes expect them, engine/host/plat/plat.h and Android's headers replaced
        for sub in ('gfx/vk_android', 'gfx/nvn', 'host'):
            (d / sub).mkdir(parents=True)
            for h in (ROOT / 'engine' / sub).glob('*.h'):
                shutil.copy(h, d / sub)
        shutil.copy(ROOT / 'engine/gfx/vk_android/vka_mem.c', d / 'gfx/vk_android')
        for name, text in (('host/plat/plat.h', PLAT_H), ('include/android/native_window.h', 'typedef struct ANativeWindow ANativeWindow;\n'),
                           ('include/vulkan/vulkan_android.h', VULKAN_ANDROID_H), ('harness.c', HARNESS)):
            (d / name).parent.mkdir(parents=True, exist_ok=True)
            (d / name).write_text(text)
        shutil.copy(ROOT / 'engine/host/plat/plat_guestmap.h', d / 'host/plat')
        shutil.copy(ROOT / 'engine/peanuts/profile/game_profile_generic.h', d / 'include/game_profile.h')
        cmd = [CC, '-std=gnu11', '-O1', '-g', '-w', '-pthread', '-I', str(d / 'include'), '-I', str(ROOT / 'engine/peanuts/profile'),
               '-I', str(ROOT / 'engine/gfx/nvn/include'), '-I', str(ROOT / 'third_party/vulkan-headers/include'), '-o', str(d / 'harness'), str(d / 'harness.c')]
        r = subprocess.run(cmd, capture_output=True, text=True)
        if r.returncode:
            raise AssertionError(r.stderr[-4000:])

    def run_case(self, name):
        r = subprocess.run([str(self.dir / 'harness'), name], cwd=self.dir, capture_output=True, text=True, timeout=120)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr[-3000:])
        return r

    def test_a_whole_pool_is_placed_after_one_refusal(self):
        self.run_case('whole')

    def test_a_pool_by_parts_is_placed_after_one_refusal(self):
        self.run_case('parts')

    def test_few_tries_while_memory_stays_short(self):
        for case in ('short', 'short-parts', 'short-pools'):
            with self.subTest(case):
                self.run_case(case)

    def test_waiting_threads_return_after_a_refusal(self):
        self.run_case('threads')

    def test_a_failure_that_lasts_is_not_tried_again(self):
        self.run_case('lasting')

    def test_an_exported_pool_is_placed_after_one_refusal(self):
        self.run_case('exported')

    def test_only_the_refused_piece_is_tried_again(self):
        self.run_case('pieces')

    def test_a_large_refusal_does_not_hold_a_small_ask(self):
        self.run_case('sizes')


if __name__ == '__main__':
    unittest.main()
