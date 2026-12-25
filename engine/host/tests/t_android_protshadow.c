// The protection shadow (engine/gfx/vk_android/vka_protshadow.h; vka_mem.c prot_runs): pages not known until set, runs merged by protection, a read cut at the range's ends,
// more runs than asked, ranges outside the guest block, a mark that forgets a page, and a fill that leaves out the blocks changed after the read began
#include <stdio.h>
#include <stdlib.h>
#include "../../gfx/vk_android/vka_protshadow.h"

static int fails;
#define CHECK(c, ...) do { if (!(c)) { fails++; printf("FAIL %s:%d: ", __FILE__, __LINE__); printf(__VA_ARGS__); printf("\n"); } } while (0)
#define PG 4096ul

int main(void) {
    const uintptr_t base = 0x40000000ul, top = base + 64 * PG;   // 64 pages: four 64 KiB blocks (bshift 16) for the fill
    _Atomic uint8_t *sh = calloc(64, 1);
    vkps_run r[8];
    CHECK(vka_protshadow_code(-1) == VKPS_UNMAPPED && vka_protshadow_code(0) == 2 && vka_protshadow_code(3) == 5 && vka_protshadow_code(7) == 9, "codes: unmapped 1, 2 + prot");
    CHECK(vka_protshadow_runs(sh, base, top, base, base + PG, r, 8) == -1, "nothing known at first");
    CHECK(vka_protshadow_runs(NULL, base, top, base, base + PG, r, 8) == -1, "no shadow: not known");
    // An mmap of 4 pages read-write, then an mprotect of the middle two read-only
    vka_protshadow_set(sh, base, top, base, 4 * PG, vka_protshadow_code(3));
    int n = vka_protshadow_runs(sh, base, top, base, base + 4 * PG, r, 8);
    CHECK(n == 1 && r[0].lo == base && r[0].hi == base + 4 * PG && r[0].prot == 3, "one run of 4 pages (n %d)", n);
    vka_protshadow_set(sh, base, top, base + PG, 2 * PG, vka_protshadow_code(1));
    n = vka_protshadow_runs(sh, base, top, base, base + 4 * PG, r, 8);
    CHECK(n == 3 && r[0].prot == 3 && r[1].lo == base + PG && r[1].hi == base + 3 * PG && r[1].prot == 1 && r[2].prot == 3, "rw / r / rw (n %d)", n);
    // A range that starts and ends inside pages is cut at its ends
    n = vka_protshadow_runs(sh, base, top, base + 100, base + PG + 200, r, 8);
    CHECK(n == 2 && r[0].lo == base + 100 && r[0].hi == base + PG && r[1].lo == base + PG && r[1].hi == base + PG + 200, "cut at the ends (n %d)", n);
    // More runs than asked for: 0
    CHECK(vka_protshadow_runs(sh, base, top, base, base + 4 * PG, r, 2) == 0, "3 runs, 2 asked: 0");
    // munmap: not mapped, its own run
    vka_protshadow_set(sh, base, top, base + 4 * PG, PG, VKPS_UNMAPPED);
    n = vka_protshadow_runs(sh, base, top, base + 3 * PG, base + 5 * PG, r, 8);
    CHECK(n == 2 && r[1].prot == -1 && r[1].lo == base + 4 * PG, "unmapped page (n %d)", n);
    // A mark (prot_mark) sets its range back to not known: a read over it does not answer
    vka_protshadow_set(sh, base, top, base + 2 * PG, 1, VKPS_UNKNOWN);
    CHECK(vka_protshadow_runs(sh, base, top, base, base + 4 * PG, r, 8) == -1, "a marked page: not known");
    CHECK(vka_protshadow_runs(sh, base, top, base, base + 2 * PG, r, 8) == 2, "the pages before it still known");
    // Outside the guest block: never an answer, and a set there writes nothing (the shadow ends at top)
    CHECK(vka_protshadow_runs(sh, base, top, base - PG, base + PG, r, 8) == -1, "below the block");
    CHECK(vka_protshadow_runs(sh, base, top, top - PG, top + PG, r, 8) == -1, "past the block");
    CHECK(vka_protshadow_runs(sh, base, top, base + PG, base + PG, r, 8) == -1, "an empty range");
    vka_protshadow_set(sh, base, top, top - PG, 8 * PG, vka_protshadow_code(3));
    n = vka_protshadow_runs(sh, base, top, top - PG, top, r, 8);
    CHECK(n == 1 && r[0].hi == top, "a set past the end is clipped (n %d)", n);
    vka_protshadow_set(sh, base, top, base - 4 * PG, 2 * PG, vka_protshadow_code(3));   // wholly below: nothing (ASan sees a write before sh)
    // The fill: runs read after generation 10; block 1 (pages 16-31) changed at generation 11 while the read ran, block 2 at 9 (before)
    for (int i = 0; i < 64; i++) atomic_store(&sh[i], VKPS_UNKNOWN);
    _Atomic uint64_t blk[4] = {5, 11, 9, 0};
    vkps_run rd[2] = {{base, base + 24 * PG, 3}, {base + 24 * PG, base + 48 * PG, -1}};
    vka_protshadow_fill(sh, base, top, rd, 2, blk, 16, 10);
    n = vka_protshadow_runs(sh, base, top, base, base + 16 * PG, r, 8);
    CHECK(n == 1 && r[0].prot == 3, "block 0 filled (n %d)", n);
    CHECK(vka_protshadow_runs(sh, base, top, base + 16 * PG, base + 17 * PG, r, 8) == -1 && vka_protshadow_runs(sh, base, top, base + 31 * PG, base + 32 * PG, r, 8) == -1, "block 1 changed after the read began: not known");
    n = vka_protshadow_runs(sh, base, top, base + 32 * PG, base + 48 * PG, r, 8);
    CHECK(n == 1 && r[0].prot == -1, "block 2 filled as unmapped (n %d)", n);
    CHECK(vka_protshadow_runs(sh, base, top, base + 48 * PG, base + 49 * PG, r, 8) == -1, "past the runs: still not known");
    vka_protshadow_fill(sh, base, top, rd, 2, NULL, 16, 10);
    CHECK(vka_protshadow_runs(sh, base, top, base + 16 * PG, base + 17 * PG, r, 8) == 1, "no generations: the runs alone");
    free((void *)sh);
    printf("t_android_protshadow: %s\n", fails ? "FAIL" : "ok");
    return fails != 0;
}
