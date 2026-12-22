// What a long copy leaves behind it in the page cache (GitHub issues #124, #979). An import writes up to tens of GB, faster than the storage takes them. Left
// alone, the kernel lets the pages that still wait to be written pile up (1.6 GB of them on a 16 GB AYN Thor), free memory falls to about 100 MB, and Android
// ends apps to get some back, this one included, though the import itself holds about 0.5 GB. So every NX_BEHIND_WINDOW bytes the writer waits until what it
// wrote is on the storage, and says that those pages, and the ones it read, are not needed again.
#ifndef NX_BEHIND_H
#define NX_BEHIND_H
#include <errno.h>
#include <fcntl.h>
#include <stdint.h>
#include <unistd.h>

#ifndef NX_BEHIND_WINDOW
#define NX_BEHIND_WINDOW (64ull << 20)
#endif

typedef struct NxBehind { int fd, in; uint64_t at; int off; } NxBehind;   // the file written, the file last read, what is on the storage up to; off: no such call here

static inline void nx_behind_start(NxBehind *b, int fd, uint64_t at) { b->fd = fd; b->in = -1; b->at = at; b->off = fd < 0; }

// The writer is at `end`, having read from the file in (-1: nothing to say about it). 0 ok; -1 with errno: what was written did not reach the storage. That
// error is reported here only: a later fsync of the same descriptor does not give it again
static inline int nx_behind(NxBehind *b, uint64_t end, int in) {
#ifdef POSIX_FADV_DONTNEED   // Linux and Android
    if (end < b->at) b->at = end;   // the writer went back (an equal file is written once)
    if (b->off || end - b->at < NX_BEHIND_WINDOW) return 0;
    while (fdatasync(b->fd)) {
        if (errno == EINTR) continue;
        if (errno == EINVAL || errno == ENOSYS || errno == EOPNOTSUPP) { b->off = 1; return 0; }   // a file system without it
        return -1;
    }
    (void)posix_fadvise(b->fd, (off_t)b->at, (off_t)(end - b->at), POSIX_FADV_DONTNEED);
    if (b->in >= 0 && b->in != in) (void)posix_fadvise(b->in, 0, 0, POSIX_FADV_DONTNEED);
    if (in >= 0) (void)posix_fadvise(in, 0, 0, POSIX_FADV_DONTNEED);   // the whole file: the readers are somewhere ahead in it, and what they lose they read again
    b->in = in; b->at = end;
#else
    (void)b; (void)end; (void)in;
#endif
    return 0;
}
#endif
