// take_test: what goes into a .nup by the player's choice (nximport_write_nup_take, GitHub issue #867), with no game data: the fixture's dumps (nsp_fixture.h)
// as one file that holds the base, its update and two add-ons (a repack, as players have them), and as files of their own.
#define _GNU_SOURCE
#include "nximport.h"
#include "nsp_fixture.h"
#include <dirent.h>
#include <sys/stat.h>
#include <unistd.h>

static int fails, checks;
#define CHECK(c, ...) do { checks++; if (!(c)) { fails++; printf("FAIL line %d: ", __LINE__); printf(__VA_ARGS__); printf("\n"); } } while (0)
static const uint64_t TID = 0x0100FACE00B0B000ull;

// The PFS0 containers at paths, as one PFS0 with all their files
static void stitch(const char **paths, int n, const char *out) {
    FxEnt *e = NULL; int ne = 0, cap = 0; FxBuf b = {0}; uint8_t **raw = calloc((size_t)n, sizeof *raw); if (!raw) abort();
    for (int i = 0; i < n; i++) {
        struct stat st; FILE *f = fopen(paths[i], "rb"); if (!f || stat(paths[i], &st)) { perror(paths[i]); abort(); }
        uint8_t *p = malloc((size_t)st.st_size); if (!p || fread(p, 1, (size_t)st.st_size, f) != (size_t)st.st_size) abort();
        fclose(f); raw[i] = p;
        uint32_t k, ss; memcpy(&k, p + 4, 4); memcpy(&ss, p + 8, 4);
        const uint8_t *names = p + 0x10 + 0x18 * k, *data = names + ss;
        for (uint32_t q = 0; q < k; q++) {
            const uint8_t *r = p + 0x10 + 0x18 * q; uint64_t off, sz; uint32_t no; memcpy(&off, r, 8); memcpy(&sz, r + 8, 8); memcpy(&no, r + 0x10, 4);
            if (ne == cap) { cap = cap ? cap * 2 : 32; e = realloc(e, sizeof *e * (size_t)cap); if (!e) abort(); }
            snprintf(e[ne].name, sizeof e[ne].name, "%s", (const char *)names + no); e[ne].p = data + off; e[ne++].n = (size_t)sz;
        }
    }
    fx_fs0(e, ne, 0, &b); fx_write(out, b.p, b.n); free(b.p); free(e);
    for (int i = 0; i < n; i++) free(raw[i]); free(raw);
}

// The packages of a .nup as selectors, in order: "base,update/131072,addon/..."
typedef struct Sels { char s[400]; } Sels;
static int sel_cb(void *u, const char *path, unsigned long long size, unsigned long long off, int codec) {
    Sels *k = u; char sel[64]; const char *e = strstr(path, "/exefs/"), *r = strstr(path, "/romfs/"); (void)size; (void)off; (void)codec;
    if (!e || (r && r < e)) e = r;
    if (!e) return 0;
    snprintf(sel, sizeof sel, "%.*s", (int)(e - path), path);
    for (const char *p = k->s; (p = strstr(p, sel)); p++) if ((p == k->s || p[-1] == ',') && (!p[strlen(sel)] || p[strlen(sel)] == ',')) return 0;
    if (k->s[0]) strcat(k->s, ",");
    strcat(k->s, sel); return 0;
}
static const char *holds(const char *nup) { static Sels k; k.s[0] = 0; return nximport_verify_nup(nup, sel_cb, &k) ? nximport_last_error() : k.s; }
static int makes(const char *nup, const char **in, int n, const char *tid, const NxTake *t, const char *want) {
    if (nximport_write_nup_take(nup, in, n, tid, t, NULL, NULL)) { printf("  %s\n", nximport_last_error()); return 0; }
    if (strcmp(holds(nup), want)) { printf("  holds %s, not %s\n", holds(nup), want); return 0; }
    return 1;
}

