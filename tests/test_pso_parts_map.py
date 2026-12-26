"""The start reads the shader parts cache whatever its size (vka_pso.c pcl_open): one over 1024 MiB was refused, so every start prepared every program again."""
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]

HARNESS = r'''
#include <assert.h>
#include <errno.h>
#include <fcntl.h>
#include <pthread.h>
#include <stdatomic.h>
#include <stddef.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/mman.h>
#include <sys/stat.h>
#include <unistd.h>

// The Vulkan side: one device, and a driver that looks at the first and the last bytes it is given, during the call only
#define VK_UUID_SIZE 16
#define VK_NULL_HANDLE NULL
#define VK_STRUCTURE_TYPE_PIPELINE_CACHE_CREATE_INFO 17
#define VK_PIPELINE_CACHE_HEADER_VERSION_ONE 1
typedef int VkResult;
typedef void *VkPipelineCache;
typedef struct { int sType; size_t initialDataSize; const void *pInitialData; } VkPipelineCacheCreateInfo;
static struct { int gpl; void *dev; struct { uint32_t vendorID, deviceID; uint8_t pipelineCacheUUID[VK_UUID_SIZE]; } props; } V = {1, NULL, {0x13b5, 0xd8300000, "fifteen letters"}};
static int creates, refuse, fail_map, red, said; static size_t given, live; static uint8_t last; static const uint8_t *mapped;
static VkResult create_cache(void *dev, const VkPipelineCacheCreateInfo *ci, const void *alloc, VkPipelineCache *out) {
    static int handle; (void)dev; (void)alloc; creates++;
    if (ci->initialDataSize) {
        const uint8_t *d = ci->pInitialData;
        assert(!memcmp(d + 16, V.props.pipelineCacheUUID, VK_UUID_SIZE)); last = d[ci->initialDataSize - 1];
        if (refuse) return -1;
    }
    given = ci->initialDataSize; *out = &handle;
    return 0;
}
static struct {
    VkResult (*vkCreatePipelineCache)(void *, const VkPipelineCacheCreateInfo *, const void *, VkPipelineCache *);
    VkResult (*vkMergePipelineCaches)(void *, VkPipelineCache, uint32_t, const VkPipelineCache *);
    void (*vkDestroyPipelineCache)(void *, VkPipelineCache, const void *);
} vk = {create_cache, NULL, NULL};
static void *map_file(void *a, size_t n, int prot, int fl, int fd, off_t off) {
    if (fail_map) { errno = ENOMEM; return MAP_FAILED; }
    assert(prot == PROT_READ);   // nothing may write to the player's file
    void *p = mmap(a, n, prot, fl, fd, off); if (p != MAP_FAILED) { live += n; mapped = p; }
    return p;
}
static int unmap_file(void *a, size_t n) { assert(a == mapped && n == live); live -= n; return munmap(a, n); }

// The rest of vka_pso.c that pcl_open asks
#define VKA_ENV(name, fallback) (fallback)
#define VLOG(...) (said++, fprintf(stderr, __VA_ARGS__), fputc('\n', stderr))
#define VRED_ONCE(...) (red++, fprintf(stderr, "[RED] " __VA_ARGS__), fputc('\n', stderr))
#define DM_GAME_DEPTH_MODE 0
enum { LIB = 42 };
static char g_pc_path[64] = "pc.bin", g_pw_path[64] = "pc.keys";
static VkPipelineCache g_pcl; static _Atomic uint64_t g_pcl_made;
static uint64_t vka_shader_lib_id(void) { return LIB; }
static int prep_full(void) { return 1; }
static int prep_depth_list(void) { return -1; }
static int prep_depth_seed(void) { return -1; }
static size_t vkpc_drop_cover(uint8_t *d, size_t n, size_t *ncps) { (void)d; *ncps = 0; return n; }
static uint64_t fnv(const void *p, size_t n, uint64_t h) {
    const uint8_t *b = p;
    for (size_t i = 0; i < n; i++) { h ^= b[i]; h *= 1099511628211ull; }
    return h;
}
#define mmap map_file
#define munmap unmap_file
RECORDS
LISTS
READERS
PCL_OPEN
#undef mmap
#undef munmap

static void put(const char *path, const void *d, size_t n) { FILE *f = fopen(path, "wb"); assert(f); assert(fwrite(d, 1, n, f) == n); assert(!fclose(f)); }
static void parts(off_t size, uint32_t vendor) {   // a header, a hole, one last byte: no disk space whatever the size
    uint32_t h[4] = {32, VK_PIPELINE_CACHE_HEADER_VERSION_ONE, vendor, V.props.deviceID}; uint8_t end = 0x5a;
    int fd = open("pc.bin.parts", O_RDWR | O_CREAT | O_TRUNC, 0600); assert(fd >= 0);
    assert(pwrite(fd, h, 16, 0) == 16 && pwrite(fd, V.props.pipelineCacheUUID, 16, 16) == 16);
    assert(!ftruncate(fd, size)); if (size > 32) assert(pwrite(fd, &end, 1, size - 1) == 1);
    close(fd);
}
int main(int argc, char **argv) {
    assert(argc == 2); const char *c = argv[1];
#define IS(name) (!strcmp(c, name))
    const off_t MIB = 1 << 20; off_t size = MIB; uint64_t lib = LIB; int stamped = 1;
    if (IS("over the old limit") || IS("another driver's") || IS("another library's, large") || IS("no stamp, large")) size = 1025 * MIB;
    if (IS("cut off")) size = 20;
    if (IS("empty")) size = 0;
    if (IS("another library's") || IS("another library's, large")) lib = LIB + 1;
    if (IS("no stamp, large") || IS("no file")) stamped = 0;
    fail_map = IS("not mapped"); refuse = IS("refused");
    // three pairs of the profile and two programs the game set, all of them prepared by the run before, as the stamp says
    uint8_t pairs[48]; for (int i = 0; i < 48; i++) pairs[i] = (uint8_t)(i + 1);
    prec learned[2]; memset(learned, 0, sizeof learned);
    for (int i = 0; i < 2; i++) { learned[i].n = 2; learned[i].samples = 1; learned[i].md[0][0] = (uint8_t)(0xa0 + i); }
    put("game.pairs", pairs, sizeof pairs); put("pc.keys.programs2", learned, sizeof learned); setenv("DM_PROFILE_PAIRS", "game.pairs", 1);
    pstamp st = {PSTAMP_MAGIC, lib, fnv(pairs, sizeof pairs, 1469598103934665603ull), 3, 2, 1, 2 | PSTAMP_LM_SET};
    if (stamped) put("pc.bin.parts.done", &st, sizeof st);
    if (!IS("no file")) parts(size, IS("another driver's") ? 0x5143 : V.props.vendorID);

    int fd = dup(0); close(fd);
    pcl_open();
    int fd2 = dup(0); close(fd2);
    unsigned np = atomic_load(&g_pairs_done), nl = atomic_load(&g_learn_done);
    fprintf(stderr, "%s: %zu of %lld bytes given to the driver, %u + %u programs prepared, %d creates, %d red\n", c, given, (long long)size, np, nl, creates, red);
    assert(g_pcl && g_npairs == 3 && g_nlearn == 2);
    assert(!live && fd == fd2);   // no mapping and no descriptor left
    if (IS("over the old limit") || IS("small")) assert(given == (size_t)size && last == 0x5a && np == 3 && nl == 2 && creates == 1 && !red);
    else if (IS("another library's")) assert(given == (size_t)size && !np && !nl && !red);   // kept, its lists walked again
    else assert(!given && !np && !nl);   // started empty: everything is prepared again
    if (IS("cut off") || IS("empty") || IS("not mapped")) assert(red == 1);   // and said
    else assert(!red);
    if (IS("refused")) assert(creates == 2);
    return 0;
}
'''
CASES = ('over the old limit', 'small', "another library's", "another library's, large", 'no stamp, large', "another driver's", 'cut off', 'empty', 'not mapped', 'refused', 'no file')


