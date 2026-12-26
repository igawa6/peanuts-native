// direct_test: tests NSP Direct Stage 2 C APIs (nximport_extract_exefs and nximport_romfs_*) on Linux and Windows,
// using synthetic encrypted NSP / XCI / LZ4 / DLC dumps from nsp_fixture.h, and the same written again as NSZ / XCZ (ncz_fixture.h; no game data or console keys).
#include <pthread.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/stat.h>
#include "nximport.h"
#include "nx_internal.h"
#include "ncz_fixture.h"

static int fails, checks;
#define CHECK(c, ...) do { checks++; if (!(c)) { fails++; printf("  FAIL "); } else printf("  ok   "); printf(__VA_ARGS__); printf("\n"); } while (0)

static const NxEntry *nz_entry(const NxContainer *c) { for (int i = 0; i < c->n; i++) if (nz_is(c->e[i].name, ".ncz")) return &c->e[i]; return &c->e[0]; }
static int file_exists(const char *p) { struct stat st; return !stat(p, &st) && S_ISREG(st.st_mode); }
static int dir_exists(const char *p) { struct stat st; return !stat(p, &st) && S_ISDIR(st.st_mode); }

static char *read_text(const char *p) {
    FILE *f = fopen(p, "rb"); if (!f) return NULL;
    fseek(f, 0, SEEK_END); long n = ftell(f); fseek(f, 0, SEEK_SET);
    if (n < 0) { fclose(f); return NULL; }
    char *b = malloc((size_t)n + 1); if (!b) { fclose(f); return NULL; }
    if (n && fread(b, 1, (size_t)n, f) != (size_t)n) { free(b); fclose(f); return NULL; }
    b[n] = 0; fclose(f); return b;
}

static int verify_romfs_files(const char *spec, const FxFile *files, int nfiles) {
    NxRomfs *r = nximport_romfs_open(spec);
    if (!r) return 1;
    int bad = 0;
    uint8_t *buf = malloc(400000);
    for (int i = 0; i < nfiles; i++) {
        int64_t idx = nximport_romfs_find(r, files[i].path);
        if (idx < 0) { bad++; continue; }
        const NxRomfsEnt *e = nximport_romfs_entries(r);
        if (e[idx].is_dir || e[idx].size != files[i].size) { bad++; continue; }
        uint64_t off = 0;
        size_t step = 1 + (size_t)(i * 3571 % 16384);
        while (off < files[i].size) {
            int64_t got = nximport_romfs_read(r, (uint64_t)idx, off, buf, step);
            if (got <= 0 || memcmp(buf, files[i].data + off, (size_t)got)) { bad++; break; }
            off += (uint64_t)got;
        }
    }
    free(buf);
    nximport_romfs_close(r);
    return bad;
}

typedef struct { NxRomfs *r; const FxFile *f; int nf; int reads; int bad; uint64_t seed; } MtJob;
static void *mt_worker(void *arg) {
    MtJob *j = arg;
    uint64_t rng = j->seed;
    uint8_t *buf = malloc(65536);
    for (int i = 0; i < j->reads; i++) {
        rng ^= rng << 13; rng ^= rng >> 7; rng ^= rng << 17;
        const FxFile *f = &j->f[rng % (uint64_t)j->nf];
        if (!f->size) continue;
        int64_t idx = nximport_romfs_find(j->r, f->path);
        if (idx < 0) { j->bad++; continue; }
        rng ^= rng << 13; rng ^= rng >> 7; rng ^= rng << 17;
        uint64_t off = rng % f->size;
        size_t len = 1 + (size_t)(rng % 16384);
        if (off + len > f->size) len = (size_t)(f->size - off);
        int64_t got = nximport_romfs_read(j->r, (uint64_t)idx, off, buf, len);
        if (got != (int64_t)len || memcmp(buf, f->data + off, len)) j->bad++;
    }
    free(buf);
    return NULL;
}

