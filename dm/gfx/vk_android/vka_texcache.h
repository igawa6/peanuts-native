// Persistent store for the BC1 / BC3 textures rewritten as ASTC 4x4 (V.bc_astc, a GPU with ASTC but no BC: Mali). PEANUTS: ported from DSR Native's tex_disk_cache (C, pthreads)
//
// vka_astc_convert (vka_astc.cpp) takes the guest's blocks of a level and writes the ASTC blocks; the next run of the game starts the same textures again. With DM_VK_TEX_CACHE=<MiB>
// (restart; default 0: off) every conversion of at least 1 KiB of output is kept on disk, and the next time the same blocks come in (same format, size and bytes) the stored result is
// read back instead of converting again. Whether that is faster than the conversion depends on the phone's storage: ctl stats says how many levels came from the cache.
//
// Files, in $DM_TEMP (no DM_TEMP: off):
//   vk_tex_cache.dat  the converted levels, one after another;
//   vk_tex_cache.idx  a 16-byte header, then one 40-byte entry per level (key, tag, offset, size, checksum of the stored bytes).
// The data is written before its index entry, so a crash leaves only unreferenced bytes. A level read back is checked against its checksum (a bad one is a miss and is forgotten), its
// tag (a second hash of the guest's blocks: a collision of the key alone gives no wrong texture) and its size. Files from another format version, or from a build whose conversion gives
// other bytes (the header holds a hash of a fixed set of converted blocks), are emptied when opened. Writes happen on a background thread; a full cache, a long queue or a failed write
// only stop new levels being stored
#ifndef VKA_TEXCACHE_H
#define VKA_TEXCACHE_H
#include <stddef.h>
#include <stdint.h>
#ifdef __cplusplus
extern "C" {
#endif

// ---- the store itself (no Vulkan: dm/tools tests build it alone) ----
typedef struct vka_tc vka_tc;
typedef struct { uint64_t entries, data_bytes, max_bytes, hits, hit_bytes, misses, corrupt, stored, dropped; } vka_tc_stats;
// Opens (or creates) <dir>/<name>.dat and .idx; NULL when max_bytes is 0, the files cannot be opened or memory is short. codec_rev: another value than the files hold empties them
vka_tc *vka_tc_open(const char *dir, const char *name, uint64_t max_bytes, uint32_t codec_rev);
// Waits for the writer to finish everything queued, stops it and closes the files (tests; the game never closes it)
void vka_tc_close(vka_tc *tc);
void vka_tc_flush(vka_tc *tc);
uint64_t vka_tc_key(uint32_t salt, uint32_t w, uint32_t h, const void *src, size_t n);   // the key of a level: its source bytes with a salt (format) and its size
// Copies the stored level for key into out (exactly bytes long) when its tag (of src) and size match and the checksum holds; 1 on a hit
int vka_tc_lookup(vka_tc *tc, uint64_t key, const void *src, size_t src_n, uint8_t *out, size_t bytes);
// Queues the level for writing (the data is copied; src: what the tag is taken of)
void vka_tc_store(vka_tc *tc, uint64_t key, const void *src, size_t src_n, const uint8_t *data, size_t bytes);
void vka_tc_get_stats(vka_tc *tc, vka_tc_stats *s);

// ---- the game's: DM_VK_TEX_CACHE and DM_TEMP, opened by the first conversion ----
// vka_astc_convert (vka_astc.h) with the cache in front of it when it is on
void vka_astc_convert_cached(int nvn_format, const uint8_t *src, uint8_t *dst, uint32_t bx, uint32_t by);
void vka_texcache_stats(char *b, size_t n);   // one line for ctl stats
#ifdef __cplusplus
}
#endif
#endif
