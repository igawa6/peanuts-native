// program_test: a multi-program application's programs, each a .nup of its own (nximport_set_program), with no game data: one base NSP whose CNMT lists
// three Program records, program indices 1, 0, 2 in that order (a record's order is not its index: Hotline Miami Collection lists a game before its picker).
#define _GNU_SOURCE
#include "nximport.h"
#include "nsp_fixture.h"
#include <unistd.h>
#include <pthread.h>
#ifdef PN_NSP_TEST
#include "../peanuts_nsp.h"   // the host's reader of the dumps (Linux x86-64 builds, CMakeLists.txt)
// whether the image holds a top-level folder of that name (the fixture puts program n's files in program<n>/)
static int has_dir(const romfs_img *m, const char *name) {
    for (uint64_t i = 0; m && i < m->n; i++) if (!m->e[i].type && m->e[i].nlen == strlen(name) && !memcmp(m->names + m->e[i].name, name, m->e[i].nlen)) return 1;
    return 0;
}
#endif

static int fails, checks;
#define CHECK(c, ...) do { checks++; if (!(c)) { fails++; printf("FAIL line %d: ", __LINE__); printf(__VA_ARGS__); printf("\n"); } } while (0)
static const uint64_t TID = 0x0100FACE00C0C000ull;
enum { NP = 3 };

// The base (type 0x80, tid TID) or an update (0x81, tid TID + 0x800): NP program NCAs (an ExeFS with main and main.npdm, a small RomFS: an update of that kind
// carries the whole program) and one meta NCA whose CNMT has a Program record per program index
static void multi(const FxKeys *k, const char *path, uint64_t tid, int type, uint32_t ver, char builds[NP][33], uint64_t sizes[NP]) {
    static const int order[NP] = { 1, 0, 2 };
    FxBuf nca[NP], cnmt = {0}, mb = {0}, pfs = {0}; FxNca n[NP], meta; FxEnt e[NP + 1]; char hex[33];
    uint8_t h[0x20] = {0}, ext[0x10] = {0}, rec[NP][0x38];
    for (int i = 0; i < NP; i++) {
        FxFile f[2]; FxBuf img = {0}; uint8_t build[32]; memset(f, 0, sizeof f); memset(&n[i], 0, sizeof n[i]); memset(&nca[i], 0, sizeof nca[i]); memset(rec[i], 0, 0x38);
        for (int q = 0; q < 2; q++) { snprintf(f[q].path, sizeof f[q].path, "program%d/file%d.bin", i, q); f[q].size = 1000 + 4096 * (uint64_t)i + 37 * (uint64_t)q;   /* each program's NCA a size of its own (the probe of program n) */ f[q].data = fx_bytes((size_t)f[q].size); f[q].base = -1; }
        fx_romfs(f, 2, &img);
        fx_exefs(&n[i].sec[0], build); fx_hex(builds[i], build, 16);
        FxSec *S = &n[i].sec[1]; S->present = 1; S->fs_type = NX_FS_ROMFS; S->crypt = 3; S->data_off = FX_HASH;
        { uint8_t *hash = fx_bytes(FX_HASH); fx_put(&S->body, hash, FX_HASH); free(hash); }
        fx_put(&S->body, img.p, img.n); fx_hash_sec(S);
        n[i].title_id = tid + (uint64_t)i; fx_fill(n[i].key, 16);
        fx_nca(k, &n[i], &nca[i]);
        { uint8_t sha[32]; nx_sha256(nca[i].p, nca[i].n, sha); memcpy(n[i].id, sha, 16); memcpy(rec[i], sha, 32); }
        sizes[i] = (uint64_t)nca[i].n;
        memcpy(rec[i] + 0x20, n[i].id, 16); for (int q = 0; q < 6; q++) rec[i][0x30 + q] = (uint8_t)((uint64_t)nca[i].n >> (8 * q));
        rec[i][0x36] = 1; rec[i][0x37] = (uint8_t)i;   // a Program record, of program index i
        free(img.p); for (int q = 0; q < 2; q++) free((void *)f[q].data);
    }
    fx_w64(h, tid); fx_w32(h + 8, ver); h[0xC] = (uint8_t)type; fx_w16(h + 0xE, sizeof ext); fx_w16(h + 0x10, NP);
    if (type == 0x81) fx_w64(ext, TID);   // an update's application
    fx_put(&cnmt, h, sizeof h); fx_put(&cnmt, ext, sizeof ext);
    for (int i = 0; i < NP; i++) fx_put(&cnmt, rec[order[i]], 0x38);
    memset(&meta, 0, sizeof meta); meta.content_type = 1; meta.title_id = tid; fx_fill(meta.key, 16);
    meta.sec[0].present = 1; meta.sec[0].fs_type = NX_FS_PFS0; meta.sec[0].crypt = 3; meta.sec[0].data_off = 0x200;
    { uint8_t *hash = fx_bytes(0x200); fx_put(&meta.sec[0].body, hash, 0x200); free(hash);
      FxEnt ce; snprintf(ce.name, sizeof ce.name, "%s_%016llx.cnmt", type == 0x81 ? "Patch" : "Application", (unsigned long long)tid); ce.p = cnmt.p; ce.n = cnmt.n;
      fx_fs0(&ce, 1, 0, &meta.sec[0].body); fx_hash_sec(&meta.sec[0]); }
    fx_nca(k, &meta, &mb);
    { uint8_t sha[32]; nx_sha256(mb.p, mb.n, sha); memcpy(meta.id, sha, 16); }
    for (int i = 0; i < NP; i++) { fx_hex(hex, n[i].id, 16); snprintf(e[i].name, sizeof e[i].name, "%s.nca", hex); e[i].p = nca[i].p; e[i].n = nca[i].n; }
    fx_hex(hex, meta.id, 16); snprintf(e[NP].name, sizeof e[NP].name, "%s.cnmt.nca", hex); e[NP].p = mb.p; e[NP].n = mb.n;
    fx_fs0(e, NP + 1, 0, &pfs); fx_write(path, pfs.p, pfs.n);
    for (int i = 0; i < NP; i++) { free(nca[i].p); free(n[i].sec[0].body.p); free(n[i].sec[1].body.p); }
    free(cnmt.p); free(mb.p); free(pfs.p); free(meta.sec[0].body.p);
}