static int same_file(const char *a, const char *b) {
    FILE *x = fopen(a, "rb"), *y = fopen(b, "rb"); int same = x && y, c = 0;
    while (same && c != EOF) { c = fgetc(x); same = c == fgetc(y); }
    if (x) fclose(x);
    if (y) fclose(y);
    return same;
}
static int mt_differ(const char *spec, const FxFile *f, int nf, int reads) {   // 8 threads on random ranges; the reads that differ, -1 when it does not open
    pthread_t th[8]; MtJob jobs[8]; int bad = 0; NxRomfs *r = nximport_romfs_open(spec);
    if (!r) return -1;
    for (int i = 0; i < 8; i++) { jobs[i] = (MtJob){ r, f, nf, reads, 0, 0x9E3779B97F4A7C15ull * (uint64_t)(i + 1) }; pthread_create(&th[i], NULL, mt_worker, &jobs[i]); }
    for (int i = 0; i < 8; i++) { pthread_join(th[i], NULL); bad += jobs[i].bad; }
    nximport_romfs_close(r); return bad;
}
// One NCZ's store read by several threads at once: the reads of the window [off, off + span) that fail
typedef struct { NxStore *s; const uint8_t *want; uint64_t off, span; int reads, failed, wrong; uint64_t seed; } StJob;
static void *st_worker(void *arg) {
    StJob *j = arg; uint64_t rng = j->seed; uint8_t buf[700];
    for (int i = 0; i < j->reads; i++) {
        rng ^= rng << 13; rng ^= rng >> 7; rng ^= rng << 17;
        size_t len = 1 + (size_t)(rng % 700); uint64_t at = j->off + (rng >> 20) % (j->span - len);
        if (j->s->raw(j->s, at, buf, len)) j->failed++; else if (memcmp(buf, j->want + at, len)) j->wrong++;
    }
    return NULL;
}
static void st_threads(NxStore *s, const uint8_t *want, uint64_t off, uint64_t span, int reads, int *failed, int *wrong) {
    pthread_t th[8]; StJob j[8]; *failed = *wrong = 0;
    for (int i = 0; i < 8; i++) { j[i] = (StJob){ s, want, off, span, reads, 0, 0, 0xD1B54A32D192ED03ull * (uint64_t)(i + 1) }; pthread_create(&th[i], NULL, st_worker, &j[i]); }
    for (int i = 0; i < 8; i++) { pthread_join(th[i], NULL); *failed += j[i].failed; *wrong += j[i].wrong; }
}