// The RomFS of a .nup's package of that kind (0 the base, 1 an update), from its record in the table of contents: -2 no such package, -1 none (0xFFFFFFFF), else how many
// entries its directory has (0: an empty RomFS)
static int64_t romfs_of(const char *nup, int kind) {
    uint8_t h[0x30], r[0x40], d[0x18]; uint32_t npk, id, kids; int64_t got = -2; FILE *f = fopen(nup, "rb"); if (!f) return -3;
    if (fseek(f, 0x80, SEEK_SET) || fread(h, 1, sizeof h, f) != sizeof h) { fclose(f); return -3; }
    memcpy(&npk, h + 4, 4);
    for (uint32_t i = 0; i < npk && got == -2; i++) {
        if (fseek(f, (long)(0x80 + 0x30 + 0x40 * i), SEEK_SET) || fread(r, 1, sizeof r, f) != sizeof r) { got = -3; break; }
        if (r[0x18] != kind) continue;
        memcpy(&id, r + 0x10, 4); if (id == 0xFFFFFFFFu) { got = -1; break; }
        if (fseek(f, (long)(0x80 + 0x30 + 0x40 * npk + 0x18 * id), SEEK_SET) || fread(d, 1, sizeof d, f) != sizeof d) { got = -3; break; }
        memcpy(&kids, d + 12, 4); got = kids;
    }
    fclose(f); return got;
}

// A program with no data (issue #977, ANIMAL WELL: neither the base's program NCA nor the update's has a RomFS section): its base package gets an empty romfs directory. Only
// the NCAs' own section lists say so: a stub base whose update brings the data, a base whose update was left out and an update without its base keep a package with none
static void no_data(const FxKeys *k, const char *dir) {
    const uint64_t id = 0x0100FACE00C0C000ull; FxGame g, stub; char tid[17], nup[500];
    snprintf(tid, sizeof tid, "%016llx", (unsigned long long)id); snprintf(nup, sizeof nup, "%s/nodata.nup", dir);
    fx_base_no_romfs = 1; fx_game(k, dir, "stub", id, 0, 0, &stub); fx_upd_no_romfs = 1; fx_game(k, dir, "nodata", id, 0, 0, &g); fx_base_no_romfs = fx_upd_no_romfs = 0;
    const char *in[] = { g.base, g.upd }, *alone[] = { g.upd }, *sin[] = { stub.base, stub.upd };
    nximport_set_keep_base(0);
    CHECK(makes(nup, in, 2, tid, NULL, "base,update/131072") && romfs_of(nup, 0) == 0 && romfs_of(nup, 1) == -1, "no data in the base nor the update: the base stays, with an empty RomFS (%lld), the update has none (%lld)",
          (long long)romfs_of(nup, 0), (long long)romfs_of(nup, 1));
    CHECK(makes(nup, in, 1, tid, NULL, "base") && romfs_of(nup, 0) == 0, "the base alone: an empty RomFS (%lld)", (long long)romfs_of(nup, 0));
    CHECK(makes(nup, alone, 1, tid, NULL, "update/131072") && romfs_of(nup, 1) == -1, "the update without its base: none, the base may hold the data (%lld)", (long long)romfs_of(nup, 1));
    { NxTake t = { 0, NULL, 0 }; CHECK(makes(nup, sin, 2, tid, &t, "base") && romfs_of(nup, 0) == -1, "a stub base whose update was left out: none, the update has the data (%lld)", (long long)romfs_of(nup, 0)); }
    CHECK(makes(nup, sin, 2, tid, NULL, "update/131072") && romfs_of(nup, 1) > 0, "a stub base and the update that brings the data: the update's RomFS (%lld)", (long long)romfs_of(nup, 1));
    nximport_set_keep_base(1);
    CHECK(makes(nup, sin, 2, tid, NULL, "base,update/131072") && romfs_of(nup, 0) == -1 && romfs_of(nup, 1) > 0, "the same with the base kept: the base has none (%lld)", (long long)romfs_of(nup, 0));
    nximport_set_keep_base(0);
    // a sparse RomFS section with no entries (Castlevania: Belmont's Curse's base) is a section all the same: its data is in the update
    { NxNca n; NxSparse sp; memset(&n, 0, sizeof n); memset(&sp, 0, sizeof sp); n.sec[0].present = 1; n.sec[0].fs_type = NX_FS_PFS0;
      CHECK(nx_nca_no_romfs(&n), "an NCA with an ExeFS alone has no RomFS section");
      n.sec[1].present = 1; n.sec[1].fs_type = NX_FS_ROMFS; n.sec[1].sparse = &sp;
      CHECK(nx_nca_find_section(&n, NX_FS_ROMFS) < 0 && !nx_nca_no_romfs(&n), "an empty sparse one is not that"); }
}