// a probe on a thread of its own, which has not set a program (nx_program is each thread's): the size of the one title
static void *probe_thread(void *path) { static NxImportInfo info[4]; int n = 0; return !nximport_probe(path, info, 4, &n) && n == 1 ? &info[0].size : NULL; }

// main's build ID (first 16 bytes, hex) in a .nup's base package, "" when it cannot be read
static const char *build_in(const char *nup, const char *dir, const char *main);
static const char *build_of(const char *nup, const char *dir) { return build_in(nup, dir, "base/exefs/main"); }
// PEANUTS: the same of any package's main (program/<n>/base/exefs/main: the program n packages of one .nup, peanuts-docs/development/android/NUP.md Programs)
static const char *build_in(const char *nup, const char *dir, const char *main) {
    static char out[33]; char f[500]; uint8_t b[0x60]; out[0] = 0;
    snprintf(f, sizeof f, "%s/main.out", dir);
    if (nximport_nup_extract(nup, main, f)) return out;
    FILE *fp = fopen(f, "rb"); if (!fp) return out;
    if (fread(b, 1, sizeof b, fp) == sizeof b) fx_hex(out, b + 0x40, 16);
    fclose(fp); unlink(f); return out;
}

int main(void) {
    const char *td = getenv("TMPDIR"); char dir[400], keys[500], nsp[500], nup[500], tid[17], builds[NP][33]; uint64_t sizes[NP]; FxKeys k;
    snprintf(dir, sizeof dir, "%s/program_test-XXXXXX", td && *td ? td : "/tmp");
    if (!mkdtemp(dir)) { perror(dir); return 2; }
    snprintf(keys, sizeof keys, "%s/prod.keys", dir); fx_keys_make(&k, keys);
    if (nximport_keys(keys)) { printf("the fixture's keys do not load: %s\n", nximport_last_error()); return 2; }
#ifdef PN_NSP_TEST
    setenv("DM_NX_KEYS", keys, 1);   // the host reads its keys from there
#endif
    snprintf(nsp, sizeof nsp, "%s/multi.nsp", dir); snprintf(nup, sizeof nup, "%s/out.nup", dir); snprintf(tid, sizeof tid, "%016llx", (unsigned long long)TID);
    multi(&k, nsp, TID, 0x80, 0, builds, sizes);
    const char *in[] = { nsp };
    nximport_set_keep_base(0);

    { NxImportInfo info[4]; int n = 0; nximport_set_program(0);
      CHECK(!nximport_probe(nsp, info, 4, &n) && n == 1 && info[0].programs == 7, "probe: one title with programs 0, 1 and 2 (%d titles, mask 0x%x, %s)", n, n ? info[0].programs : 0, nximport_last_error());
      CHECK(n == 1 && info[0].size == sizes[0], "probe: the base's size is program 0's (%llu, want %llu)", n ? info[0].size : 0, (unsigned long long)sizes[0]); }
    // what an import of program n alone writes (Importer.sizes, the JNI probeProgram): with program n set, the base's size is program n's; and the setting is
    // this thread's, so a library probe on another thread meanwhile still reads program 0
    for (int p = 1; p < NP; p++) { NxImportInfo info[4]; int n = 0; nximport_set_program(p);
      CHECK(!nximport_probe(nsp, info, 4, &n) && n == 1 && info[0].size == sizes[p], "probe of program %d: its size (%llu, want %llu; %s)", p, n ? info[0].size : 0, (unsigned long long)sizes[p], nximport_last_error());
      pthread_t th; void *got = NULL;
      CHECK(!pthread_create(&th, NULL, probe_thread, nsp) && !pthread_join(th, &got) && got && *(unsigned long long *)got == sizes[0], "another thread's probe meanwhile: program 0's size (%llu)", got ? *(unsigned long long *)got : 0); }
    nximport_set_program(0);
    CHECK(!nximport_write_nup(nup, in, 1, tid, NULL, NULL) && !strcmp(build_of(nup, dir), builds[0]), "by default program 0, though its record is not the first (%s, want %s)", build_of(nup, dir), builds[0]);
    // PEANUTS: the default .nup also holds the other programs, as program/<n>/ packages of title ID + n, each with its own code
    for (int p = 1; p < NP; p++) { char sel[64]; snprintf(sel, sizeof sel, "program/%d/base/exefs/main", p);
      CHECK(!strcmp(build_in(nup, dir, sel), builds[p]), "the default .nup's program %d (%s, want %s; %s)", p, build_in(nup, dir, sel), builds[p], nximport_last_error()); }
    for (int p = 1; p < NP; p++) { nximport_set_program(p);
      CHECK(!nximport_write_nup(nup, in, 1, tid, NULL, NULL) && !strcmp(build_of(nup, dir), builds[p]), "program %d (%s, want %s; %s)", p, build_of(nup, dir), builds[p], nximport_last_error()); }
    nximport_set_program(3); remove(nup);
    CHECK(nximport_write_nup(nup, in, 1, tid, NULL, NULL) && strstr(nximport_last_error(), "has no program 3") && access(nup, F_OK),
          "a program the title does not have is refused, and nothing is written: \"%s\"", nximport_last_error());
    nximport_set_program(0);

    // A program's own ID (the application's + n), a collection's game: its .nup holds program n and program 0, whose RomFS the game mounts by index, and no
    // other program (the application's .nup minus the others: base is program 0's, program/<n>/base program n's). A direct folder of it whose manifest names
    // it, and its RomFS read where it is (nsp:<files>|tid/<its ID>), with no file of another program in sight
    for (int p = 1; p < NP; p++) {
        char mid[17], out[500], man[600], spec[700], want[64], other[64]; uint8_t b[8];
        snprintf(mid, sizeof mid, "%016llX", (unsigned long long)(TID + (uint64_t)p)); remove(nup);
        snprintf(want, sizeof want, "program/%d/base/exefs/main", p); snprintf(other, sizeof other, "program/%d/base/exefs/main", p == 1 ? 2 : 1);
        CHECK(!nximport_write_nup(nup, in, 1, mid, NULL, NULL) && !strcmp(build_of(nup, dir), builds[0]), "program %d by its own ID %s: program 0 as the .nup's base (%s, want %s; %s)", p, mid, build_of(nup, dir), builds[0], nximport_last_error());
        CHECK(!strcmp(build_in(nup, dir, want), builds[p]) && !build_in(nup, dir, other)[0], "and program %d as program/%d/, no other program (%s, want %s)", p, p, build_in(nup, dir, want), builds[p]);
        snprintf(out, sizeof out, "%s/direct%d", dir, p); snprintf(man, sizeof man, "%s/nsp-direct.tsv", out);
        CHECK(!nximport_extract_exefs(out, in, 1, mid, NULL, NULL), "a direct folder of program %d (%s)", p, nximport_last_error());
        { FILE *f = fopen(man, "r"); char l[200] = ""; int named = 0; while (f && fgets(l, sizeof l, f)) named |= !strncmp(l, "title_id\t", 9) && !strncmp(l + 9, mid, 16); if (f) fclose(f);
          CHECK(named, "its nsp-direct.tsv names program %d's own ID %s", p, mid); }
        snprintf(spec, sizeof spec, "nsp:%s|tid/%s", nsp, mid); snprintf(want, sizeof want, "program%d/file0.bin", p); snprintf(other, sizeof other, "program%d/file0.bin", p == 1 ? 2 : 1);
        CHECK(nximport_romfs_read_file(spec, want, b, sizeof b) == (int64_t)sizeof b, "%s reads program %d's own files (%s)", spec + strlen(nsp) + 4, p, nximport_last_error());
        CHECK(nximport_romfs_read_file(spec, other, b, sizeof b) < 0 && nximport_romfs_read_file(spec, "program0/file0.bin", b, sizeof b) < 0, "and no file of another program");
#ifdef PN_NSP_TEST
        char why[300] = ""; snprintf(spec, sizeof spec, "nsp:%s", nsp);
        romfs_img *m = pn_nsp_open(spec, TID + (uint64_t)p, NULL, why, sizeof why);   // the host, running program p: no tid/ in the spec, its own ID says which
        snprintf(want, sizeof want, "program%d", p);
        CHECK(m && has_dir(m, want) && !has_dir(m, "program0"), "the host running program %d reads its RomFS from the application's dumps (%s)", p, why);
        if (m) romfs_image_close(m);
#endif
    }
    { char spec[700]; uint8_t b[8]; snprintf(spec, sizeof spec, "nsp:%s|tid/%016llX", nsp, (unsigned long long)(TID + NP));
      CHECK(nximport_romfs_read_file(spec, "program0/file0.bin", b, sizeof b) < 0 && strstr(nximport_last_error(), "no program 3"), "tid/ of a program the dump lacks is refused (%s)", nximport_last_error()); }
#ifdef PN_NSP_TEST
    // the host running program 1 reads program 0's RomFS from the same dumps (tid/ of the application: the RomFS a game mounts by program index, DM_ROMFS_PROGRAM_0),
    // its main build not checked against program 1's own; a tid/ of another application is refused
    { char spec[700], why[300] = ""; snprintf(spec, sizeof spec, "nsp:%s|tid/%016llX", nsp, (unsigned long long)TID);
      romfs_img *m = pn_nsp_open(spec, TID + 1, builds[1], why, sizeof why);
      CHECK(m && has_dir(m, "program0") && !has_dir(m, "program1"), "the host running program 1 reads program 0's RomFS by tid/ (%s)", why); if (m) romfs_image_close(m);
      why[0] = 0; snprintf(spec, sizeof spec, "nsp:%s", nsp); m = pn_nsp_open(spec, TID + 1, builds[1], why, sizeof why);
      CHECK(m && has_dir(m, "program1"), "and its own with its main build checked (%s)", why); if (m) romfs_image_close(m);
      why[0] = 0; m = pn_nsp_open(spec, TID + 1, builds[0], why, sizeof why);
      CHECK(!m && strstr(why, "another version"), "its own with another main build is refused (%s)", why); if (m) romfs_image_close(m);
      why[0] = 0; snprintf(spec, sizeof spec, "nsp:%s|tid/%016llX", nsp, (unsigned long long)(TID + 0x10000 + 2));
      m = pn_nsp_open(spec, TID + 1, NULL, why, sizeof why);
      CHECK(!m && strstr(why, "not of the running game's application"), "the host refuses a tid/ of another application (%s)", why); if (m) romfs_image_close(m); }
#endif
    remove(nup);   // and the application's own ID imports every program again (a program's ID chose program n for its own import only)
    CHECK(!nximport_write_nup(nup, in, 1, tid, NULL, NULL) && !strcmp(build_in(nup, dir, "program/1/base/exefs/main"), builds[1]) && !strcmp(build_in(nup, dir, "program/2/base/exefs/main"), builds[2]),
          "the application's ID after a program's: every program again (%s)", nximport_last_error());
    { char mid[17]; snprintf(mid, sizeof mid, "%016llX", (unsigned long long)(TID + NP)); remove(nup);
      CHECK(nximport_write_nup(nup, in, 1, mid, NULL, NULL) && strstr(nximport_last_error(), "no program 3") && access(nup, F_OK), "the ID of a program the title does not have is refused: \"%s\"", nximport_last_error()); }

    // An update that carries each program whole (main, main.npdm and a RomFS of its own): the base package is left out for every program the .nup holds.
    // Program n alone (nximport_set_program) kept its base before: the loop looked at program 0 only
    { char upd[500], ub[NP][33], mid[17]; uint64_t us[NP]; snprintf(upd, sizeof upd, "%s/update.nsp", dir);
      multi(&k, upd, TID + 0x800, 0x81, 0x10000, ub, us);
      const char *both[] = { nsp, upd };
      nximport_set_program(1); remove(nup);
      CHECK(!nximport_write_nup(nup, both, 2, tid, NULL, NULL) && !build_of(nup, dir)[0] && !strcmp(build_in(nup, dir, "update/65536/exefs/main"), ub[1]),
            "program 1 alone with a whole update: its update and no base package (base %s, update %s; %s)", build_of(nup, dir), build_in(nup, dir, "update/65536/exefs/main"), nximport_last_error());
      nximport_set_program(0);
      snprintf(mid, sizeof mid, "%016llX", (unsigned long long)(TID + 2)); remove(nup);
      CHECK(!nximport_write_nup(nup, both, 2, mid, NULL, NULL) && !build_of(nup, dir)[0] && !build_in(nup, dir, "program/2/base/exefs/main")[0]
            && !strcmp(build_in(nup, dir, "update/65536/exefs/main"), ub[0]) && !strcmp(build_in(nup, dir, "program/2/update/65536/exefs/main"), ub[2]),
            "program 2 by its own ID with a whole update: programs 0 and 2 from the update, no base package (%s)", nximport_last_error());
      remove(nup); nximport_set_keep_base(1);
      CHECK(!nximport_write_nup(nup, both, 2, mid, NULL, NULL) && !strcmp(build_of(nup, dir), builds[0]) && !strcmp(build_in(nup, dir, "program/2/base/exefs/main"), builds[2]),
            "and with keep-base both bases stay (%s)", nximport_last_error());
      nximport_set_keep_base(0); }

    char cmd[600]; snprintf(cmd, sizeof cmd, "rm -rf '%s'", dir); if (system(cmd)) {}
    printf("program_test: %d checks, %d failed\n", checks, fails);
    return fails != 0;
}
