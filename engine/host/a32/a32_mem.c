/* See a32_mem.h. */
#define _GNU_SOURCE
#include <errno.h>
#include <fcntl.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/mman.h>
#include <unistd.h>
#include "a32_mem.h"

#define TOP 0x100000000ull

static int by_size(const void *a, const void *b) {
    const a32_gap *x = a, *y = b;
    uint32_t sx = x->hi - x->lo, sy = y->hi - y->lo;
    return sx < sy ? 1 : sx > sy ? -1 : (x->lo > y->lo) - (x->lo < y->lo);
}

int a32_mem_gaps(a32_gap *out, int max) {
    FILE *f = fopen("/proc/self/maps", "r");
    if (!f) return 0;
    int n = 0;
    unsigned long long prev = A32_MEM_FLOOR, lo, hi;
    char line[512];
    for (;;) {
        int got = fgets(line, sizeof line, f) && sscanf(line, "%llx-%llx", &lo, &hi) == 2;
        if (!got) lo = hi = TOP;
        if (lo > prev && prev < TOP && n < max) {
            unsigned long long end = lo < TOP ? lo : TOP;
            if (end > prev) out[n++] = (a32_gap){(uint32_t)prev, end == TOP ? 0xFFFFF000u : (uint32_t)end};
        }
        if (hi > prev) prev = hi;
        if (!got || prev >= TOP) break;
    }
    fclose(f);
    qsort(out, (size_t)n, sizeof *out, by_size);
    return n;
}

int a32_mem_drop_sentinel(void) {
    FILE *f = fopen("/proc/self/maps", "r");
    if (!f) return 0;
    char line[512], prot[8]; unsigned long long lo, hi; int is = 0;
    while (!is && fgets(line, sizeof line, f))
        is = sscanf(line, "%llx-%llx %7s", &lo, &hi, prot) == 3 && lo == A32_ART_SENTINEL && hi - lo == (unsigned long long)sysconf(_SC_PAGESIZE) && !strncmp(prot, "---p", 4);
    fclose(f);
    return is && !munmap((void *)(uintptr_t)lo, (size_t)(hi - lo));
}

/* 1 when no page of the range is in memory or swapped out (/proc/self/pagemap: bits 63 and 62) */
static int untouched(uint64_t lo, uint64_t hi) {
    long pg = sysconf(_SC_PAGESIZE); int fd = open("/proc/self/pagemap", O_RDONLY | O_CLOEXEC), clean = fd >= 0;
    uint64_t e[512];
    while (clean && lo < hi) {
        size_t n = (size_t)((hi - lo) / (uint64_t)pg); if (n > 512) n = 512;
        clean = pread(fd, e, n * 8, (off_t)(lo / (uint64_t)pg * 8)) == (ssize_t)(n * 8);
        for (size_t i = 0; clean && i < n; i++) clean = !(e[i] >> 62);
        lo += n * (uint64_t)pg;
    }
    if (fd >= 0) close(fd);
    return clean;
}

int a32_mem_take_los(uint32_t size) {
    a32_gap g[256]; FILE *f;
    if (!a32_mem_gaps(g, 256) || !(f = fopen("/proc/self/maps", "r"))) return 0;
    char line[512]; unsigned long long lo, hi; int is = 0;
    while (!is && fgets(line, sizeof line, f))
        is = sscanf(line, "%llx-%llx", &lo, &hi) == 2 && hi == g[0].lo && strstr(line, "[anon:dalvik-free list large object space]") && hi - lo >= 2ull * size;
    fclose(f);
    return is && untouched(hi - size, hi) && !munmap((void *)(uintptr_t)(hi - size), size);
}

uint32_t a32_mem_reserve(uint32_t size, uint32_t align) {
    if (!size || !align || (align & (align - 1))) return 0;
    for (int tries = 0; tries < 8; tries++) {   /* another thread may map into a range between reading maps and mmap */
        a32_gap g[256];
        int n = a32_mem_gaps(g, 256), raced = 0;
        for (int i = n - 1; i >= 0; i--) {   /* the smallest range it fits in: the largest one is the game's heap */
            uint64_t a = ((uint64_t)g[i].lo + align - 1) & ~(uint64_t)(align - 1);
            if (a + size > g[i].hi) continue;
            void *p = mmap((void *)(uintptr_t)a, size, PROT_NONE, MAP_PRIVATE | MAP_ANONYMOUS | MAP_NORESERVE | MAP_FIXED_NOREPLACE, -1, 0);
            if (p == (void *)(uintptr_t)a) return (uint32_t)a;
            if (p != MAP_FAILED) munmap(p, size);   /* an old kernel without NOREPLACE placed it elsewhere */
            if (p == MAP_FAILED && errno == EEXIST) { raced = 1; break; }
        }
        if (!raced) return 0;
    }
    return 0;
}

int a32_mem_commit(uint32_t addr, uint32_t size, int prot) {
    return mprotect((void *)(uintptr_t)addr, size, prot);
}