// NSZ / XCZ in blocks read where they are (nx_nca_open_direct): every file as from the uncompressed dumps, the block cache, damaged files, solid ones refused
static void test_blocks(const char *dir, const char *tid, const FxGame *plain, const FxGame *comp, const FxGame *card, const FxAddon *dlc) {
    enum { B, U, UB9, L, LU, C, D, SOLID, N }; static const struct { const char *name; NzOpt o; } mk[N] = {
        { "b14.nsz", { .bexp = 14, .real = 1 } }, { "u14.nsz", { .bexp = 14, .real = 1 } }, { "u9.nsz", { .bexp = 9 } }, { "l12.nsz", { .bexp = 12, .real = 1 } }, { "lu20.nsz", { .bexp = 20, .real = 1 } },
        { "c16.xcz", { .bexp = 16 } }, { "d14.nsz", { .bexp = 14 } }, { "solid.nsz", { .bexp = 0 } } };
    const char *from[N] = { plain->base, plain->upd, plain->upd, comp->base, comp->upd, card->base, dlc->path, plain->upd };
    char p[N][600], spec[1400], out[600], a[700], b[700]; int made = 0; uint64_t hits, decodes, held, blocks;
    for (int i = 0; i < N; i++) { snprintf(p[i], sizeof p[i], "%s/%s", dir, mk[i].name); made += !nz_convert(from[i], p[i], &mk[i].o); }
    CHECK(made == N, "the dumps written again as NSZ and XCZ");
#define SAME(what, f, n, ...) do { snprintf(spec, sizeof spec, __VA_ARGS__); int d = verify_romfs_files(spec, f, n); CHECK(!d, "%s: every file matches the fixture (%s)", what, d ? nximport_last_error() : "ok"); } while (0)
    SAME("block NSZ base + block NSZ update", plain->uf, plain->nuf, "nsp:%s|%s", p[B], p[U]);
    SAME("block NSZ base alone", plain->bf, plain->nbf, "nsp:%s", p[B]);
    SAME("NSP base + block NSZ update (512-byte blocks)", plain->uf, plain->nuf, "nsp:%s|%s", plain->base, p[UB9]);
    SAME("block NSZ base + NSP update", plain->uf, plain->nuf, "nsp:%s|%s", p[B], plain->upd);
    SAME("LZ4 RomFS in block NSZs (4 KiB and 1 MiB blocks)", comp->uf, comp->nuf, "nsp:%s|%s", p[L], p[LU]);
    SAME("block XCZ base + NSP update", card->uf, card->nuf, "nsp:%s|%s", p[C], card->upd);
    SAME("block NSZ add-on", dlc->f, dlc->nf, "nsp:%s|aoc/1", p[D]);
    snprintf(spec, sizeof spec, "nsp:%s|%s", p[B], p[U]); CHECK(!mt_differ(spec, plain->uf, plain->nuf, 1500), "8 threads x 1500 random ranges over block NSZs");
    snprintf(spec, sizeof spec, "nsp:%s|%s", p[L], p[LU]); CHECK(!mt_differ(spec, comp->uf, comp->nuf, 1500), "and over an LZ4 RomFS in block NSZs");
    nx_ncz_cache_budget(3 << 14); snprintf(spec, sizeof spec, "nsp:%s|%s", p[B], p[U]);   // three blocks for eight threads: reads without a slot use a buffer of their own
    CHECK(!mt_differ(spec, plain->uf, plain->nuf, 1500), "with room for three blocks in the cache");
    nx_ncz_cache_budget(0); CHECK(!mt_differ(spec, plain->uf, plain->nuf, 300), "and for none");
    nx_ncz_cache_budget(NX_NCZ_CACHE_BYTES);
    nx_ncz_cache_stats(&hits, &decodes, &held, &blocks);
    CHECK(hits && decodes && !held && !blocks, "nothing of a closed dump is left in the cache (%llu hits, %llu blocks decompressed)", (unsigned long long)hits, (unsigned long long)decodes);

    // the build's own step: the same ExeFS as from the NSPs, and a manifest naming the compressed files
    snprintf(out, sizeof out, "%s/direct_nsz", dir); snprintf(a, sizeof a, "%s/direct_ref", dir);
    { const char *in[3] = { p[B], p[U], p[D] }, *ref[3] = { plain->base, plain->upd, dlc->path };
      CHECK(!nximport_extract_exefs(out, in, 3, tid, NULL, NULL) && !nximport_extract_exefs(a, ref, 3, tid, NULL, NULL), "extract_exefs from block NSZs (%s)", nximport_last_error()); }
    snprintf(a, sizeof a, "%s/direct_ref/updates/131072/exefs/main", dir); snprintf(b, sizeof b, "%s/updates/131072/exefs/main", out);
    CHECK(file_exists(b) && same_file(a, b), "the ExeFS's main is the one the NSPs give");
    snprintf(b, sizeof b, "%s/nsp-direct.tsv", out); { char *m = read_text(b); CHECK(m && strstr(m, "b14.nsz\n") && strstr(m, "u14.nsz\n") && strstr(m, "d14.nsz\n"), "nsp-direct.tsv names the NSZs"); free(m); }

    // a solid one is for the .nup import, whichever file it is
    { const char *in[2] = { plain->base, p[SOLID] };
      CHECK(nximport_extract_exefs(out, in, 2, tid, NULL, NULL) && strstr(nximport_last_error(), "compressed dump") && strstr(nximport_last_error(), "solid"), "a solid NSZ update is refused (%s)", nximport_last_error());
      snprintf(spec, sizeof spec, "nsp:%s|%s", plain->base, p[SOLID]); CHECK(!nximport_romfs_open(spec) && strstr(nximport_last_error(), "solid"), "and by the RomFS reader"); }

    // one NCZ by itself: threads on one block, a damaged block, foreign keys
    uint64_t off = 0, size = 0, noff = 0, nsize = 0; uint8_t *z, *nca; FILE *f; NxContainer c; NxNca n; int failed, wrong;
    if (!nz_find(p[B], ".ncz", &off, &size) || !nz_find(plain->base, ".nca", &noff, &nsize) || !(nca = malloc((size_t)nsize)) || !(z = malloc((size_t)size))) { CHECK(0, "the NCZ is found"); return; }
    f = fopen(plain->base, "rb"); if (!f || fseek(f, (long)noff, SEEK_SET) || fread(nca, 1, (size_t)nsize, f) != nsize) abort();
    fclose(f);
    f = fopen(p[B], "rb"); if (!f || fseek(f, (long)off, SEEK_SET) || fread(z, 1, (size_t)size, f) != size) abort();
    fclose(f);
#define OPEN_NCZ(path) (nx_container_open_rt(&c, path, -1) ? -1 : nx_nca_open_direct(&n, &c, nz_entry(&c)))
    CHECK(!OPEN_NCZ(p[B]) && n.key_ok && n.size == nsize, "the NCZ opens as its NCA, with its size (%s)", nximport_last_error());
    { uint8_t *all = malloc((size_t)nsize); CHECK(!n.store->raw(n.store, 0, all, (size_t)nsize) && !memcmp(all, nca, (size_t)nsize), "read whole it is the NCA, encrypted as it was"); free(all); }
    uint64_t d0, d1; nx_ncz_cache_stats(NULL, &d0, NULL, NULL);
    st_threads(n.store, nca, 0x4000 + (2 << 14), 1 << 14, 2000, &failed, &wrong); nx_ncz_cache_stats(NULL, &d1, NULL, NULL);
    CHECK(!failed && !wrong && d1 - d0 == 1, "8 threads x 2000 reads inside one block: decompressed %llu time(s)", (unsigned long long)(d1 - d0));
    nx_nca_close(&n); nx_container_close(&c);
    uint64_t nsec, tab, at; uint32_t nb, bad = UINT32_MAX, st; memcpy(&nsec, z + 0x4008, 8); tab = 0x4010 + 0x40 * nsec; memcpy(&nb, z + tab + 12, 4); at = tab + 0x18 + 4ull * nb;
    for (uint32_t i = 0; i < nb; i++) { memcpy(&st, z + tab + 0x18 + 4ull * i, 4); if (st < 1 << 14 && i + 1 < nb) { bad = i; break; } at += st; }
    CHECK(bad != UINT32_MAX, "block %u of %u is a zstd frame", bad, nb);
    if (bad != UINT32_MAX) {
        snprintf(b, sizeof b, "%s/damaged.nsz", dir); { char *t = NULL; size_t tn = 0; f = fopen(p[B], "rb"); fseek(f, 0, SEEK_END); tn = (size_t)ftell(f); fseek(f, 0, SEEK_SET); t = malloc(tn); if (fread(t, 1, tn, f) != tn) abort(); fclose(f);
          t[off + at] ^= 0x55; fx_write(b, t, tn);
          CHECK(!OPEN_NCZ(b), "an NSZ with a damaged block still opens");
          st_threads(n.store, nca, 0x4000 + ((uint64_t)bad << 14), 1 << 14, 50, &failed, &wrong); uint8_t two[16]; int one = n.store->raw(n.store, 0x4000 + ((uint64_t)bad << 14), two, 16);
          CHECK(failed == 400 && one && strstr(nximport_last_error(), "does not decompress"), "every read of that block fails, from 8 threads at once too (%s)", nximport_last_error());
          st_threads(n.store, nca, 0x4000 + ((uint64_t)(bad + 1) << 14), 1 << 13, 50, &failed, &wrong); CHECK(!failed && !wrong, "and the next block reads");
          nx_nca_close(&n); nx_container_close(&c);
          t[off + at] ^= 0x55; for (uint64_t i = 0; i < nsec; i++) t[off + 0x4010 + 0x40 * i + 0x20] ^= 1;
          fx_write(b, t, tn); free(t);
          CHECK(OPEN_NCZ(b) && strstr(nximport_last_error(), "do not match"), "keys inside that are not the ticket's: refused (%s)", nximport_last_error()); nx_container_close(&c); }
    }
    nx_ncz_cache_stats(NULL, NULL, &held, &blocks); CHECK(!held && !blocks, "the cache is empty again");
    free(z); free(nca);
}

