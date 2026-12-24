// DM_SAVE_ASYNC (hle_fs.c): a save Commit answered before its copy is made, on a Linux PC with real threads. The copy and the swap are plain ones here (packer/tests/
// test_android_saves.py checks Android's), and the copy is held at will, so each case knows what is in progress:
//   1. without the switch a Commit is on disk when it returns, and dm_fs_save_settle does nothing;
//   2. with it the Commit returns during the copy, a write, a second Commit, a mount and a read through a read-only mount wait for the copy, and what gets to the disk is the
//      state at the Commit;
//   3. a copy that fails is reported and leaves the committed save as it was; the next Commit has its files and is on disk when it returns, the one after it is in the background again;
//   4. dm_fs_save_settle waits for the copy, gives up after its time, and later Commits are on disk when they return;
//   5. a slow save folder: after a commit over the limit the next is on disk when it returns, and a quick one lets the one after it into the background again;
//   6. a storm: two files written as a pair, commits, and a reader of the committed folder's clone that must always find a whole pair.
// Build and run: make GAME=<id> peanuts-saveasync (engine/host/tests/Makefile)
#include "../hle.h"
#undef HLE_FORCE_BIG   // the big-stack stubs are arm64 assembly: registered as plain take-overs, as t_hid.c does
#define HLE_FORCE_BIG(mangled, why, ret, cname, ...) \
    static ret cname(__VA_ARGS__); \
    PLAT_TABLE(swforce) static const hle_force_ent hle_force_##cname = {mangled, (void *)cname, why}; \
    static ret cname(__VA_ARGS__)
#include <errno.h>
#include <pthread.h>
#include <stdatomic.h>
#include <stdio.h>
#include "../hle_fs.c"

struct dm_flags g_flag; uint64_t g_t0_ns;
uint64_t now_ns(void) { return plat_clock_ns(CLOCK_MONOTONIC); }
void dm_prof_add(int id, uint64_t ns, uint64_t b) { (void)id; (void)ns; (void)b; }
void dm_guest_write_prepare(void *a, size_t n) { (void)a; (void)n; }
extern int g_nfail;

