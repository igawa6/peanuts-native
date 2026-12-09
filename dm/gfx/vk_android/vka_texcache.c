// See vka_texcache.h. PEANUTS: ported from DSR Native's tex_disk_cache.cpp
#ifndef _GNU_SOURCE
#define _GNU_SOURCE
#endif
#include "vka_texcache.h"
#include <errno.h>
#include <fcntl.h>
#include <pthread.h>
#include <stdatomic.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/stat.h>
#include <unistd.h>
#ifdef VKA_TC_TEST
#define VLOG(...) do { fprintf(stderr, "[texcache] " __VA_ARGS__); fputc('\n', stderr); } while (0)
#else
#include "vka.h"
#include "vka_astc.h"
#endif

#define TC_MAGIC 0x31435456u        // "VTC1"
#define TC_FORMAT 1u
#define TC_HEADER 16u
#define TC_ENTRY 40u
#define TC_MAX_LEVEL ((size_t)32 << 20)       // a converted level larger than this is not stored
#define TC_MAX_PENDING ((uint64_t)64 << 20)   // queued for writing; beyond this (or TC_MAX_QUEUE levels) new levels are dropped
#define TC_MAX_QUEUE 512
#define TC_MAX_INDEX ((uint64_t)128 << 20)    // an index file larger than this is taken as damaged
#define TC_BATCH ((size_t)8 << 20)            // the writer takes about this much per round
#define TC_TAG_SEED 0x6a09e667f3bcc909ull
#define TC_SUM_SEED 0xbb67ae8584caa73bull
#define TC_KEY_SEED 0x3c6ef372fe94f82bull

typedef struct { uint64_t key, tag, offset; uint32_t size, pad; uint64_t checksum; } tc_entry;   // TC_ENTRY bytes, as in the file (little endian: the files are not moved between machines)
_Static_assert(sizeof(tc_entry) == TC_ENTRY, "tc_entry is the index file's entry");
typedef struct tc_item { struct tc_item *next; uint64_t key, tag; size_t n; uint8_t *d; } tc_item;

struct vka_tc {
    int data_fd, idx_fd;
    uint64_t max_bytes;
    uint32_t codec_rev;
    char data_path[512];
    pthread_mutex_t m;                 // everything below up to th
    pthread_cond_t cv, idle;
    tc_entry *tab; uint8_t *used; size_t cap, count;   // the index: open addressing on key, size 0 = forgotten (bad checksum)
    tc_item *head, *tail; size_t pending_n; uint64_t pending_bytes;
    uint64_t data_end, idx_end;
    int stop, writing, full_logged, th_started;
    pthread_t th;
    atomic_int writes_ok;
    atomic_ullong hits, hit_bytes, misses, corrupt, stored, dropped;
};

// Two-lane multiply / xor-shift hash with a murmur-style final mix. Not cryptographic: it guards against bit rot, torn writes and accidental collisions
static uint64_t hash64(const void *data, size_t n, uint64_t seed) {
    const uint8_t *p = data;
    uint64_t a = seed ^ ((uint64_t)n * 0x9E3779B97F4A7C15ull), b = ~seed;
    size_t i = 0;
    for (; i + 16 <= n; i += 16) {
        uint64_t x, y; memcpy(&x, p + i, 8); memcpy(&y, p + i + 8, 8);
        a = (a ^ x) * 0xFF51AFD7ED558CCDull; a ^= a >> 29;
        b = (b ^ y) * 0xC4CEB9FE1A85EC53ull; b ^= b >> 31;
        a += b;
    }
    if (i + 8 <= n) { uint64_t x; memcpy(&x, p + i, 8); a = (a ^ x) * 0xFF51AFD7ED558CCDull; a ^= a >> 29; i += 8; }
    if (i < n) { uint64_t t = 0; memcpy(&t, p + i, n - i); b = (b ^ t) * 0xC4CEB9FE1A85EC53ull; b ^= b >> 31; }
    uint64_t h = a ^ (b * 0x9E3779B97F4A7C15ull);
    h ^= h >> 33; h *= 0xFF51AFD7ED558CCDull; h ^= h >> 33; h *= 0xC4CEB9FE1A85EC53ull; h ^= h >> 33;
    return h;
}
uint64_t vka_tc_key(uint32_t salt, uint32_t w, uint32_t h, const void *src, size_t n) {
    return hash64(src, n, TC_KEY_SEED ^ ((uint64_t)salt << 40) ^ ((uint64_t)w << 20) ^ (uint64_t)h);
}