static int export_fixture(const char *dir) {
    char keys[600], tid[17], out[600], exp_tsv[600];
    snprintf(keys, sizeof keys, "%s/prod.keys", dir);
    FxKeys k; fx_keys_make(&k, keys);
    if (nximport_keys(keys)) return 1;
    const uint64_t TID = 0x0100AAAA0000B000ull;
    snprintf(tid, sizeof tid, "%016llx", (unsigned long long)TID);
    FxGame plain, comp, card;
    fx_game(&k, dir, "plain", TID, 0, 0, &plain);
    fx_game(&k, dir, "lz4", TID, 1, 0, &comp);
    fx_game(&k, dir, "card", TID, 0, 1, &card);
    FxAddon dlc1;
    fx_addon(&k, dir, "dlc1", TID, 1, FX_TIK_COMMON, 3, &dlc1);
    const char *in_plain[3] = { plain.base, plain.upd, dlc1.path };
    snprintf(out, sizeof out, "%s/direct_plain", dir);
    if (nximport_extract_exefs(out, in_plain, 3, tid, NULL, NULL)) return 2;
    const char *in_lz4[2] = { comp.base, comp.upd };
    snprintf(out, sizeof out, "%s/direct_lz4", dir);
    if (nximport_extract_exefs(out, in_lz4, 2, tid, NULL, NULL)) return 3;
    { char zb[600], zu[600]; NzOpt o = { .bexp = 14, .real = 1 };   // the same game as block NSZs
      snprintf(zb, sizeof zb, "%s/plain_base.nsz", dir); snprintf(zu, sizeof zu, "%s/plain_upd.nsz", dir);
      if (nz_convert(plain.base, zb, &o) || nz_convert(plain.upd, zu, &o)) return 7;
      const char *in_nsz[3] = { zb, zu, dlc1.path }; snprintf(out, sizeof out, "%s/direct_nsz", dir);
      if (nximport_extract_exefs(out, in_nsz, 3, tid, NULL, NULL)) return 8; }
    const char *in_card[2] = { card.base, card.upd };
    snprintf(out, sizeof out, "%s/direct_card", dir);
    if (nximport_extract_exefs(out, in_card, 2, tid, NULL, NULL)) return 4;
    // Write raw expected bytes for Python parity verification
    snprintf(exp_tsv, sizeof exp_tsv, "%s/expected.tsv", dir);
    FILE *ef = fopen(exp_tsv, "wb");
    if (!ef) return 5;
    struct { const char *tag; const FxFile *f; int n; } sets[4] = {
        { "plain", plain.uf, plain.nuf },
        { "lz4", comp.uf, comp.nuf },
        { "card", card.uf, card.nuf },
        { "dlc1", dlc1.f, dlc1.nf },
    };
    for (int s = 0; s < 4; s++) {
        for (int i = 0; i < sets[s].n; i++) {
            char bin[700];
            snprintf(bin, sizeof bin, "%s/exp_%s_%d.bin", dir, sets[s].tag, i);
            FILE *bf = fopen(bin, "wb");
            if (!bf) { fclose(ef); return 6; }
            if (sets[s].f[i].size) fwrite(sets[s].f[i].data, 1, sets[s].f[i].size, bf);
            fclose(bf);
            fprintf(ef, "%s\t%s\t%zu\t%s\n", sets[s].tag, sets[s].f[i].path, sets[s].f[i].size, bin);
        }
    }
    fclose(ef);
    return 0;
}

