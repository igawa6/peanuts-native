// Which idle blocks of the replay's scratch pool stay (vka_dev.c "Scratch memory", sblk_trim), as pure logic, free of Android and Vulkan so a unit test can check it
// (tests/test_scratch_keep.py).
// A submission's blocks become idle together, at its fence. With a fixed limit of 64 MiB of idle blocks the next submission's first request took one of them and freed
// all but 4 of the rest, and the same submission then allocated them again: 12-15 blocks a frame cost 93-145 MiB of new memory in every frame (DRAGON QUEST I & II HD-2D
// Remake's slow scenes; a driver allocation, a map and a page fault for each 4 KiB). So idle blocks beyond 64 MiB stay as well while the whole pool is no larger than what
// the submissions had in use at once in the last one to two seconds. The pool had that much a moment ago in any case, so its peak does not rise, and two seconds after a
// heavy scene it is back at 64 MiB of idle blocks.
// By time, not by submissions: a game hands over 1 to 46 submissions a frame, and often only one of them is the heavy one.
// The upload batches' staging does not raise the limit: it comes in bursts, while the images it fills take memory too (a game's boot, a loading screen).
#ifndef VKA_SBLK_H
#define VKA_SBLK_H
#include <stdint.h>

#define VKA_SBLK_STD (16ull << 20)     // a standard block. A larger one is made for one large request and never stays idle: a small request would keep all of it
#define VKA_SBLK_IDLE (64ull << 20)    // standard blocks that stay idle whatever was needed
#define VKA_SBLK_WINDOW 1000000000ull  // ns

typedef struct { uint64_t start, cur, prev; } vka_sblk_need;   // the most bytes the submissions had in use at once in the window begun at start, and in the one before it
// used bytes are in use by submissions at time now (ns): the most over the last one to two windows, these included
static inline uint64_t vka_sblk_need_add(vka_sblk_need *w, uint64_t used, uint64_t now) {
    if (now - w->start >= VKA_SBLK_WINDOW) { w->prev = now - w->start < 2 * VKA_SBLK_WINDOW ? w->cur : 0; w->cur = 0; w->start = now; }
    if (used > w->cur) w->cur = used;
    return w->cur > w->prev ? w->cur : w->prev;
}
// 1 = an idle block of size bytes stays. kept: the idle bytes that stay before it; held: every byte in use, by submissions and upload batches, and every idle standard
// block not freed yet, this one included; need: vka_sblk_need_add's answer
static inline int vka_sblk_keep(uint64_t size, uint64_t kept, uint64_t held, uint64_t need) { return size <= VKA_SBLK_STD && (kept + size <= VKA_SBLK_IDLE || held <= need); }
#endif