static int pread_all(int fd, void *buf, size_t n, uint64_t off) {
    uint8_t *p = buf; size_t got = 0;
    while (got < n) { ssize_t r = pread(fd, p + got, n - got, (off_t)(off + got)); if (r < 0 && errno == EINTR) continue; if (r <= 0) return 0; got += (size_t)r; }
    return 1;
}
static int pwrite_all(int fd, const void *buf, size_t n, uint64_t off) {
    const uint8_t *p = buf; size_t put = 0;
    while (put < n) { ssize_t r = pwrite(fd, p + put, n - put, (off_t)(off + put)); if (r < 0 && errno == EINTR) continue; if (r <= 0) return 0; put += (size_t)r; }
    return 1;
}
static int trunc_to(int fd, uint64_t n) { return ftruncate(fd, (off_t)n) == 0; }

// ---- the in-memory index (tc->m held) ----
static size_t slot_of(const vka_tc *tc, uint64_t key) { return (size_t)((key * 0x9E3779B97F4A7C15ull) >> 20) & (tc->cap - 1); }
static tc_entry *idx_find(vka_tc *tc, uint64_t key) {
    if (!tc->cap) return NULL;
    for (size_t i = slot_of(tc, key), n = 0; n < tc->cap && tc->used[i]; i = (i + 1) & (tc->cap - 1), n++) if (tc->tab[i].key == key) return &tc->tab[i];
    return NULL;
}
static int idx_grow(vka_tc *tc) {
    size_t ncap = tc->cap ? tc->cap * 2 : 1024;
    tc_entry *nt = calloc(ncap, sizeof *nt); uint8_t *nu = calloc(ncap, 1);
    if (!nt || !nu) { free(nt); free(nu); return 0; }
    tc_entry *ot = tc->tab; uint8_t *ou = tc->used; size_t oc = tc->cap;
    tc->tab = nt; tc->used = nu; tc->cap = ncap; tc->count = 0;
    for (size_t i = 0; i < oc; i++) if (ou[i]) { size_t j = slot_of(tc, ot[i].key); while (tc->used[j]) j = (j + 1) & (ncap - 1); tc->tab[j] = ot[i]; tc->used[j] = 1; tc->count++; }
    free(ot); free(ou);
    return 1;
}
static int idx_put(vka_tc *tc, const tc_entry *e) {   // a later entry for a key replaces the earlier one
    tc_entry *old = idx_find(tc, e->key);
    if (old) { *old = *e; return 1; }
    if ((tc->count + 1) * 2 > tc->cap && !idx_grow(tc)) return 0;
    size_t j = slot_of(tc, e->key); while (tc->used[j]) j = (j + 1) & (tc->cap - 1);
    tc->tab[j] = *e; tc->used[j] = 1; tc->count++;
    return 1;
}

