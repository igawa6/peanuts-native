// html_test: a title's HTML document goes into its package as manual_html (nximport.c, add_html), with no game data: the fixture's dumps (nsp_fixture.h) with one
#define _GNU_SOURCE
#include "nximport.h"
#include "nsp_fixture.h"
#include <dirent.h>
#include <fcntl.h>
#include <unistd.h>

static int fails, checks;
#define CHECK(c, ...) do { checks++; if (!(c)) { fails++; printf("FAIL line %d: ", __LINE__); printf(__VA_ARGS__); printf("\n"); } } while (0)
static const uint64_t TID = 0x0100FACE00C0C000ull;

typedef struct Seen { char s[2000]; } Seen;
static int see(void *u, const char *path, unsigned long long size, unsigned long long off, int codec) {
    Seen *k = u; (void)off; (void)codec; if (strstr(path, "/manual_html/")) snprintf(k->s + strlen(k->s), sizeof k->s - strlen(k->s), "%s=%llu ", path, size); return 0;
}
// An import of n files; the pages the .nup holds in s, what the importer wrote to stderr in err
static int import(const char *nup, const char **in, int n, const char *tid, const char *dir, Seen *s, char *err, size_t errn) {
    char f[600]; snprintf(f, sizeof f, "%s/stderr.txt", dir); s->s[0] = 0;
    int fd = open(f, O_RDWR | O_CREAT | O_TRUNC, 0600), keep = dup(2); if (fd < 0 || keep < 0) abort();
    fflush(stderr); dup2(fd, 2);
    int rc = nximport_write_nup(nup, in, n, tid, NULL, NULL);
    fflush(stderr); dup2(keep, 2); close(keep);
    ssize_t got = pread(fd, err, errn - 1, 0); err[got > 0 ? got : 0] = 0; close(fd); unlink(f);
    return rc || nximport_verify_nup(nup, see, s);
}

int main(void) {
    const char *td = getenv("TMPDIR"); char dir[400], keys[500], nup[500], tid[17], err[4096]; FxKeys k; FxGame g, u; Seen s;
    static const FxHtml base[] = { { "html-document/a.htdocs/index.html", "<p>base</p>" }, { "html-document/s.htdocs/s.htm", "save" } }, upd[] = { { "html-document/a.htdocs/index.html", "<p>the update's</p>" } };
    snprintf(dir, sizeof dir, "%s/html_test-XXXXXX", td && *td ? td : "/tmp");
    if (!mkdtemp(dir)) { perror(dir); return 2; }
    snprintf(keys, sizeof keys, "%s/prod.keys", dir); fx_keys_make(&k, keys);
    if (nximport_keys(keys)) { printf("the fixture's keys do not load: %s\n", nximport_last_error()); return 2; }
    snprintf(nup, sizeof nup, "%s/out.nup", dir); snprintf(tid, sizeof tid, "%016llx", (unsigned long long)TID);

    uint64_t st = fx_state;
    fx_html = base; fx_html_n = 2; fx_game(&k, dir, "base", TID, 0, 0, &g);   // its base and its update have the same two pages
    fx_state = st; fx_html = upd; fx_html_n = 1; fx_game(&k, dir, "upd", TID, 0, 0, &u);   // the same game, whose update has another document
    { const char *in[] = { g.base }; nximport_set_keep_base(1);
      CHECK(!import(nup, in, 1, tid, dir, &s, err, sizeof err) && !strcmp(s.s, "base/manual_html/html-document/a.htdocs/index.html=11 base/manual_html/html-document/s.htdocs/s.htm=4 "), "the base's pages: %s (%s)", s.s, nximport_last_error()); }
    { const char *in[] = { g.base, u.upd };
      CHECK(!import(nup, in, 2, tid, dir, &s, err, sizeof err) && strstr(s.s, "update/131072/manual_html/html-document/a.htdocs/index.html=19 ") && !strstr(s.s, "update/131072/manual_html/html-document/s.htdocs"),
            "an update with a document of its own: that one: %s (%s)", s.s, nximport_last_error()); }
    fx_state = st; fx_html = NULL; fx_game(&k, dir, "none", TID, 0, 0, &u);
    nximport_set_keep_base(0);   // the base package goes, as the app's import has it: the update's package is the one that plays
    { const char *in[] = { g.base, u.upd };
      CHECK(!import(nup, in, 2, tid, dir, &s, err, sizeof err) && !strcmp(s.s, "update/131072/manual_html/html-document/a.htdocs/index.html=11 update/131072/manual_html/html-document/s.htdocs/s.htm=4 "),
            "an update without one keeps the base's: %s (%s)", s.s, nximport_last_error()); CHECK(!strstr(err, "HTML document"), "nothing said: %s", err); }
    { const char *in[] = { u.base, u.upd }; CHECK(!import(nup, in, 2, tid, dir, &s, err, sizeof err) && !s.s[0], "a game without one: none: %s (%s)", s.s, nximport_last_error()); }
    fx_state = st; fx_html = base; fx_html_n = 2; fx_html_missing = 1; fx_game(&k, dir, "cut", TID, 0, 0, &u); fx_html_missing = 0;
    { const char *in[] = { u.base, u.upd }; CHECK(!import(nup, in, 2, tid, dir, &s, err, sizeof err) && !s.s[0], "a dump trimmed of its document imports without it: %s (%s)", s.s, nximport_last_error()); }
    {   // a damaged document in the base's file. The game imports, without the pages, and stderr says why
        fx_state = st; fx_game(&k, dir, "bad", TID, 0, 0, &u);
        FILE *f = fopen(u.base, "r+b"); if (!f) abort();
        // the document's NCA is the file's last entry: its RomFS image, the last 0x400 bytes, is written over
        uint8_t junk[0x400]; memset(junk, 0x55, sizeof junk); fseek(f, -(long)sizeof junk, SEEK_END); fwrite(junk, 1, sizeof junk, f); fclose(f);
        const char *in[] = { u.base };
        CHECK(!import(nup, in, 1, tid, dir, &s, err, sizeof err), "a game whose document is damaged imports (%s)", nximport_last_error());
        CHECK(!s.s[0] && strstr(err, "the HTML document") && strstr(err, "is left out"), "without its pages, and says so: \"%s\" \"%s\"", s.s, err); }

    { DIR *d = opendir(dir); struct dirent *e; char p[900]; while (d && (e = readdir(d))) if (e->d_name[0] != '.') { snprintf(p, sizeof p, "%s/%s", dir, e->d_name); remove(p); } if (d) closedir(d); rmdir(dir); }
    printf("%s: %d checks, %d failed\n", fails ? "FAIL" : "PASS", checks, fails);
    return fails != 0;
}