static int checks, fails;
#define CHECK(c, ...) do { checks++; if (!(c)) { fails++; fprintf(stderr, "FAIL: " __VA_ARGS__); fputc('\n', stderr); } } while (0)
static pthread_mutex_t mu = PTHREAD_MUTEX_INITIALIZER; static pthread_cond_t cv = PTHREAD_COND_INITIALIZER;
static int hold, inside, fail_errno; static _Atomic int clones;
// the platform layer (plat.h): plain copies and renames
uint64_t plat_clock_ns(clockid_t c) { struct timespec t; clock_gettime(c, &t); return (uint64_t)t.tv_sec * 1000000000ull + (uint64_t)t.tv_nsec; }
void plat_thread_set_name(const char *name) { (void)name; }
int plat_clone_tree(const char *from, const char *to) {
    DIR *d = opendir(from); if (!d) return -1;
    if (mkdir(to, 0755)) { closedir(d); return -1; }
    for (struct dirent *e; (e = readdir(d)); ) if (strcmp(e->d_name, ".") && strcmp(e->d_name, "..")) {
        char x[1200], y[1200], buf[4096]; snprintf(x, sizeof x, "%s/%s", from, e->d_name); snprintf(y, sizeof y, "%s/%s", to, e->d_name);
        FILE *f = fopen(x, "r"), *g = fopen(y, "w"); size_t n; if (!f || !g) abort();
        while ((n = fread(buf, 1, sizeof buf, f))) fwrite(buf, 1, n, g);
        fclose(f); fclose(g);
    }
    closedir(d); return 0;
}
int plat_rename_swap(const char *a, const char *b) { char t[1200]; snprintf(t, sizeof t, "%s.t", b); return rename(b, t) || rename(a, b) || rename(t, a) ? -1 : 0; }
void plat_swap_recover(const char *b) { (void)b; }
int plat_update_tree(const char *from, const char *to) { (void)from; (void)to; return -1; }   // a mount copies the whole tree
ssize_t plat_getxattr(const char *path, const char *name, void *buf, size_t n) { (void)path; (void)name; (void)buf; (void)n; errno = PLAT_ENOATTR; return -1; }
int plat_setxattr(const char *path, const char *name, const void *buf, size_t n) { (void)path; (void)name; (void)buf; (void)n; return 0; }
int plat_removexattr(const char *path, const char *name) { (void)path; (void)name; errno = PLAT_ENOATTR; return -1; }
int plat_mem_region(uint64_t addr, uint64_t *start, uint64_t *size, int *prot) { (void)addr; (void)start; (void)size; (void)prot; return -1; }
void plat_sha256(const void *p, size_t n, uint8_t out[32]) { (void)p; (void)n; memset(out, 0, 32); }   // nup_image.h, not used here
static _Atomic int synced; void save_sync_committed(void) { atomic_fetch_add(&synced, 1); }   // save_sync.c
void save_sync_mount(const char *save, const char *title) { (void)save; (void)title; }
int plat_clone_changed(const char *work, const char *old, const char *neu) {
    (void)old;
    pthread_mutex_lock(&mu);
    inside++; pthread_cond_broadcast(&cv);
    while (hold) pthread_cond_wait(&cv, &mu);
    inside--; int e = fail_errno; fail_errno = 0;
    pthread_mutex_unlock(&mu);
    atomic_fetch_add(&clones, 1);
    if (e) { errno = e; return -1; }
    return plat_clone_tree(work, neu);
}
static void hold_set(int on) { pthread_mutex_lock(&mu); hold = on; pthread_cond_broadcast(&cv); pthread_mutex_unlock(&mu); }
static void wait_inside(void) { pthread_mutex_lock(&mu); while (!inside) pthread_cond_wait(&cv, &mu); pthread_mutex_unlock(&mu); }
static uint64_t ms(void) { return plat_clock_ns(CLOCK_MONOTONIC) / 1000000; }
static int same(const char *path, const char *s) {
    char b[64] = {0}; FILE *f = fopen(path, "r"); if (!f) return 0;
    size_t n = fread(b, 1, sizeof b - 1, f); fclose(f); return n == strlen(s) && !memcmp(b, s, n);
}
static Result put(const char *path, const char *s) {
    uint64_t h; Result r = h_fs_OpenFile(&h, path, MODE_WRITE); if (r) return r;
    r = h_fs_SetFileSize(h, (int64_t)strlen(s)); if (!r) r = h_fs_WriteFile(h, 0, s, strlen(s), NULL);
    h_fs_CloseFile(h); return r;
}
enum { JOB_PUT, JOB_COMMIT, JOB_MOUNT, JOB_REMOUNT, JOB_CREATE, JOB_DELETE, JOB_ROOPEN, JOB_ROCOUNT, JOB_ROLIST };
static char save[600]; static int mounted; static uint64_t ro_dir;
static Result ro_read(void) { uint64_t h; char s[64] = {0}; size_t n = 0; Result r = h_fs_OpenFile(&h, "ro:/a", MODE_READ); if (r) return r; r = h_fs_ReadFile(&n, h, 0, s, 63); h_fs_CloseFile(h); return r ? r : strcmp(s, "ronew") ? 1 : RES_OK; }
static Result ro_count(void) { int64_t n = 0; Result r = h_fs_DirCount(&n, ro_dir); return r ? r : n < 2; }
static Result ro_list(void) { static DirectoryEntry e[8]; int64_t n = 0; Result r = h_fs_ReadDirectory(&n, e, ro_dir, 8); return r; }
typedef struct { int what; _Atomic int begun, done; Result r; pthread_t t; } job;
static void *job_main(void *p) {
    job *j = p; atomic_store(&j->begun, 1);
    j->r = j->what == JOB_PUT ? put("save:/a", "new") : j->what == JOB_COMMIT ? h_fs_Commit("save") : j->what == JOB_MOUNT ? h_fs_MountSave(mounted++ ? "again" : "alias", NULL)
        : j->what == JOB_REMOUNT ? mount_rom_ex("third", save, 0, 1, 0, 0, 0) : j->what == JOB_CREATE ? h_fs_CreateFile("save:/made", 3) : j->what == JOB_DELETE ? h_fs_DeleteFile("save:/made")
        : j->what == JOB_ROOPEN ? ro_read() : j->what == JOB_ROCOUNT ? ro_count() : ro_list();
    atomic_store(&j->done, 1); return NULL;
}
static void job_start(job *j) { if (pthread_create(&j->t, NULL, job_main, j)) abort(); while (!atomic_load(&j->begun)) usleep(1000); }
static void settled(void) { dm_fs_save_settle(5000); g_async.ending = 0; }   // the copy is on disk, and the next commit may be made in the background again
static void *release_soon(void *p) { usleep(100000); hold_set(0); return p; }
static void storm(const char *root, int secs);

