// behind_test: how a long copy keeps its page cache small (nx_behind.h, GitHub issues #124 and #979), with the two system calls stood in by the test, so it
// runs on any PC and sees each of them. No game data. ncz_behind_test (CMakeLists.txt) runs whole imports with the real calls at a window of a few KB.
#define _FILE_OFFSET_BITS 64
#define _GNU_SOURCE
#include <errno.h>
#include <fcntl.h>
#include <stdint.h>
#include <stdio.h>
#include <string.h>
#include <sys/types.h>
#include <unistd.h>

static char calls[4000]; static int sync_err[8], nerr;
static void said(const char *s) { strncat(calls, s, sizeof calls - strlen(calls) - 1); }
static int t_sync(int fd) {
    char s[40]; snprintf(s, sizeof s, "sync %d; ", fd); said(s);
    if (!nerr) return 0;
    errno = sync_err[0]; memmove(sync_err, sync_err + 1, sizeof sync_err - sizeof *sync_err); nerr--; return -1;
}
static int t_advise(int fd, off_t at, off_t n, int what) { char s[80]; snprintf(s, sizeof s, "drop %d %lld+%lld%s; ", fd, (long long)at, (long long)n, what == 4 ? "" : " ?"); said(s); return 0; }
#undef POSIX_FADV_DONTNEED
#define POSIX_FADV_DONTNEED 4
#define fdatasync t_sync
#define posix_fadvise t_advise
#define NX_BEHIND_WINDOW 100u
#include "nx_behind.h"

static int fails, checks;
static void check(const char *what, int ok, const char *want) {
    checks++;
    if (!ok || strcmp(calls, want)) { fails++; printf("FAIL %s: did \"%s\", not \"%s\"\n", what, calls, want); }
    calls[0] = 0;
}

int main(void) {
    NxBehind b; nx_behind_start(&b, 7, 1000);
    check("nothing before a window is full", !nx_behind(&b, 1040, 3) && !nx_behind(&b, 1099, 3), "");
    check("a full window", !nx_behind(&b, 1100, 3), "sync 7; drop 7 1000+100; drop 3 0+0; ");
    check("the next begins where it ended", !nx_behind(&b, 1199, 3), "");
    check("a longer step goes at once", !nx_behind(&b, 1450, 3), "sync 7; drop 7 1100+350; drop 3 0+0; ");
    check("another input: the last one's pages go too", !nx_behind(&b, 1550, 4), "sync 7; drop 7 1450+100; drop 3 0+0; drop 4 0+0; ");
    check("the writer went back over an equal file", !nx_behind(&b, 1300, 4) && !nx_behind(&b, 1399, 4), "");
    check("and is counted from there", !nx_behind(&b, 1400, 4), "sync 7; drop 7 1300+100; drop 4 0+0; ");
    check("no input to speak of", !nx_behind(&b, 1500, -1), "sync 7; drop 7 1400+100; drop 4 0+0; ");
    sync_err[0] = EINTR; nerr = 1;
    check("an interrupted call is made again", !nx_behind(&b, 1600, -1), "sync 7; sync 7; drop 7 1500+100; ");
    sync_err[0] = ENOSPC; nerr = 1;
    { int r = nx_behind(&b, 1700, -1), e = errno; check("what did not reach the storage is an error", r == -1 && e == ENOSPC, "sync 7; "); }
    sync_err[0] = EINVAL; nerr = 1;
    check("a file system without the call: the copy goes on", !nx_behind(&b, 1800, -1), "sync 7; ");
    check("and is not asked again", !nx_behind(&b, 9000, -1), "");
    nx_behind_start(&b, -1, 0);
    check("nothing is written (only checked)", !nx_behind(&b, 5000, 3), "");
    printf("behind: %d checks, %d failed\n", checks, fails);
    return fails != 0;
}