// Reads the index. Anything that does not match this build (format, codec) or looks damaged empties both files: a cache is only worth what it gets back
static void load_index(vka_tc *tc) {
    struct stat ist, dst; memset(&ist, 0, sizeof ist); memset(&dst, 0, sizeof dst);
    fstat(tc->idx_fd, &ist); fstat(tc->data_fd, &dst);
    uint64_t idx_size = (uint64_t)ist.st_size, data_size = (uint64_t)dst.st_size;
    int fresh = 1; uint32_t hdr[4] = {0};
    if (idx_size >= TC_HEADER && idx_size <= TC_MAX_INDEX && pread_all(tc->idx_fd, hdr, sizeof hdr, 0) && hdr[0] == TC_MAGIC && hdr[1] == TC_FORMAT && hdr[2] == tc->codec_rev && hdr[3] == TC_ENTRY) fresh = 0;
    if (fresh) {
        if (idx_size || data_size) VLOG("texture cache: another version or damaged, starting empty");
        if (!trunc_to(tc->data_fd, 0) || !trunc_to(tc->idx_fd, 0)) atomic_store(&tc->writes_ok, 0);
        const uint32_t h[4] = {TC_MAGIC, TC_FORMAT, tc->codec_rev, TC_ENTRY};
        if (!pwrite_all(tc->idx_fd, h, sizeof h, 0)) atomic_store(&tc->writes_ok, 0);
        tc->data_end = 0; tc->idx_end = TC_HEADER;
        return;
    }
    size_t n = (size_t)((idx_size - TC_HEADER) / TC_ENTRY);
    tc_entry *ents = n ? malloc(n * sizeof *ents) : NULL;
    if (n && (!ents || !pread_all(tc->idx_fd, ents, n * TC_ENTRY, TC_HEADER))) {
        VLOG("texture cache: index unreadable, starting empty");
        free(ents);
        if (!trunc_to(tc->data_fd, 0) || !trunc_to(tc->idx_fd, TC_HEADER)) atomic_store(&tc->writes_ok, 0);
        tc->data_end = 0; tc->idx_end = TC_HEADER;
        return;
    }
    uint64_t dropped = 0;
    for (size_t i = 0; i < n; i++) {
        const tc_entry *e = &ents[i];
        if (e->size == 0 || e->size > TC_MAX_LEVEL || e->offset > data_size || e->size > data_size - e->offset) { dropped++; continue; }   // its data never reached the file (a crash, a cut file)
        if (!idx_put(tc, e)) break;
    }
    free(ents);
    tc->idx_end = TC_HEADER + (uint64_t)n * TC_ENTRY;
    if (idx_size != tc->idx_end && !trunc_to(tc->idx_fd, tc->idx_end)) atomic_store(&tc->writes_ok, 0);   // a half-written last entry goes
    tc->data_end = data_size;
    if (dropped) VLOG("texture cache: %llu index entries point outside the data file", (unsigned long long)dropped);
}

static void *writer_main(void *arg) {
    vka_tc *tc = arg;
    pthread_mutex_lock(&tc->m);
    for (;;) {
        while (!tc->stop && !tc->head) pthread_cond_wait(&tc->cv, &tc->m);
        if (!tc->head) { if (tc->stop) break; continue; }
        if (!atomic_load(&tc->writes_ok)) {   // an earlier write failed: what is queued is discarded
            while (tc->head) { tc_item *it = tc->head; tc->head = it->next; free(it->d); free(it); }
            tc->tail = NULL; tc->pending_n = 0; tc->pending_bytes = 0;
            pthread_cond_broadcast(&tc->idle);
            continue;
        }
        tc_item *batch = tc->head, *last = batch; size_t bn = 1, bytes = batch->n;
        while (last->next && bytes < TC_BATCH) { last = last->next; bn++; bytes += last->n; }
        tc->head = last->next; if (!tc->head) tc->tail = NULL;
        last->next = NULL;
        tc->writing = 1;
        uint64_t off = tc->data_end, idx_off = tc->idx_end;
        pthread_mutex_unlock(&tc->m);

        tc_entry *ents = malloc(bn * sizeof *ents); int ok = ents != NULL; size_t ne = 0;
        for (tc_item *it = batch; ok && it; it = it->next) {
            if (!pwrite_all(tc->data_fd, it->d, it->n, off)) { ok = 0; break; }
            ents[ne++] = (tc_entry){it->key, it->tag, off, (uint32_t)it->n, 0, hash64(it->d, it->n, TC_SUM_SEED)};
            off += it->n;
        }
        if (ok && !pwrite_all(tc->idx_fd, ents, ne * TC_ENTRY, idx_off)) ok = 0;   // the index after the data: an entry never points at bytes that are not in the file

        pthread_mutex_lock(&tc->m);
        if (ok) {
            for (size_t i = 0; i < ne; i++) idx_put(tc, &ents[i]);
            tc->data_end = off; tc->idx_end = idx_off + (uint64_t)ne * TC_ENTRY;
            atomic_fetch_add(&tc->stored, ne);
        } else {
            atomic_store(&tc->writes_ok, 0);
            VLOG("texture cache: write failed (errno %d): no more levels are stored this run", errno);
            (void)!trunc_to(tc->data_fd, tc->data_end); (void)!trunc_to(tc->idx_fd, tc->idx_end);   // best effort: back to the last good state
        }
        free(ents);
        for (tc_item *it = batch; it;) { tc_item *nx = it->next; tc->pending_n--; tc->pending_bytes -= it->n; free(it->d); free(it); it = nx; }
        tc->writing = 0;
        pthread_cond_broadcast(&tc->idle);
    }
    pthread_mutex_unlock(&tc->m);
    return NULL;
}

