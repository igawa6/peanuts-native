"""A save whose work copy could not be made at its mount (engine/host/hle_fs.c mount_rom_ex: a full storage) is mounted read-only and set up again at the game's next mount
of the name, so saves are written again in the same run once the storage has room.
hle_fs.c is compiled whole and as it is, as if for Android arm64 (as engine/peanuts/import/tests/nsp_test.c does), and driven through the nn::fs calls a game makes.
The save copy, the journal and the attribute calls are plat_android.c's own, cut out of it by their comments; their write(2) goes through a storage with a set amount
of room (short writes, then ENOSPC). The rest of the host is stood in (engine/host/tests/t_fs_stub.c): one user or two, no mods, no cloud sync, no guest threads.
Skipped without a C compiler."""
from pathlib import Path
import os
import shutil
import subprocess
import sys
import tempfile
import threading
import unittest

REPO = Path(__file__).resolve().parents[1]
HOST = REPO / 'engine/host'
GAME = '0100000000010000'   # any profile does: dm.h wants a game's constants
RES_FAIL, NAME_HELD = '2a2', '7802'

DRIVER = r'''
#include "hle.h"
#undef PLAT_TABLE
#define PLAT_TABLE(name) __attribute__((unused))
#undef HLE_FORCE_BIG
#define HLE_FORCE_BIG(mangled, why, ret, cname, ...) static ret cname(__VA_ARGS__) __attribute__((used)); static ret cname(__VA_ARGS__)
#include "hle_fs.c"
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
// the storage: room bytes are left for what plat_android.c writes, -1 as many as it wants
static long room = -1;
static ssize_t room_write(int fd, const void *b, size_t n) {
    if (room < 0) return write(fd, b, n);
    if (!room && n) { errno = ENOSPC; return -1; }
    if (n > (size_t)room) n = (size_t)room;
    room -= (long)n; return write(fd, b, n);
}
#define write room_write
#include "plat_excerpt.c"
#undef write
uint64_t plat_clock_ns(clockid_t c) { struct timespec t; clock_gettime(c, &t); return (uint64_t)t.tv_sec * 1000000000ull + (uint64_t)t.tv_nsec; }
int plat_mem_region(uint64_t a, uint64_t *s, uint64_t *n, int *p) { (void)a; (void)s; (void)n; (void)p; return -1; }
void plat_sha256(const void *p, size_t n, uint8_t out[32]) { (void)p; (void)n; memset(out, 0, 32); }
struct dm_flags g_flag; uint64_t g_t0_ns; uint64_t now_ns(void) { return plat_clock_ns(CLOCK_MONOTONIC); }
void dm_guest_write_prepare(void *a, size_t n) { (void)a; (void)n; }
void save_sync_mount(const char *save, const char *title) { (void)save; (void)title; }
void save_sync_committed(void) {}
extern int g_nfail, g_test_users;   // t_fs_stub.c: the calls to front_save_failed, the console's users

static uint64_t handle[4];
static Result put_text(const char *path, const char *s) {   // a game's save write: the file made when it is missing, sized, written, closed
    uint64_t h; Result r = h_fs_OpenFile(&h, path, MODE_WRITE);
    if (r == RES_PATH_NOT_FOUND && !(r = h_fs_CreateFile(path, 0))) r = h_fs_OpenFile(&h, path, MODE_WRITE);
    if (r) return r;
    if (!(r = h_fs_SetFileSize(h, (int64_t)strlen(s)))) r = h_fs_WriteFile(h, 0, s, strlen(s), NULL);
    h_fs_CloseFile(h); return r;
}
static void show(uint64_t h) {
    char b[256]; size_t n = 0; Result r = h_fs_ReadFile(&n, h, 0, b, sizeof b - 1);
    if (r) printf("!%x\n", r); else { b[n] = 0; printf("%.40s\n", b); }
}
int main(void) {   // one command a line, one answer a line: a Result in hex, or what was read (!<Result> when it was not)
    char l[1200]; setvbuf(stdout, NULL, _IOLBF, 0); g_test_users = atoi(getenv("USERS"));
    while (fgets(l, sizeof l, stdin)) {
        char *a[4] = {0}; int n = 0; for (char *t = strtok(l, " \n"); t && n < 4; t = strtok(NULL, " \n")) a[n++] = t;
        const char *c = n ? a[0] : "";
        if (!strcmp(c, "room")) { room = atol(a[1]); puts("0"); }
        else if (!strcmp(c, "mount")) printf("%x\n", h_fs_MountSave(a[1], NULL));
        else if (!strcmp(c, "unmount")) { h_fs_Unmount(a[1]); puts("0"); }
        else if (!strcmp(c, "commit")) printf("%x\n", h_fs_Commit(a[1]));
        else if (!strcmp(c, "commit_list")) { const char *names[1] = {a[1]}; printf("%x\n", h_fs_CommitList(names, 1)); }
        else if (!strcmp(c, "write")) printf("%x\n", put_text(a[1], a[2]));
        else if (!strcmp(c, "read")) { uint64_t h; Result r = h_fs_OpenFile(&h, a[1], MODE_READ); if (r) printf("!%x\n", r); else { show(h); h_fs_CloseFile(h); } }
        else if (!strcmp(c, "open")) printf("%x\n", h_fs_OpenFile(&handle[atoi(a[1])], a[2], MODE_READ));
        else if (!strcmp(c, "read_handle")) show(handle[atoi(a[1])]);
        else if (!strcmp(c, "write_handle")) printf("%x\n", h_fs_WriteFile(handle[atoi(a[1])], 0, a[2], strlen(a[2]), NULL));
        else if (!strcmp(c, "close")) { h_fs_CloseFile(handle[atoi(a[1])]); puts("0"); }
        else if (!strcmp(c, "notices")) printf("%d\n", g_nfail);
        else { printf("? %s\n", c); return 3; }
    }
    return 0;
}
'''