def cut(source, start, end):
    at = source.index(start)
    return source[at:source.index(end, at)]


class PartsCacheRead(unittest.TestCase):
    @unittest.skipUnless(shutil.which('cc'), 'C compiler required')
    def test_read_at_the_start(self):
        source = (ROOT / 'engine/gfx/vk_android/vka_pso.c').read_text(encoding='utf-8')
        code = {'RECORDS': cut(source, 'typedef struct { uint8_t md[6][8];', 'static _Atomic uint64_t g_pp_made'),
                'LISTS': cut(source, 'static uint64_t prec_hash(', 'static void *pl_slurp(const char *path, size_t *n) {'),
                'READERS': cut(source, 'static void *pl_slurp(const char *path, size_t *n) {', "// The shader parts' cache, the profile's pairs"),
                'PCL_OPEN': cut(source, 'static void pcl_open(void) {', "// The shader parts' cache, its stamp")}
        text = HARNESS
        for name, body in code.items():
            text = text.replace(f'\n{name}\n', f'\n{body}\n')
        with tempfile.TemporaryDirectory(prefix='peanuts-parts-map-') as td:
            src, exe = Path(td) / 'parts.c', Path(td) / 'parts'
            src.write_text(text, encoding='utf-8')
            subprocess.run(['cc', '-std=gnu11', '-Wall', '-Werror', '-Wno-unused', '-pthread', '-fsanitize=address,undefined', str(src), '-o', str(exe)], check=True)
            for i, case in enumerate(CASES):
                work = Path(td) / str(i)
                work.mkdir()
                with self.subTest(case):
                    r = subprocess.run([str(exe), case], cwd=work, capture_output=True, text=True)
                    self.assertEqual(r.returncode, 0, r.stderr)
                shutil.rmtree(work)   # (the large ones are holes, and gone at once)


if __name__ == '__main__':
    unittest.main()