vka_tc *vka_tc_open(const char *dir, const char *name, uint64_t max_bytes, uint32_t codec_rev) {
    if (!dir || !*dir || !name || !max_bytes) return NULL;
    vka_tc *tc = calloc(1, sizeof *tc);
    if (!tc) return NULL;
    tc->data_fd = tc->idx_fd = -1; tc->max_bytes = max_bytes; tc->codec_rev = codec_rev; atomic_init(&tc->writes_ok, 1);
    char ip[520];
    if (snprintf(tc->data_path, sizeof tc->data_path, "%s/%s.dat", dir, name) >= (int)sizeof tc->data_path || snprintf(ip, sizeof ip, "%s/%s.idx", dir, name) >= (int)sizeof ip) { free(tc); return NULL; }
    tc->data_fd = open(tc->data_path, O_RDWR | O_CREAT | O_CLOEXEC, 0664);
    tc->idx_fd = open(ip, O_RDWR | O_CREAT | O_CLOEXEC, 0664);
    if (tc->data_fd < 0 || tc->idx_fd < 0) {
        VLOG("texture cache: cannot open the files in %s (errno %d): off", dir, errno);
        if (tc->data_fd >= 0) close(tc->data_fd);
        if (tc->idx_fd >= 0) close(tc->idx_fd);
        free(tc); return NULL;
    }
    pthread_mutex_init(&tc->m, NULL); pthread_cond_init(&tc->cv, NULL); pthread_cond_init(&tc->idle, NULL);
    load_index(tc);
    if (pthread_create(&tc->th, NULL, writer_main, tc) == 0) tc->th_started = 1; else atomic_store(&tc->writes_ok, 0);   // (no writer: the cache is read-only)
    VLOG("texture cache: %zu levels, %.0f MB of %.0f MB used (%s)", tc->count, (double)tc->data_end / 1048576.0, (double)max_bytes / 1048576.0, dir);
    return tc;
}

void vka_tc_flush(vka_tc *tc) {
    if (!tc) return;
    pthread_mutex_lock(&tc->m);
    while ((tc->head || tc->writing) && tc->th_started) pthread_cond_wait(&tc->idle, &tc->m);
    pthread_mutex_unlock(&tc->m);
}

void vka_tc_close(vka_tc *tc) {
    if (!tc) return;
    pthread_mutex_lock(&tc->m); tc->stop = 1; pthread_cond_broadcast(&tc->cv); pthread_mutex_unlock(&tc->m);
    if (tc->th_started) pthread_join(tc->th, NULL);
    while (tc->head) { tc_item *it = tc->head; tc->head = it->next; free(it->d); free(it); }
    close(tc->data_fd); close(tc->idx_fd);
    pthread_mutex_destroy(&tc->m); pthread_cond_destroy(&tc->cv); pthread_cond_destroy(&tc->idle);
    free(tc->tab); free(tc->used); free(tc);
}