int main(void) {
    char root[512], a[700], b[700];
    snprintf(root, sizeof root, "%s/saveasync.XXXXXX", getenv("TMPDIR") ?: "/tmp"); if (!mkdtemp(root)) return 2;
    snprintf(save, sizeof save, "%s/save", root); mkdir(save, 0755); snprintf(a, sizeof a, "%s/a", save); snprintf(b, sizeof b, "%s/b", save);
    { FILE *f = fopen(a, "w"); fputs("old", f); fclose(f); f = fopen(b, "w"); fputs("old", f); fclose(f); }
    setenv("DM_SAVE", save, 1); unsetenv("DM_SAVE_ASYNC");
    CHECK(h_fs_MountSave("save", NULL) == RES_OK, "mount the save");

    // 1
    CHECK(put("save:/a", "one") == RES_OK && same(a, "old"), "a write stays in the work directory");
    CHECK(h_fs_Commit("save") == RES_OK && same(a, "one"), "without the switch the commit is on disk when it returns");
    CHECK(!g_async.up, "and made without a thread");
    dm_fs_save_settle(1000); CHECK(!g_async.ending, "nothing to settle without the switch");

    // 2
    g_async_once = (pthread_once_t)PTHREAD_ONCE_INIT; setenv("DM_SAVE_ASYNC", "1", 1); g_async.took = 0;
    CHECK(put("save:/a", "one") == RES_OK && h_fs_Commit("save") == RES_OK && !g_async.up && g_async.took, "the first commit of a run is on disk when it returns");
    g_async_max_ns = 60000000000ull; g_async_once = (pthread_once_t)PTHREAD_ONCE_INIT; g_async.on = -1;   // the held copies below are not a slow folder
    dm_fs_save_settle(1000); CHECK(g_async.ending && put("save:/a", "one") == RES_OK && h_fs_Commit("save") == RES_OK && !g_async.up && same(a, "one"), "settle before the first commit: that one is on disk when it returns"); g_async.ending = 0;
    CHECK(put("save:/a", "two") == RES_OK, "write"); hold_set(1);
    uint64_t t = ms(); CHECK(h_fs_Commit("save") == RES_OK && ms() - t < 1000, "the commit returns while the copy is held"); wait_inside();
    CHECK(same(a, "one"), "the committed save is still the one before");
    job c = {.what = JOB_COMMIT}, m = {.what = JOB_MOUNT}, w = {.what = JOB_PUT};
    job_start(&c); job_start(&m); usleep(100000);
    CHECK(!c.done && !m.done, "a second commit and a mount wait for the copy");
    hold_set(0); pthread_join(c.t, NULL); pthread_join(m.t, NULL); settled();
    CHECK(c.r == RES_OK && m.r == RES_OK && same(a, "two"), "and go on once it is on disk");
    CHECK(put("save:/a", "sav") == RES_OK, "the state at the commit"); hold_set(1); CHECK(h_fs_Commit("save") == RES_OK, "commit"); wait_inside();
    job_start(&w); usleep(100000); CHECK(!w.done, "a write during the copy waits");
    hold_set(0); pthread_join(w.t, NULL); settled();
    CHECK(w.r == RES_OK && same(a, "sav"), "the copy is the state at the commit, not the write after it");
    CHECK(h_fs_Commit("save") == RES_OK, "commit the write"); settled(); CHECK(same(a, "new"), "the write is in the next commit");

    // every kind of call that could change or replace a folder, each during a copy of its own
    static const char *const what[] = {"", "", "a mount", "a mount past the first check", "creating a file", "deleting a file"};
    for (int k = JOB_MOUNT; k <= JOB_DELETE; k++) {
        CHECK(put("save:/b", "bee") == RES_OK, "write"); hold_set(1); CHECK(h_fs_Commit("save") == RES_OK, "commit"); wait_inside();
        job j = {.what = k}; job_start(&j); usleep(50000); CHECK(!j.done, "%s during the copy waits", what[k]);
        hold_set(0); pthread_join(j.t, NULL); settled(); CHECK(j.r == RES_OK && same(b, "bee"), "%s goes on after it", what[k]);
    }
    // a read-only mount of the committed save sees what the Commit left, not the save before it nor the swap; the save's own mount reads during the copy
    CHECK(mount_rom_ex("ro", save, 1, 0, 1, 0, 0) == RES_OK, "mount read-only");
    static const char *const how[] = {"opening a file", "counting a directory", "listing a directory"};
    for (int k = JOB_ROOPEN; k <= JOB_ROLIST; k++) {
        CHECK(h_fs_OpenDirectory(&ro_dir, "ro:/", 3) == RES_OK && put("save:/a", "ronew") == RES_OK, "write"); hold_set(1); CHECK(h_fs_Commit("save") == RES_OK, "commit"); wait_inside();
        uint64_t h; t = ms(); CHECK(h_fs_OpenFile(&h, "save:/a", MODE_READ) == RES_OK && ms() - t < 1000, "the save's own mount reads during the copy"); h_fs_CloseFile(h);
        job j = {.what = k}; job_start(&j); usleep(50000); CHECK(!j.done, "%s through a read-only mount during the copy waits", how[k - JOB_ROOPEN]);
        hold_set(0); pthread_join(j.t, NULL); settled(); CHECK(j.r == RES_OK, "%s through a read-only mount after it (%#x)", how[k - JOB_ROOPEN], j.r); h_fs_CloseDirectory(ro_dir);
    }
    CHECK(put("save:/a", "new") == RES_OK && h_fs_Commit("save") == RES_OK, "commit"); settled();

    // 3
    int nf = g_nfail; pthread_mutex_lock(&mu); fail_errno = ENOSPC; pthread_mutex_unlock(&mu);
    CHECK(put("save:/a", "full") == RES_OK && h_fs_Commit("save") == RES_OK, "a commit whose copy will fail"); settled();
    CHECK(same(a, "new") && g_nfail == nf + 1, "the failure is reported and the committed save is unchanged");
    CHECK(put("save:/b", "bee") == RES_OK && h_fs_Commit("save") == RES_OK, "the next commit");
    CHECK(same(a, "full") && same(b, "bee") && g_nfail == nf + 1, "has the failed one's files too and is on disk when it returns");
    hold_set(1); t = ms(); CHECK(put("save:/b", "bee") == RES_OK && h_fs_Commit("save") == RES_OK && g_async.busy, "the one after it is in the background again"); hold_set(0); settled();
    // another save's commit does not end the rule: only one of the save whose copy failed
    char other[700], oa[800]; snprintf(other, sizeof other, "%s/other", root); mkdir(other, 0755); snprintf(oa, sizeof oa, "%s/a", other); { FILE *f = fopen(oa, "w"); fputs("old", f); fclose(f); }
    CHECK(mount_rom_ex("other", other, 0, 1, 0, 0, 0) == RES_OK, "mount another save");
    pthread_mutex_lock(&mu); fail_errno = ENOSPC; pthread_mutex_unlock(&mu); CHECK(put("save:/a", "full") == RES_OK && h_fs_Commit("save") == RES_OK, "a commit whose copy will fail"); settled();
    CHECK(put("other:/a", "oth") == RES_OK && h_fs_Commit("other") == RES_OK && same(oa, "oth"), "another save's commit is on disk when it returns");
    CHECK(put("save:/b", "bee") == RES_OK && h_fs_Commit("save") == RES_OK && !g_async.busy && same(a, "full"), "and the failed one's next commit still is");

    // 4
    CHECK(put("save:/a", "end1") == RES_OK, "write"); hold_set(1); CHECK(h_fs_Commit("save") == RES_OK, "commit"); wait_inside();
    t = ms(); dm_fs_save_settle(60); t = ms() - t; CHECK(t >= 40 && t < 2000 && same(a, "full"), "settle gives up after its time (%llu ms)", (unsigned long long)t);
    pthread_t rel; if (pthread_create(&rel, NULL, release_soon, NULL)) return 2;
    dm_fs_save_settle(5000); CHECK(same(a, "end1"), "settle returns when the copy is on disk"); pthread_join(rel, NULL);
    CHECK(put("save:/a", "end2") == RES_OK && h_fs_Commit("save") == RES_OK && same(a, "end2"), "a commit after it is on disk when it returns");
    g_async.ending = 0;

    // 5
    g_async_max_ns = 1; CHECK(put("save:/a", "slow") == RES_OK && h_fs_Commit("save") == RES_OK && !g_async.busy && same(a, "slow"), "after a slow commit the next is on disk when it returns");
    g_async_max_ns = 60000000000ull; hold_set(1); CHECK(put("save:/a", "fast") == RES_OK && h_fs_Commit("save") == RES_OK && g_async.busy, "after a quick one the next is in the background"); hold_set(0); settled();
    CHECK(same(a, "fast"), "and gets to the disk");

    storm(root, 2);
    rm_tree(root);
    printf("background save commit: %d checks, %d failed\n", checks, fails);
    return fails != 0;
}

