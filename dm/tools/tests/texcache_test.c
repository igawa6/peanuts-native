// dm/tools/tests/test_texcache.py builds this with dm/gfx/vk_android/vka_texcache.c (-DVKA_TC_TEST) and runs it: the ASTC texture cache's store alone, no Vulkan
#include "../../gfx/vk_android/vka_texcache.h"
#include <assert.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/stat.h>
#include <unistd.h>
#include <fcntl.h>
#define CHECK(c) do { if (!(c)) { fprintf(stderr, "FAIL %s:%d: %s\n", __FILE__, __LINE__, #c); exit(1); } } while (0)

static void fill(uint8_t *p, size_t n, uint32_t seed) { uint32_t x = seed * 2654435761u + 1; for (size_t i = 0; i < n; i++) { x ^= x << 13; x ^= x >> 17; x ^= x << 5; p[i] = (uint8_t)x; } }
static void put(vka_tc *tc, uint32_t seed, size_t sn, size_t dn) {
    uint8_t *src = malloc(sn), *dst = malloc(dn); fill(src, sn, seed); fill(dst, dn, seed + 1000);
    vka_tc_store(tc, vka_tc_key(7, 64, 64, src, sn), src, sn, dst, dn); free(src); free(dst);
}
static int get(vka_tc *tc, uint32_t seed, size_t sn, size_t dn, int *same) {
    uint8_t *src = malloc(sn), *want = malloc(dn), *out = calloc(1, dn); fill(src, sn, seed); fill(want, dn, seed + 1000);
    int r = vka_tc_lookup(tc, vka_tc_key(7, 64, 64, src, sn), src, sn, out, dn); *same = r && !memcmp(out, want, dn);
    int untouched = 1; if (!r) for (size_t i = 0; i < dn; i++) if (out[i]) untouched = 0;   // a miss leaves the destination as it was
    free(src); free(want); free(out); CHECK(untouched); return r;
}
static off_t fsize(const char *p) { struct stat st; return stat(p, &st) ? -1 : st.st_size; }
static void flip(const char *path, off_t at) { int fd = open(path, O_RDWR); CHECK(fd >= 0); uint8_t b; CHECK(pread(fd, &b, 1, at) == 1); b ^= 0x40; CHECK(pwrite(fd, &b, 1, at) == 1); close(fd); }