def plat_excerpt():
    """plat_android.c's save copy, journal and extended attributes, as they are"""
    s = (HOST / 'plat/plat_android.c').read_text(encoding='utf-8')
    return s[s.index('// No copy-on-write clone on ext4'):s.index('// ---- Device ----')]


def tree(d):
    """{relative path: (mode, modification time, bytes or None for a folder)} of everything under d"""
    out = {}
    for p in [d, *sorted(d.rglob('*'))]:
        st = p.stat()
        out[str(p.relative_to(d))] = (st.st_mode, None if p.is_dir() else st.st_mtime_ns, None if p.is_dir() else p.read_bytes())
    return out


@unittest.skipUnless(shutil.which('cc'), 'needs a C compiler')
class SaveMountRetry(unittest.TestCase):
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
        self.d = Path(tmp.name); self.save = self.d / 'save'; (self.save / 'slot').mkdir(parents=True)
        (self.save / 'a.bin').write_text('old'); (self.save / 'slot/b.bin').write_text('slot'); (self.save / 'big.bin').write_bytes(bytes(range(256)) * 400)

    def start(self, users=1):
        """one run of the game; returns the function that makes its calls"""
        log = open(self.d / 'log.txt', 'w'); self.addCleanup(log.close)
        p = subprocess.Popen([str(self.exe)], stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=log, text=True, env=dict(os.environ, DM_SAVE=str(self.save), USERS=str(users)))
        timer = threading.Timer(60, p.kill); timer.start()

        def end():
            timer.cancel(); p.stdin.close(); p.wait(); p.stdout.close()
        self.addCleanup(end)

        def call(*words):
            p.stdin.write(' '.join(map(str, words)) + '\n'); p.stdin.flush()
            r = p.stdout.readline()
            self.assertTrue(r.endswith('\n'), f'the host stopped at {words}: ' + (self.d / 'log.txt').read_text()[-3000:])
            return r[:-1]
        call.end = end
        return call

    def red(self, text):
        return sum(text in x and '[RED]' in x for x in (self.d / 'log.txt').read_text().splitlines())

    def full_storage(self, users):
        before = tree(self.save); game = self.start(users)
        game('room', 5000)                                       # room for a part of big.bin's copy
        for _ in range(3):                                       # every mount while the storage is full: the committed save, read-only, untouched
            self.assertEqual(game('mount', 'save'), '0')
            self.assertEqual(game('read', 'save:/a.bin'), 'old')
            self.assertEqual(game('write', 'save:/a.bin', 'lost'), RES_FAIL)
            self.assertEqual(game('commit', 'save'), '0')            # as it always answered: nothing to commit
            self.assertEqual(game('commit_list', 'save'), RES_FAIL)
            self.assertEqual(game('mount', 'save'), NAME_HELD)       # no attempt while the game holds the name
            game('unmount', 'save')
            self.assertEqual(tree(self.save), before)
        game('room', -1)                                         # the player frees some space
        self.assertEqual(game('mount', 'save'), '0')
        self.assertEqual(tree(self.save), before)
        self.assertEqual(game('read', 'save:/a.bin'), 'old')
        self.assertEqual(game('write', 'save:/a.bin', 'new'), '0', 'the save is written again in the same run')
        self.assertEqual(game('write', 'save:/c.bin', 'made'), '0')
        self.assertEqual(tree(self.save), before, 'nothing reaches the committed save before Commit')
        self.assertEqual(game('commit', 'save'), '0')
        self.assertEqual((self.save / 'a.bin').read_text(), 'new')
        self.assertEqual((self.save / 'c.bin').read_text(), 'made')
        after = tree(self.save)
        self.assertEqual({k: v for k, v in after.items() if k in ('big.bin', 'slot/b.bin')}, {k: v for k, v in before.items() if k in ('big.bin', 'slot/b.bin')})
        self.assertEqual(sorted(p.name for p in self.d.iterdir()), ['log.txt', 'save', 'save.work'], 'no journal or copy left')
        return game

    def test_saves_are_written_again_once_the_storage_has_room(self):
        game = self.full_storage(users=1)
        self.assertEqual(game('notices'), '1', 'the front end is told once for one blocked save')
        self.assertEqual(self.red('save transaction: '), 1, 'and so is the log')
        game.end()
        game = self.start()
        game('mount', 'save')
        self.assertEqual(game('read', 'save:/a.bin'), 'new', 'the next start reads it')

    def test_two_users(self):
        self.full_storage(users=2)

    def test_an_unfinished_journal_waits_for_the_next_start(self):
        """a commit stopped after its marker (.pend1 names the new version in .new), and a storage too full to finish it at the first mount: the game reads the older
        save, so the newer one is not put under it in the middle of the run, where the game's next Commit would write over it"""
        new = self.d / 'save.new'; shutil.copytree(self.save, new)
        (new / 'a.bin').write_text('newer'); (new / 'added.bin').write_text('added')
        (self.d / 'save.pend1').write_text(str(new))
        game = self.start(); game('room', 0)
        for room in (0, -1):
            game('room', room); game('mount', 'save')
            self.assertEqual(game('read', 'save:/a.bin'), 'old')
            self.assertEqual(game('write', 'save:/a.bin', 'lost'), RES_FAIL)
            self.assertEqual(game('commit', 'save'), '0')
            game('unmount', 'save')
        self.assertEqual(self.red('could not be finished'), 1)
        self.assertEqual((new / 'a.bin').read_text(), 'newer')
        game.end()
        game = self.start()
        game('mount', 'save')
        self.assertEqual((game('read', 'save:/a.bin'), game('read', 'save:/added.bin')), ('newer', 'added'), 'the next start finishes the journal')
        self.assertEqual(game('write', 'save:/a.bin', 'newest'), '0')
        self.assertEqual(game('commit', 'save'), '0')
        self.assertEqual(((self.save / 'a.bin').read_text(), (self.save / 'added.bin').read_text()), ('newest', 'added'))

    def test_pending_writes_stay(self):
        """one user: what a game wrote and did not commit is still there when it mounts the name again, also with the storage full"""
        before = tree(self.save); game = self.start()
        game('mount', 'save')
        self.assertEqual(game('write', 'save:/a.bin', 'pending'), '0')
        game('unmount', 'save'); game('room', 0); game('mount', 'save')
        self.assertEqual(game('read', 'save:/a.bin'), 'pending')
        self.assertEqual(tree(self.save), before)
        game('room', -1)
        self.assertEqual(game('commit', 'save'), '0')
        self.assertEqual((self.save / 'a.bin').read_text(), 'pending')
        self.assertEqual(game('notices'), '0')

    def test_two_names_over_one_save(self):
        """a name that fell back to read-only joins the transaction another name has since opened on the save, with that one's writes in it"""
        game = self.start(); game('room', 0)
        game('mount', 'one'); game('mount', 'two')
        self.assertEqual(game('write', 'one:/a.bin', 'lost'), RES_FAIL)
        game('room', -1)
        game('unmount', 'two'); game('mount', 'two')
        self.assertEqual(game('write', 'two:/a.bin', 'pending'), '0')
        self.assertEqual(game('read', 'one:/a.bin'), 'old', 'the name the game still holds stays on the committed save')
        self.assertEqual(game('write', 'one:/a.bin', 'lost'), RES_FAIL)
        game('unmount', 'one'); game('mount', 'one')
        self.assertEqual(game('read', 'one:/a.bin'), 'pending')
        self.assertEqual(game('write', 'one:/slot/b.bin', 'both'), '0')
        self.assertEqual(game('read', 'two:/slot/b.bin'), 'both')
        self.assertEqual((self.save / 'a.bin').read_text(), 'old')
        self.assertEqual(game('commit', 'one'), '0')
        self.assertEqual(((self.save / 'a.bin').read_text(), (self.save / 'slot/b.bin').read_text()), ('pending', 'both'))

    def test_a_file_left_open(self):
        """a file opened on the read-only mount and closed only after the next one: it reads what it had, takes no write, and refuses no commit"""
        game = self.start(); game('room', 0)
        game('mount', 'save')
        self.assertEqual(game('open', 0, 'save:/a.bin'), '0')
        game('unmount', 'save'); game('room', -1); game('mount', 'save')
        self.assertEqual(game('write', 'save:/a.bin', 'new'), '0')
        self.assertEqual(game('write_handle', 0, 'lost'), RES_FAIL)
        self.assertEqual(game('read_handle', 0), 'old')
        self.assertEqual(game('commit', 'save'), '0')
        self.assertEqual(game('read_handle', 0), 'old')
        game('close', 0)
        self.assertEqual((self.save / 'a.bin').read_text(), 'new')
        self.assertEqual(game('write', 'save:/a.bin', 'newer'), '0')
        self.assertEqual(game('commit', 'save'), '0')
        self.assertEqual((self.save / 'a.bin').read_text(), 'newer')


if __name__ == '__main__':
    unittest.main()