int main(void) {
    const char *td = getenv("TMPDIR"); char dir[400], keys[500], one[500], nup[500], tid[17], a1[40], a2[40], both[120], all[200], sel[200]; FxKeys k; FxGame g; FxAddon d1, d2;
    snprintf(dir, sizeof dir, "%s/take_test-XXXXXX", td && *td ? td : "/tmp");
    if (!mkdtemp(dir)) { perror(dir); return 2; }
    snprintf(keys, sizeof keys, "%s/prod.keys", dir); fx_keys_make(&k, keys);
    if (nximport_keys(keys)) { printf("the fixture's keys do not load: %s\n", nximport_last_error()); return 2; }
    fx_game(&k, dir, "game", TID, 0, 0, &g);
    fx_addon(&k, dir, "dlc1", TID, 1, 0, 3, &d1); fx_addon(&k, dir, "dlc2", TID, 2, 0, 3, &d2);
    snprintf(one, sizeof one, "%s/one.nsp", dir); snprintf(nup, sizeof nup, "%s/out.nup", dir); snprintf(tid, sizeof tid, "%016llx", (unsigned long long)TID);
    const char *parts[] = { g.base, g.upd, d1.path, d2.path }; stitch(parts, 4, one);
    snprintf(a1, sizeof a1, "addon/%016llx", (unsigned long long)(TID + 0x1001)); snprintf(a2, sizeof a2, "addon/%016llx", (unsigned long long)(TID + 0x1002));
    snprintf(both, sizeof both, "%s,%s", a1, a2); snprintf(all, sizeof all, "update/131072,%s", both);
    const char *in[] = { one }, *d1id = a1 + 6, *d2id = a2 + 6;
    nximport_set_keep_base(0);

    { NxImportInfo info[8]; int n = 0; CHECK(!nximport_probe(one, info, 8, &n) && n == 4, "the one file holds the base, the update and two add-ons (%d, %s)", n, nximport_last_error()); }
    CHECK(!nximport_write_nup(nup, in, 1, tid, NULL, NULL) && !strcmp(holds(nup), all), "no choice: everything the file holds goes in, as before: %s", holds(nup));
    { NxTake t = { -1, NULL, 0 }; CHECK(makes(nup, in, 1, tid, &t, all), "every update: the same"); }
    { NxTake t = { 131072, NULL, 0 }; CHECK(makes(nup, in, 1, tid, &t, all), "the one update by its version"); }
    { NxTake t = { 0, NULL, 0 }; snprintf(sel, sizeof sel, "base,%s", both); CHECK(makes(nup, in, 1, tid, &t, sel), "no update: the base and its add-ons"); }
    { const char *w[] = { d1id }; NxTake t = { -1, w, 1 }; snprintf(sel, sizeof sel, "update/131072,%s", a2); CHECK(makes(nup, in, 1, tid, &t, sel), "one add-on left out"); }
    { char up[17]; for (int i = 0; i < 17; i++) up[i] = (char)(d2id[i] >= 'a' && d2id[i] <= 'f' ? d2id[i] - 32 : d2id[i]);
      const char *w[] = { d1id, up }; NxTake t = { 0, w, 2 }; CHECK(makes(nup, in, 1, tid, &t, "base"), "no update and no add-on (a title id in capitals too)"); }
    { NxTake t = { 65536, NULL, 0 }; remove(nup);
      CHECK(nximport_write_nup_take(nup, in, 1, tid, &t, NULL, NULL) && strstr(nximport_last_error(), "v65536 that was picked is not in") && access(nup, F_OK),
            "an update that is not there is refused, and nothing is written: \"%s\"", nximport_last_error()); }
    { const char *three[] = { g.base, one, g.upd }; NxTake t = { 0, NULL, 0 }; snprintf(sel, sizeof sel, "base,%s", both);
      CHECK(makes(nup, three, 3, tid, &t, sel), "the update in two of the files: from neither"); }
    // what is written is the base's own data, not the update's
    { NxTake t = { 0, NULL, 0 }; char out[500], path[300]; int bad = 0, n = 0; snprintf(out, sizeof out, "%s/x", dir);
      CHECK(!nximport_write_nup_take(nup, in, 1, tid, &t, NULL, NULL), "%s", nximport_last_error());
      for (int i = 0; i < g.nbf; i++) {
          snprintf(path, sizeof path, "base/romfs/%s", g.bf[i].path);
          if (nximport_nup_extract(nup, path, out)) continue;   // a compressed one: the extractor reads raw files only
          FILE *f = fopen(out, "rb"); uint8_t *p = malloc((size_t)g.bf[i].size + 1); size_t got = f && p ? fread(p, 1, (size_t)g.bf[i].size + 1, f) : 0; if (f) fclose(f);
          bad += got != g.bf[i].size || memcmp(p, g.bf[i].data, got); n++; free(p);
      }
      CHECK(n > 5 && !bad, "%d files of the base read back, %d differ", n, bad); }

    // A single merged NSP holding 70 add-ons before the base and update (72 titles, past the old 32/64 probe caps)
    { enum { NA = 70 }; FxAddon many[NA]; const char *parts72[NA + 2]; char tag[24], big[500];
      for (int i = 0; i < NA; i++) { snprintf(tag, sizeof tag, "pdlc-%02d", i + 1); fx_addon(&k, dir, tag, TID, i + 1, 0, 1, &many[i]); parts72[i] = many[i].path; }
      parts72[NA] = g.base; parts72[NA + 1] = g.upd;
      snprintf(big, sizeof big, "%s/many.nsp", dir); stitch(parts72, NA + 2, big);
      NxImportInfo *all_info = NULL; int n = 0, bases = 0, upds = 0, dlcs = 0;
      CHECK(!nximport_probe_all(big, &all_info, &n) && n == NA + 2 && all_info, "probe_all reads all %d titles from one merged NSP (%s)", n, nximport_last_error());
      for (int i = 0; all_info && i < n; i++) { bases += all_info[i].kind == 0 && !strcmp(all_info[i].title_id, tid); upds += all_info[i].kind == 1; dlcs += all_info[i].kind == 2; }
      CHECK(bases == 1 && upds == 1 && dlcs == NA, "merged NSP probe finds base (%d), update (%d) and all %d add-ons", bases, upds, dlcs);
      free(all_info);
      for (int i = 0; i < NA; i++) { for (int f = 0; f < many[i].nf; f++) free((void *)many[i].f[f].data); free(many[i].f); } }

    no_data(&k, dir);

    { DIR *d = opendir(dir); struct dirent *e; char p[800]; while (d && (e = readdir(d))) if (e->d_name[0] != '.') { snprintf(p, sizeof p, "%s/%s", dir, e->d_name); remove(p); } if (d) closedir(d); rmdir(dir); }
    printf("%s: %d checks, %d failed\n", fails ? "FAIL" : "PASS", checks, fails);
    return fails != 0;
}