int main(int argc, char **argv) {
    CHECK(argc == 2); const char *dir = argv[1]; char dat[600], idx[600]; snprintf(dat, sizeof dat, "%s/t.dat", dir); snprintf(idx, sizeof idx, "%s/t.idx", dir);
    int same;
    // run 1: converted levels are stored
    vka_tc *tc = vka_tc_open(dir, "t", 64u << 20, 1); CHECK(tc);
    for (uint32_t s = 0; s < 40; s++) put(tc, s, 8192, 16384 + s * 16);
    put(tc, 1, 8192, 16384 + 16);                     // the same level twice: kept once
    vka_tc_flush(tc);
    vka_tc_stats st; vka_tc_get_stats(tc, &st); CHECK(st.entries == 40 && st.stored == 40);
    for (uint32_t s = 0; s < 40; s++) { CHECK(get(tc, s, 8192, 16384 + s * 16, &same) && same); }
    CHECK(!get(tc, 999, 8192, 16384, &same));          // never stored
    { uint8_t *src = malloc(8192), out[16384 + 16]; fill(src, 8192, 3); uint64_t k = vka_tc_key(7, 64, 64, src, 8192);
      CHECK(!vka_tc_lookup(tc, k, src, 8192, out, 16384 + 3 * 16 + 16));   // another size: a miss
      src[5] ^= 1; CHECK(!vka_tc_lookup(tc, k, src, 8192, out, 16384 + 3 * 16));   // the key of the unchanged blocks with changed blocks: the tag differs
      free(src); }
    vka_tc_close(tc);
    // run 2: read back from disk
    tc = vka_tc_open(dir, "t", 64u << 20, 1); CHECK(tc);
    vka_tc_get_stats(tc, &st); CHECK(st.entries == 40);
    for (uint32_t s = 0; s < 40; s++) { CHECK(get(tc, s, 8192, 16384 + s * 16, &same) && same); }
    vka_tc_close(tc);
    // a corrupt byte in the data: a miss, once; the level can be stored again afterwards
    flip(dat, 5);   // inside level 0
    tc = vka_tc_open(dir, "t", 64u << 20, 1); CHECK(tc);
    CHECK(!get(tc, 0, 8192, 16384, &same)); vka_tc_get_stats(tc, &st); CHECK(st.corrupt == 1);
    CHECK(!get(tc, 0, 8192, 16384, &same)); vka_tc_get_stats(tc, &st); CHECK(st.corrupt == 1);   // forgotten: not read again
    CHECK(get(tc, 1, 8192, 16384 + 16, &same) && same);                                           // the others are fine
    put(tc, 0, 8192, 16384); vka_tc_flush(tc); CHECK(get(tc, 0, 8192, 16384, &same) && same);
    vka_tc_close(tc);
    tc = vka_tc_open(dir, "t", 64u << 20, 1); CHECK(tc); CHECK(get(tc, 0, 8192, 16384, &same) && same); vka_tc_close(tc);   // and it is there in the next run too
    // the data file cut short: the levels past the cut are gone, the others stay, and new ones still go in
    off_t full = fsize(dat); CHECK(truncate(dat, full / 2) == 0);
    tc = vka_tc_open(dir, "t", 64u << 20, 1); CHECK(tc);
    int have = 0; for (uint32_t s = 0; s < 40; s++) { if (get(tc, s, 8192, 16384 + s * 16, &same)) { CHECK(same); have++; } }
    CHECK(have > 5 && have < 40);
    put(tc, 100, 8192, 20000); vka_tc_flush(tc); CHECK(get(tc, 100, 8192, 20000, &same) && same);
    vka_tc_close(tc);
    // the index cut in the middle of an entry
    CHECK(truncate(idx, fsize(idx) - 17) == 0);
    tc = vka_tc_open(dir, "t", 64u << 20, 1); CHECK(tc); CHECK(fsize(idx) % 40 == 16); CHECK(!get(tc, 100, 8192, 20000, &same));   // (the cut entry is gone)
    vka_tc_close(tc);
    // another codec revision: emptied
    tc = vka_tc_open(dir, "t", 64u << 20, 2); CHECK(tc); vka_tc_get_stats(tc, &st); CHECK(st.entries == 0 && st.data_bytes == 0); CHECK(!get(tc, 3, 8192, 16384 + 48, &same));
    // a damaged header: emptied
    put(tc, 5, 8192, 16384); vka_tc_flush(tc); vka_tc_close(tc);
    flip(idx, 1);
    tc = vka_tc_open(dir, "t", 64u << 20, 2); CHECK(tc); vka_tc_get_stats(tc, &st); CHECK(st.entries == 0); vka_tc_close(tc);
    // a full cache stores nothing more and says so in its numbers
    tc = vka_tc_open(dir, "t", 40000, 2); CHECK(tc);
    for (uint32_t s = 0; s < 10; s++) put(tc, s, 8192, 16384);
    vka_tc_flush(tc); vka_tc_get_stats(tc, &st); CHECK(st.stored == 2 && st.dropped == 8); vka_tc_close(tc);
    // off: no size, or a directory that is not there
    CHECK(!vka_tc_open(dir, "t", 0, 2)); CHECK(!vka_tc_open("/nonexistent-dir-xyz", "t", 1 << 20, 2));
    // many threads at once
    tc = vka_tc_open(dir, "m", 64u << 20, 3); CHECK(tc);
    for (uint32_t s = 0; s < 300; s++) put(tc, s, 4096, 8192 + (s % 7) * 16);
    vka_tc_flush(tc); for (uint32_t s = 0; s < 300; s++) { CHECK(get(tc, s, 4096, 8192 + (s % 7) * 16, &same) && same); }
    vka_tc_close(tc);
    puts("texcache ok");
    return 0;
}
