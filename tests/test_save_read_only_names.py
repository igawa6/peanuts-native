"""A save mounted read-only (engine/host/hle_fs.c h_fs_MountSaveRO, nn::fs::MountSaveDataReadOnly, or a save that fell back to read-only at its mount) finds the files
committed after the game first looked into it. The names of a folder of game files are read once a run (dir_index_get); a save's folder changes at every Commit.
hle_fs.c is compiled whole and as it is, as if for Android arm64 (as engine/peanuts/import/tests/nsp_test.c does), and driven through the nn::fs calls a game makes.
The save copy, the journal and the attribute calls are plat_android.c's own, cut out of it by their comments. The rest of the host is stood in
(engine/host/tests/t_fs_stub.c): one user or two, no mods, no cloud sync, no guest threads. Skipped without a C compiler."""
from pathlib import Path
import os
import shutil
import subprocess
import sys
import tempfile
import unittest

REPO = Path(__file__).resolve().parents[1]
HOST = REPO / 'engine/host'
GAME = '0100000000010000'   # any profile does: dm.h wants a game's constants
NOT_FOUND, RES_FAIL = '!202', '2a2'

DRIVER = r'''
#include <dirent.h>
static int folders_read;   // how often hle_fs.c read a folder
static DIR *counted_opendir(const char *p) { folders_read++; return opendir(p); }
#define opendir counted_opendir
#include "hle.h"
#undef PLAT_TABLE
#define PLAT_TABLE(name) __attribute__((unused))
#undef HLE_FORCE_BIG
#define HLE_FORCE_BIG(mangled, why, ret, cname, ...) static ret cname(__VA_ARGS__) __attribute__((used)); static ret cname(__VA_ARGS__)
#include "hle_fs.c"
#undef opendir
#include <ftw.h>
#include <limits.h>
#include <sys/xattr.h>
#include <time.h>
#ifdef __APPLE__   // the Linux calls plat_android.c makes, by macOS's names; its nftw refuses a file as the root, which bionic's and glibc's take
static ssize_t absent(ssize_t r) { if (r < 0 && errno == ENOATTR) errno = ENODATA; return r; }
#define llistxattr(p, b, n) listxattr(p, b, n, XATTR_NOFOLLOW)
#define lgetxattr(p, k, v, n) absent(getxattr(p, k, v, n, 0, XATTR_NOFOLLOW))
#define lsetxattr(p, k, v, n, f) setxattr(p, k, v, n, 0, (f) | XATTR_NOFOLLOW)
#define lremovexattr(p, k) (int)absent(removexattr(p, k, XATTR_NOFOLLOW))
#define st_atim st_atimespec
#define st_mtim st_mtimespec
static int tree_walk(const char *p, int (*cb)(const char *, const struct stat *, int, struct FTW *), int n, int f) {
    struct stat st; if (!lstat(p, &st) && !S_ISDIR(st.st_mode)) return unlink(p);
    return nftw(p, cb, n, f);
}
#define nftw tree_walk
#endif
#include "plat_excerpt.c"
uint64_t plat_clock_ns(clockid_t c) { struct timespec t; clock_gettime(c, &t); return (uint64_t)t.tv_sec * 1000000000ull + (uint64_t)t.tv_nsec; }
int plat_mem_region(uint64_t a, uint64_t *s, uint64_t *n, int *p) { (void)a; (void)s; (void)n; (void)p; return -1; }
void plat_sha256(const void *p, size_t n, uint8_t out[32]) { (void)p; (void)n; memset(out, 0, 32); }
struct dm_flags g_flag; uint64_t g_t0_ns; uint64_t now_ns(void) { return plat_clock_ns(CLOCK_MONOTONIC); }
void dm_guest_write_prepare(void *a, size_t n) { (void)a; (void)n; }
void save_sync_mount(const char *save, const char *title) { (void)save; (void)title; }
void save_sync_committed(void) {}
extern int g_test_users;   // t_fs_stub.c: the console's users

static Result put_text(const char *path, const char *s) {   // a game's save write: the file made when it is missing, sized, written, closed
    uint64_t h; Result r = h_fs_OpenFile(&h, path, MODE_WRITE);
    if (r == RES_PATH_NOT_FOUND && !(r = h_fs_CreateFile(path, 0))) r = h_fs_OpenFile(&h, path, MODE_WRITE);
    if (r) return r;
    if (!(r = h_fs_SetFileSize(h, (int64_t)strlen(s)))) r = h_fs_WriteFile(h, 0, s, strlen(s), NULL);
    h_fs_CloseFile(h); return r;
}
static void show(const char *path) {
    uint64_t h; char b[256]; size_t n = 0; Result r = h_fs_OpenFile(&h, path, MODE_READ);
    if (r) { printf("!%x\n", r); return; }
    r = h_fs_ReadFile(&n, h, 0, b, sizeof b - 1); h_fs_CloseFile(h);
    if (r) printf("!%x\n", r); else { b[n] = 0; printf("%s\n", b); }
}
static void list(const char *path) {
    static DirectoryEntry e[64]; uint64_t d; int64_t n = 0; Result r = h_fs_OpenDirectory(&d, path, DIRMODE_DIR | DIRMODE_FILE);
    if (!r) { r = h_fs_ReadDirectory(&n, e, d, 64); h_fs_CloseDirectory(d); }
    if (r) printf("!%x", r); else for (int64_t i = 0; i < n; i++) printf("%s ", e[i].name);
    puts("");
}
int main(int argc, char **argv) {   // one call an argument, "what name rest"; one answer a line: a Result in hex, what was read (!<Result> when it was not), or the names listed
    g_test_users = atoi(getenv("USERS"));
    for (int i = 1; i < argc; i++) {
        char *a[3] = {0}; int n = 0; for (char *t = strtok(argv[i], " "); t && n < 3; t = strtok(NULL, " ")) a[n++] = t;
        const char *c = a[0];
        if (!strcmp(c, "mount")) printf("%x\n", h_fs_MountSave(a[1], NULL));
        else if (!strcmp(c, "mount_read_only")) printf("%x\n", h_fs_MountSaveRO(a[1], 0, NULL));
        else if (!strcmp(c, "mount_rom")) printf("%x\n", h_fs_MountRom(a[1], NULL, 0));
        else if (!strcmp(c, "unmount")) { h_fs_Unmount(a[1]); puts("0"); }
        else if (!strcmp(c, "commit")) printf("%x\n", h_fs_Commit(a[1]));
        else if (!strcmp(c, "mkdir")) printf("%x\n", h_fs_CreateDirectory(a[1]));
        else if (!strcmp(c, "write")) printf("%x\n", put_text(a[1], a[2]));
        else if (!strcmp(c, "read")) show(a[1]);
        else if (!strcmp(c, "list")) list(a[1]);
        else if (!strcmp(c, "folders_read")) { printf("%d\n", folders_read); folders_read = 0; }
        else return 3;
    }
    return 0;
}
'''