int vka_tc_lookup(vka_tc *tc, uint64_t key, const void *src, size_t src_n, uint8_t *out, size_t bytes) {
    if (!tc || !bytes) return 0;
    tc_entry e; int found = 0;
    pthread_mutex_lock(&tc->m);
    const tc_entry *p = idx_find(tc, key);
    if (p && p->size == bytes) { e = *p; found = 1; }
    pthread_mutex_unlock(&tc->m);
    if (!found || hash64(src, src_n, TC_TAG_SEED) != e.tag) { atomic_fetch_add(&tc->misses, 1); return 0; }   // (the tag is only taken of a level the index knows)
    // read into ordinary memory and verify before touching out: the caller's destination may be memory the GPU reads, which is slow to read back
    static _Thread_local uint8_t *buf; static _Thread_local size_t cap;
    if (cap < bytes) { uint8_t *nb = realloc(buf, bytes); if (!nb) { atomic_fetch_add(&tc->misses, 1); return 0; } buf = nb; cap = bytes; }
    if (!pread_all(tc->data_fd, buf, bytes, e.offset) || hash64(buf, bytes, TC_SUM_SEED) != e.checksum) {
        atomic_fetch_add(&tc->corrupt, 1);
        pthread_mutex_lock(&tc->m);
        tc_entry *q = idx_find(tc, key);
        if (q && q->offset == e.offset) q->size = 0;   // forgotten: a later store of the key replaces it
        pthread_mutex_unlock(&tc->m);
        return 0;
    }
    memcpy(out, buf, bytes);
    atomic_fetch_add(&tc->hits, 1); atomic_fetch_add(&tc->hit_bytes, bytes);
    return 1;
}

void vka_tc_store(vka_tc *tc, uint64_t key, const void *src, size_t src_n, const uint8_t *data, size_t bytes) {
    if (!tc || !atomic_load(&tc->writes_ok) || !bytes || bytes > TC_MAX_LEVEL) return;
    uint64_t tag = hash64(src, src_n, TC_TAG_SEED);
    pthread_mutex_lock(&tc->m);
    const tc_entry *p = idx_find(tc, key);
    int have = p && p->size == bytes && p->tag == tag;
    for (const tc_item *it = tc->head; it && !have; it = it->next) if (it->key == key && it->tag == tag) have = 1;   // (queued already)
    if (have) { pthread_mutex_unlock(&tc->m); return; }
    if (tc->data_end + tc->pending_bytes + bytes > tc->max_bytes) {
        if (!tc->full_logged) { tc->full_logged = 1; VLOG("texture cache full (%.0f MB): new levels are not stored (delete %s to start over)", (double)tc->max_bytes / 1048576.0, tc->data_path); }
        atomic_fetch_add(&tc->dropped, 1); pthread_mutex_unlock(&tc->m); return;
    }
    if (tc->pending_bytes + bytes > TC_MAX_PENDING || tc->pending_n >= TC_MAX_QUEUE) { atomic_fetch_add(&tc->dropped, 1); pthread_mutex_unlock(&tc->m); return; }
    tc->pending_n++; tc->pending_bytes += bytes;   // reserved before the copy, which is made outside the lock
    pthread_mutex_unlock(&tc->m);
    tc_item *it = malloc(sizeof *it); uint8_t *d = malloc(bytes);
    if (!it || !d) {
        free(it); free(d);
        pthread_mutex_lock(&tc->m); tc->pending_n--; tc->pending_bytes -= bytes; pthread_mutex_unlock(&tc->m);
        atomic_fetch_add(&tc->dropped, 1); return;
    }
    memcpy(d, data, bytes);
    *it = (tc_item){NULL, key, tag, bytes, d};
    pthread_mutex_lock(&tc->m);
    if (tc->tail) tc->tail->next = it; else tc->head = it;
    tc->tail = it;
    pthread_cond_signal(&tc->cv);
    pthread_mutex_unlock(&tc->m);
}

void vka_tc_get_stats(vka_tc *tc, vka_tc_stats *s) {
    memset(s, 0, sizeof *s);
    if (!tc) return;
    pthread_mutex_lock(&tc->m); s->entries = tc->count; s->data_bytes = tc->data_end; pthread_mutex_unlock(&tc->m);
    s->max_bytes = tc->max_bytes; s->hits = atomic_load(&tc->hits); s->hit_bytes = atomic_load(&tc->hit_bytes); s->misses = atomic_load(&tc->misses);
    s->corrupt = atomic_load(&tc->corrupt); s->stored = atomic_load(&tc->stored); s->dropped = atomic_load(&tc->dropped);
}