// 6
static _Atomic int stop; static _Atomic int torn, commits_n, reads_n;
static pthread_mutex_t pair_mu = PTHREAD_MUTEX_INITIALIZER;   // as a game's save manager: no commit between the two writes of a pair
static void *pair_writer(void *p) {
    unsigned n = (unsigned)(uintptr_t)p;
    while (!stop) { char s[16]; snprintf(s, sizeof s, "%08u", n += 7);
        pthread_mutex_lock(&pair_mu); if (put("save:/a", s) || put("save:/b", s)) atomic_fetch_add(&torn, 1000); if (n & 1) { if (h_fs_Commit("save")) atomic_fetch_add(&torn, 1000); atomic_fetch_add(&commits_n, 1); }
        pthread_mutex_unlock(&pair_mu); }
    return NULL;
}
static void *clone_reader(void *p) {
    const char *root = p; char to[600], x[700], y[700]; snprintf(to, sizeof to, "%s/copy", root); snprintf(x, sizeof x, "%s/a", to); snprintf(y, sizeof y, "%s/b", to);
    while (!stop) { rm_tree(to); if (dm_fs_clone_committed(save, to)) { atomic_fetch_add(&torn, 1000); continue; }
        char s[64] = {0}; FILE *f = fopen(x, "r"); if (f) { size_t n = fread(s, 1, 63, f); s[n] = 0; fclose(f); } if (!same(y, s)) atomic_fetch_add(&torn, 1); atomic_fetch_add(&reads_n, 1); usleep(1000); }
    return NULL;
}
static void storm(const char *root, int secs) {
    pthread_t t[4];
    CHECK(put("save:/a", "start") == RES_OK && put("save:/b", "start") == RES_OK && h_fs_Commit("save") == RES_OK, "storm: a first pair"); settled();
    for (int i = 0; i < 3; i++) if (pthread_create(&t[i], NULL, pair_writer, (void *)(uintptr_t)(i * 1000 + 1))) abort();
    if (pthread_create(&t[3], NULL, clone_reader, (void *)root)) abort();
    sleep((unsigned)secs); atomic_store(&stop, 1); for (int i = 0; i < 4; i++) pthread_join(t[i], NULL);
    dm_fs_save_settle(5000);
    CHECK(!torn && commits_n > 20 && reads_n > 20, "storm: %d torn or failed over %d commits and %d reads", torn, commits_n, reads_n);
}