def plat_excerpt():
    """plat_android.c's save copy, journal and extended attributes, as they are"""
    s = (HOST / 'plat/plat_android.c').read_text(encoding='utf-8')
    return s[s.index('// No copy-on-write clone on ext4'):s.index('// ---- Device ----')]


@unittest.skipUnless(shutil.which('cc'), 'needs a C compiler')
class SaveReadOnlyNames(unittest.TestCase):
    maxDiff = None

    @classmethod
    def setUpClass(cls):
        cls.build = tempfile.TemporaryDirectory(); b = Path(cls.build.name)
        (b / 'plat_excerpt.c').write_text(plat_excerpt(), encoding='utf-8')
        (b / 'driver.c').write_text(DRIVER, encoding='utf-8')
        flags = ['-D_GNU_SOURCE', '-D__ANDROID__=1', '-D_ASM_X86_SIGCONTEXT_H']
        if sys.platform == 'darwin':   # the two Linux headers plat.h names, for declarations nothing here uses
            (b / 'asm').mkdir(); (b / 'asm/sigcontext.h').write_text(''); (b / 'ucontext.h').write_text('#include <signal.h>\n')
            flags.append('-D_DARWIN_C_SOURCE')
        if os.uname().machine not in ('aarch64', 'arm64'): flags.append('-D__aarch64__=1')
        subprocess.run([sys.executable, str(REPO / 'games/game.py'), 'header', GAME, str(b / 'game_profile.h')], check=True, capture_output=True)
        r = subprocess.run(['cc', '-std=gnu11', '-O1', '-g', '-w', *flags, '-I', str(b), '-I', str(HOST), '-o', str(b / 'driver'),
                            str(b / 'driver.c'), str(HOST / 'tests/t_fs_stub.c'), '-lpthread'], capture_output=True, text=True)
        assert r.returncode == 0, r.stderr[-4000:]
        cls.exe = b / 'driver'

    @classmethod
    def tearDownClass(cls):
        cls.build.cleanup()

    def setUp(self):
        tmp = tempfile.TemporaryDirectory(); self.addCleanup(tmp.cleanup)
        self.d = Path(tmp.name); self.save = self.d / 'save'; self.save.mkdir()
        (self.save / 'old.bin').write_text('old')

    def run_game(self, calls, users=1, **env):
        """one run of the game: calls is [(what it calls, the answer it should get)]; every answer is checked"""
        r = subprocess.run([str(self.exe), *(c for c, _ in calls)], capture_output=True, text=True, timeout=60,
                           env=dict(os.environ, DM_SAVE=str(self.save), DM_ROMFS=str(self.d / 'romfs'), USERS=str(users), **env))
        self.assertEqual(r.returncode, 0, r.stderr[-3000:])
        got = [' '.join(sorted(x.split())) for x in r.stdout.splitlines()]
        self.assertEqual([f'{c}: {a}' for (c, _), a in zip(calls, got, strict=True)], [f'{c}: {a}' for c, a in calls])

    SAVES = [('mount save', '0'), ('write save:/old.bin changed', '0'), ('write save:/new.bin made', '0'), ('mkdir save:/slot', '0'), ('write save:/slot/new.bin inside', '0'),
             ('commit save', '0'), ('unmount save', '0')]
    READS = [('mount_read_only ro', '0'), ('list ro:/', 'new.bin old.bin slot'), ('read ro:/old.bin', 'changed'), ('read ro:/new.bin', 'made'), ('read ro:/slot/new.bin', 'inside'),
             ('write ro:/new.bin lost', RES_FAIL), ('unmount ro', '0')]

    def test_no_look_before_the_save(self):
        self.run_game(self.SAVES + self.READS)

    def test_a_look_before_the_save(self):
        look = [('mount_read_only ro', '0'), ('read ro:/old.bin', 'old'), ('read ro:/new.bin', NOT_FOUND), ('read ro:/slot/new.bin', NOT_FOUND), ('unmount ro', '0')]
        for users in (1, 2):
            with self.subTest(users=users):
                shutil.rmtree(self.save); self.save.mkdir(); (self.save / 'old.bin').write_text('old')
                self.run_game(look + self.SAVES + self.READS, users)

    def test_a_save_that_fell_back_to_read_only(self):
        """the work copy fails at the first mount (hle_fs.c's own injection, a full storage), and a second name over the same save, mounted later, saves"""
        self.run_game([('mount one', '0'), ('read one:/old.bin', 'old'), ('write one:/old.bin lost', RES_FAIL), ('read one:/new.bin', NOT_FOUND),
                       ('mount two', '0'), ('write two:/new.bin made', '0'), ('commit two', '0'),
                       ('list one:/', 'new.bin old.bin'), ('read one:/new.bin', 'made')], DM_TEST_FS_FAILAT='mountclone:1')

    def test_game_files_keep_their_index(self):
        """a folder of the game's files is read once, however many files are opened in it"""
        (self.d / 'romfs/sound').mkdir(parents=True)
        for i in range(20): (self.d / f'romfs/sound/{i}.bin').write_text(str(i))
        self.run_game([('mount_rom rom', '0'), ('folders_read', '0'), *((f'read rom:/sound/{i}.bin', str(i)) for i in range(20)), ('read rom:/sound/none.bin', NOT_FOUND),
                       ('folders_read', '2')])


if __name__ == '__main__':
    unittest.main()