#ifndef VKA_TC_TEST
// ---- the game's cache ----
static vka_tc *g_tc; static pthread_once_t g_once = PTHREAD_ONCE_INIT; static int g_mib;
// a hash of what the conversion gives for fixed blocks of every format it takes: another conversion (vka_astc.cpp changed) means other bytes, and the files are emptied
static uint32_t codec_rev(void) {
    uint8_t src[16 * 16], dst[16 * 16 * 2]; uint64_t h = 0x9E3779B97F4A7C15ull, x = 0x2545F4914F6CDD1Dull;
    for (int f = 0; f < 0x100; f++) {
        if (!vka_astc_kind(f)) continue;
        for (size_t i = 0; i < sizeof src; i++) { x ^= x << 13; x ^= x >> 7; x ^= x << 17; src[i] = (uint8_t)(x >> 24); }
        memset(dst, 0, sizeof dst);
        vka_astc_convert(f, src, dst, 4, 4);   // (16 blocks: 8 bytes each for BC1, 16 for BC3, taken from the same bytes)
        h = hash64(dst, 16 * 16, h ^ (uint64_t)f);
    }
    return (uint32_t)(h ^ (h >> 32));
}
static void tc_init(void) {
    const char *e = getenv("DM_VK_TEX_CACHE"), *t = getenv("DM_TEMP");
    g_mib = e ? atoi(e) : 0;
    if (g_mib <= 0) return;
    if (!t || !*t) { VLOG("texture cache: DM_VK_TEX_CACHE=%d but no DM_TEMP: off", g_mib); return; }
    g_tc = vka_tc_open(t, "vk_tex_cache", (uint64_t)g_mib << 20, codec_rev());
}
void vka_astc_convert_cached(int nvn_format, const uint8_t *src, uint8_t *dst, uint32_t bx, uint32_t by) {
    pthread_once(&g_once, tc_init);
    int kind = vka_astc_kind(nvn_format);
    size_t nb = (size_t)bx * by, dn = nb * 16, sn = nb * (kind == 3 ? 16 : 8);
    if (!g_tc || !kind || dn < 1024 || dn > TC_MAX_LEVEL) { vka_astc_convert(nvn_format, src, dst, bx, by); return; }
    uint64_t key = vka_tc_key((uint32_t)nvn_format, bx, by, src, sn);
    if (vka_tc_lookup(g_tc, key, src, sn, dst, dn)) return;
    uint8_t *tmp = malloc(dn);   // converted aside: dst may be memory that is slow to read back
    if (!tmp) { vka_astc_convert(nvn_format, src, dst, bx, by); return; }
    vka_astc_convert(nvn_format, src, tmp, bx, by);
    memcpy(dst, tmp, dn);
    vka_tc_store(g_tc, key, src, sn, tmp, dn);
    free(tmp);
}
void vka_texcache_stats(char *b, size_t n) {
    vka_tc_stats s; vka_tc_get_stats(g_tc, &s);
    if (!g_tc) { snprintf(b, n, "texture cache (ASTC levels on disk): off (DM_VK_TEX_CACHE=%d MiB%s)", g_mib, g_mib > 0 ? ", but no DM_TEMP or the files did not open" : ""); return; }
    snprintf(b, n, "texture cache (ASTC levels on disk): %llu levels, %.0f of %.0f MB; read back %llu (%.0f MB), converted %llu, stored %llu, dropped %llu, bad %llu",
             (unsigned long long)s.entries, (double)s.data_bytes / 1048576.0, (double)s.max_bytes / 1048576.0, (unsigned long long)s.hits, (double)s.hit_bytes / 1048576.0,
             (unsigned long long)s.misses, (unsigned long long)s.stored, (unsigned long long)s.dropped, (unsigned long long)s.corrupt);
}
#endif