int main(int argc, char **argv) {
    if (argc == 3 && !strcmp(argv[1], "--export-fixture")) return export_fixture(argv[2]);
    char dir[512];
#ifdef _WIN32
    const char *td = getenv("TEMP"); if (!td || !*td) td = ".";
    snprintf(dir, sizeof dir, "%s/nx_direct_test_%lu", td, (unsigned long)GetCurrentProcessId());
    _mkdir(dir);
#else
    const char *td = getenv("TMPDIR"); if (!td || !*td) td = "/tmp";
    snprintf(dir, sizeof dir, "%s/nx_direct_test-XXXXXX", td);
    if (!mkdtemp(dir)) { perror(dir); return 2; }
#endif
    char keys[600], tid[17];
    snprintf(keys, sizeof keys, "%s/prod.keys", dir);
    FxKeys k; fx_keys_make(&k, keys);
    CHECK(!nximport_keys(keys), "keys load");

    const uint64_t TID = 0x0100AAAA0000B000ull;
    snprintf(tid, sizeof tid, "%016llx", (unsigned long long)TID);

    FxGame plain, comp, card;
    fx_game(&k, dir, "plain", TID, 0, 0, &plain);
    fx_game(&k, dir, "lz4", TID, 1, 0, &comp);
    fx_game(&k, dir, "card", TID, 0, 1, &card);

    FxAddon dlc1, dlc_pers, dlc_xts;
    fx_addon(&k, dir, "dlc1", TID, 1, FX_TIK_COMMON, 3, &dlc1);
    fx_addon(&k, dir, "dlc_pers", TID, 2, FX_TIK_PERSONAL, 3, &dlc_pers);
    fx_addon(&k, dir, "dlc_xts", TID, 3, 0, 2, &dlc_xts);

    // 1. nximport_extract_exefs with base + update + DLC
    char out1[600], p[700];
    snprintf(out1, sizeof out1, "%s/direct_plain", dir);
    const char *in1[3] = { plain.base, plain.upd, dlc1.path };
    CHECK(!nximport_extract_exefs(out1, in1, 3, tid, NULL, NULL), "extract_exefs plain + update + dlc (%s)", nximport_last_error());
    snprintf(p, sizeof p, "%s/updates/131072/exefs/main", out1);
    CHECK(file_exists(p), "updates/131072/exefs/main extracted");
    snprintf(p, sizeof p, "%s/updates/131072/exefs/main.npdm", out1);
    CHECK(file_exists(p), "updates/131072/exefs/main.npdm extracted");
    snprintf(p, sizeof p, "%s/updates/131072/romfs", out1);
    CHECK(!dir_exists(p), "no romfs folder extracted on disk (zero RomFS copy)");
    snprintf(p, sizeof p, "%s/nsp-direct.tsv", out1);
    char *man = read_text(p);
    CHECK(man && strstr(man, "format\t1\n") && strstr(man, "title_id\t0100AAAA0000B000\n") && strstr(man, "version\t131072\n")
          && strstr(man, "base\t") && strstr(man, "update\t") && strstr(man, "aoc\t1\t0100AAAA0000C001\t"),
          "nsp-direct.tsv has expected format, title_id, version, base, update, and aoc rows");
    free(man);

    // A base with no RomFS section (Batman: Arkham Knight's 7 MB base) and an update that carries the whole RomFS: the build's extract and the run's reader both take
    // them; an update whose patch maps ranges of the base is refused over such a base, for that reason
    {
        const uint64_t STUB = 0x0100AAAA0000C000ull; FxGame stub; char stid[17], sout[600], sspec[1300];
        fx_base_no_romfs = 1; fx_game(&k, dir, "stub", STUB, 0, 0, &stub); fx_base_no_romfs = 0;
        snprintf(stid, sizeof stid, "%016llx", (unsigned long long)STUB); snprintf(sout, sizeof sout, "%s/direct_stub", dir);
        const char *in[2] = { stub.base, stub.upd };
        CHECK(!nximport_extract_exefs(sout, in, 2, stid, NULL, NULL), "a base with no RomFS and its update: extract_exefs (%s)", nximport_last_error());
        snprintf(sspec, sizeof sspec, "nsp:%s|%s", stub.base, stub.upd);
        CHECK(!verify_romfs_files(sspec, stub.uf, stub.nuf), "and every file reads as the update has it (%s)", nximport_last_error());
        FxGame other; fx_game(&k, dir, "mapped", STUB, 0, 0, &other);
        const char *mix[2] = { stub.base, other.upd };
        CHECK(nximport_extract_exefs(sout, mix, 2, stid, NULL, NULL) && strstr(nximport_last_error(), "reads parts of the base game's RomFS"), "an update that maps ranges of the base, over it: \"%s\"", nximport_last_error());
        snprintf(sspec, sizeof sspec, "nsp:%s|%s", stub.base, other.upd);
        NxRomfs *bad = nximport_romfs_open(sspec);
        CHECK(!bad && strstr(nximport_last_error(), "reads parts of the base game's RomFS"), "and the run's reader says so too");
        if (bad) nximport_romfs_close(bad);
        const char *alone[1] = { stub.upd };
        CHECK(nximport_extract_exefs(sout, alone, 1, stid, NULL, NULL) && strstr(nximport_last_error(), "the base dump must be among the files"), "the update alone: the base is asked for");
    }

    // Re-extracting base-only (v0) cleans stale updates/ and writes base/exefs/; the new version is staged first, and a staging folder a crash left goes
    snprintf(p, sizeof p, "%s/.staging", out1);
    nx_mkdir(p, 0755);
    snprintf(p, sizeof p, "%s/.staging/left", out1);
    FILE *lf = fopen(p, "wb"); if (lf) fclose(lf);
    const char *in_base[1] = { plain.base };
    CHECK(!nximport_extract_exefs(out1, in_base, 1, tid, NULL, NULL), "re-extract base-only succeeds (%s)", nximport_last_error());
    CHECK(!file_exists(p), "the staging folder is gone after the extract");
    snprintf(p, sizeof p, "%s/updates/131072/exefs/main", out1);
    CHECK(!file_exists(p), "stale updates/ cleaned when switching back to base");
    snprintf(p, sizeof p, "%s/base/exefs/main", out1);
    CHECK(file_exists(p), "base/exefs/main present");

    // The staged folder moved into place where a folder cannot be renamed (issue #2524): entry by entry, and by copy where a file cannot be renamed either
    for (int how = NX_MOVE_ANY; how <= NX_MOVE_COPY; how++) {
        char src[700], dst[700], q[800];
        snprintf(src, sizeof src, "%s/mv_src_%d", dir, how); snprintf(dst, sizeof dst, "%s/mv_dst_%d", dir, how);
        snprintf(q, sizeof q, "%s/exefs", src); nx_mkdir(src, 0755); nx_mkdir(q, 0755);
        static uint8_t big[300000];
        for (size_t i = 0; i < sizeof big; i++) big[i] = (uint8_t)(i * 131 + (size_t)how);
        snprintf(q, sizeof q, "%s/exefs/main", src); FILE *f = fopen(q, "wb"); if (f) { fwrite(big, 1, sizeof big, f); fclose(f); }
        snprintf(q, sizeof q, "%s/exefs/empty", src); f = fopen(q, "wb"); if (f) fclose(f);
        snprintf(q, sizeof q, "%s/control.nacp", src); f = fopen(q, "wb"); if (f) { fputs("nacp", f); fclose(f); }
        if (how != NX_MOVE_ANY) {   // something of an earlier try is there: the folder is used, the file replaced
            snprintf(q, sizeof q, "%s/exefs", dst); nx_mkdir(dst, 0755); nx_mkdir(q, 0755);
            snprintf(q, sizeof q, "%s/exefs/main", dst); f = fopen(q, "wb"); if (f) { fputs("old", f); fclose(f); }
        }
        CHECK(!nx_move_tree(src, dst, how), "move a folder, how %d (%s)", how, nximport_last_error());
        snprintf(q, sizeof q, "%s/exefs/main", dst);
        char *got = NULL; long n = -1;
        f = fopen(q, "rb"); if (f) { got = malloc(sizeof big + 1); n = got ? (long)fread(got, 1, sizeof big + 1, f) : -1; fclose(f); }
        CHECK(n == (long)sizeof big && !memcmp(got, big, sizeof big), "how %d: the large file arrived whole (%ld bytes)", how, n);
        free(got);
        snprintf(q, sizeof q, "%s/exefs/empty", dst); CHECK(file_exists(q), "how %d: the empty file arrived", how);
        snprintf(q, sizeof q, "%s/control.nacp", dst); char *t = read_text(q); CHECK(t && !strcmp(t, "nacp"), "how %d: the file beside the folder arrived", how); free(t);
        snprintf(q, sizeof q, "%s/exefs/main.partial", dst); CHECK(!file_exists(q), "how %d: no .partial left", how);
        CHECK(!dir_exists(src), "how %d: the source folder is gone", how);
    }
    {
        char q[700], r[700];
        snprintf(q, sizeof q, "%s/mv_none", dir); snprintf(r, sizeof r, "%s/mv_none_dst", dir);
        CHECK(nx_move_tree(q, r, NX_MOVE_ANY) != 0 && strstr(nximport_last_error(), "cannot move"), "a source that is not there is an error (%s)", nximport_last_error());
    }
    {   // a folder in the way (the earlier version's, not removed) is not a refused rename: the move fails as before, and no file is mixed into it
        char src[700], dst[700], q[800];
        snprintf(src, sizeof src, "%s/mv_busy", dir); snprintf(dst, sizeof dst, "%s/mv_busy_dst", dir);
        nx_mkdir(src, 0755); nx_mkdir(dst, 0755);
        snprintf(q, sizeof q, "%s/main", src); FILE *f = fopen(q, "wb"); if (f) { fputs("new", f); fclose(f); }
        snprintf(q, sizeof q, "%s/subsdk1", dst); f = fopen(q, "wb"); if (f) { fputs("old", f); fclose(f); }
        CHECK(nx_move_tree(src, dst, NX_MOVE_ANY) != 0 && strstr(nximport_last_error(), "rename"), "a folder in the way stops the move (%s)", nximport_last_error());
        snprintf(q, sizeof q, "%s/main", dst); CHECK(!file_exists(q), "nothing was moved into the folder in the way");
        snprintf(q, sizeof q, "%s/main", src); CHECK(file_exists(q), "the source is left whole");
    }

    // 2. Direct RomFS reads: plain, LZ4, XCI, DLC, and one-shot read_file
    char spec[1400];
    snprintf(spec, sizeof spec, "nsp:%s|%s", plain.base, plain.upd);
    CHECK(!verify_romfs_files(spec, plain.uf, plain.nuf), "plain base+update: every file matches fixture");
    snprintf(spec, sizeof spec, "nsp:%s|%s", comp.base, comp.upd);
    CHECK(!verify_romfs_files(spec, comp.uf, comp.nuf), "LZ4 base+update: every file matches fixture");
    snprintf(spec, sizeof spec, "nsp:%s|%s", card.base, card.upd);
    CHECK(!verify_romfs_files(spec, card.uf, card.nuf), "XCI base+NSP update: every file matches fixture");
    snprintf(spec, sizeof spec, "nsp:%s|aoc/1", dlc1.path);
    CHECK(!verify_romfs_files(spec, dlc1.f, dlc1.nf), "DLC add-on 1: every file matches fixture");

    // Multithreaded concurrent reads over LZ4 compressed RomFS
    snprintf(spec, sizeof spec, "nsp:%s|%s", comp.base, comp.upd);
    NxRomfs *mr = nximport_romfs_open(spec);
    CHECK(mr != NULL, "LZ4 RomFS opens for multithreaded test");
    if (mr) {
        pthread_t th[4]; MtJob jobs[4]; int mt_bad = 0;
        for (int i = 0; i < 4; i++) {
            jobs[i] = (MtJob){ mr, comp.uf, comp.nuf, 1000, 0, 0x9E3779B97F4A7C15ull * (uint64_t)(i + 1) };
            pthread_create(&th[i], NULL, mt_worker, &jobs[i]);
        }
        for (int i = 0; i < 4; i++) { pthread_join(th[i], NULL); mt_bad += jobs[i].bad; }
        CHECK(!mt_bad, "4 threads x 1000 random ranges over LZ4 RomFS: 0 mismatches");
        nximport_romfs_close(mr);
    }

    // One-shot read_file (for RomfsCheck JNI)
    {
        uint8_t small[64];
        snprintf(spec, sizeof spec, "nsp:%s|%s", plain.base, plain.upd);
        const FxFile *f = NULL;
        for (int i = 0; i < plain.nuf; i++) if (plain.uf[i].size >= 64) { f = &plain.uf[i]; break; }
        CHECK(f != NULL, "found non-empty fixture file for read_file");
        if (f) {
            int64_t got = nximport_romfs_read_file(spec, f->path, small, sizeof small);
            CHECK(got == (int64_t)sizeof small && !memcmp(small, f->data, sizeof small), "nximport_romfs_read_file reads %s (%lld bytes)", f->path, (long long)got);
        }
        CHECK(nximport_romfs_read_file(spec, "no/such/file.txt", small, sizeof small) < 0, "nximport_romfs_read_file fails cleanly on missing file");
    }

    printf("block NSZ / XCZ read where they are%s\n", zl_ok() ? "" : " (no libzstd here: raw and RLE frames only)");
    test_blocks(dir, tid, &plain, &comp, &card, &dlc1);

    // 3. Refusal cases
    {
        char out_bad[600]; snprintf(out_bad, sizeof out_bad, "%s/direct_bad", dir);
        // A solid NSZ refused (both .nsz and renamed to .nsp)
        const NzOpt solid = { .bexp = 0 };
        char nsz[600]; snprintf(nsz, sizeof nsz, "%s/packed.nsz", dir);
        CHECK(!nz_convert(plain.base, nsz, &solid), "a solid NSZ is written");
        const char *in_nsz[1] = { nsz };
        CHECK(nximport_extract_exefs(out_bad, in_nsz, 1, tid, NULL, NULL) != 0 && strstr(nximport_last_error(), "NSZ"), "NSZ refused (%s)", nximport_last_error());
        char nsz_as_nsp[600]; snprintf(nsz_as_nsp, sizeof nsz_as_nsp, "%s/renamed_nsz.nsp", dir);
        CHECK(!nz_convert(plain.upd, nsz_as_nsp, &solid), "and one named .nsp");
        const char *in_nsz_nsp[2] = { plain.base, nsz_as_nsp };
        CHECK(nximport_extract_exefs(out_bad, in_nsz_nsp, 2, tid, NULL, NULL) != 0 && strstr(nximport_last_error(), ".ncz"),
              "renamed-NSZ .nsp refused with .ncz (%s)", nximport_last_error());
        // Personalized DLC refused
        const char *in_pers[2] = { plain.base, dlc_pers.path };
        CHECK(nximport_extract_exefs(out_bad, in_pers, 2, tid, NULL, NULL) != 0 && strstr(nximport_last_error(), "personalized"), "personalized ticket refused (%s)", nximport_last_error());
        { char nup[700]; snprintf(nup, sizeof nup, "%s/pers.nup", dir);   // the .nup import names the file and says so too, not that the ticket is missing
          CHECK(nximport_write_nup(nup, in_pers, 2, tid, NULL, NULL) && strstr(nximport_last_error(), dlc_pers.path) && strstr(nximport_last_error(), "personalized"), "and by the .nup import (%s)", nximport_last_error()); }
        // AES-XTS DLC refused
        const char *in_xts[2] = { plain.base, dlc_xts.path };
        CHECK(nximport_extract_exefs(out_bad, in_xts, 2, tid, NULL, NULL) != 0 && strstr(nximport_last_error(), "AES-XTS"), "AES-XTS refused (%s)", nximport_last_error());
        // Update without base refused
        const char *in_upd[1] = { plain.upd };
        CHECK(nximport_extract_exefs(out_bad, in_upd, 1, tid, NULL, NULL) != 0 && strstr(nximport_last_error(), "base"), "update without base refused (%s)", nximport_last_error());
        // Pipe in path refused
        const char *in_pipe[1] = { "bad|name.nsp" };
        CHECK(nximport_extract_exefs(out_bad, in_pipe, 1, tid, NULL, NULL) != 0 && strstr(nximport_last_error(), "'|'"), "pipe in path refused (%s)", nximport_last_error());
    }

    printf("%s: %d checks, %d failed\n", fails ? "FAIL" : "PASS", checks, fails);
    return fails != 0;
}
