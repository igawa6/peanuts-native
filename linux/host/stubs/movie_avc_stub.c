// Linux stub for H.264/AVC movie decoding (hle_movie_avc.h). No software decoder on Linux yet (Stage 2+: add FFmpeg).
// Produces black frames so games that gate input behind "first video frame decoded" or "movie finished" (MK8DX's
// menu/loading transitions) unblock normally. PTS values from mavc_decode are passed through so the game's player can
// track time and reach end-of-stream. mavc_take returns a fake frame with the queued PTS, then 0/0 on flush (EOS drain).
// Include paths are set by CMakeLists.txt (HOST = dm/host is on the include path)
#include "dm.h"
#include "hle_movie_avc.h"
#include <stdlib.h>
#include <stdatomic.h>
#include <string.h>

#define RED_ONCE(...) do { static _Atomic int once_; if (!atomic_exchange(&once_, 1)) LOG("[RED] " __VA_ARGS__); } while (0)

#define MAVC_PTS_CAP 64

struct mavc {
    int queued;
    int64_t pts[MAVC_PTS_CAP];
    int pts_head, pts_tail;
};

mavc *mavc_new(void) { return calloc(1, sizeof(mavc)); }
void mavc_free(mavc *a) { free(a); }
void mavc_param_sets(mavc *a, const uint8_t *p, size_t n) { (void)a; (void)p; (void)n; RED_ONCE("H.264 AVC decoder: not yet on Linux (cutscenes show black; linux/PORTING.md)"); }
void mavc_avcc(mavc *a, const uint8_t *p, size_t n) { (void)a; (void)p; (void)n; }
int mavc_decode(mavc *a, const uint8_t *p, int n, int64_t pts_us) {
    (void)p; (void)n;
    a->queued++;
    int next = (a->pts_tail + 1) % MAVC_PTS_CAP;
    if (next != a->pts_head) { a->pts[a->pts_tail] = pts_us; a->pts_tail = next; }
    return 0;
}
int mavc_take(mavc *a, int flush, uint8_t *nv12, int w, int h, int64_t *pts_us) {
    if (flush || a->queued <= 0) { a->queued = 0; return 0; }
    a->queued--;
    if (nv12 && w > 0 && h > 0) memset(nv12, 0, (size_t)w * h * 3 / 2);
    if (pts_us) {
        if (a->pts_head != a->pts_tail) { *pts_us = a->pts[a->pts_head]; a->pts_head = (a->pts_head + 1) % MAVC_PTS_CAP; }
        else *pts_us = 0;
    }
    return 1;
}
int mavc_queued(const mavc *a) { return a->queued; }
void mavc_set_rgba(mavc *a) { (void)a; }
void mavc_drop(mavc *a) { a->queued = 0; a->pts_head = a->pts_tail = 0; }
