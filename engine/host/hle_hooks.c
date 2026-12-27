// the hook guard, in a run with an exlaunch-style hook module (dm.h g_hook_pack). exlaunch writes into main through a writable view (hle_svc.c process_view): a hook is one
// word, `b <callback>`, when the callback is within a branch's reach (the normal case: the hook module stands right after the game's modules), else four or five words
// (`ldr x17, #8; br x17` and the address, after a nop for alignment); the displaced words go to a trampoline, which runs them when the callback calls the original. A
// code patch writes its own instructions. Here main runs rewritten (packer/patch_nso.py), and main.changed.tsv lists every text word whose instruction no longer runs as
// the file has it, with the file's own bytes of those words in main.orig.bin. A write meets such a word in three ways:
//   - the word was changed in place (an x18 site's branch to its stub, a cut, a lock acquire made ldaxr, the first word of a moved sequence): a one-word hook works, as its
//     trampoline runs that word and the stub returns to the word after it; a patch replaces the rewritten word, as it replaces the file's;
//   - the word still holds the file's instruction but runs from a copy (the middle of a sequence the rewriter moved, a spin wait after its first pass): what is written
//     there does not run, or only once; logged in red;
//   - a far hook over any changed word: the stub or the copy returns into the hook's own words, which would crash the game; refused, the words written back.
// The same lines peanuts_helper.cpp (CheckMainTargets) and peanuts_patches.cpp draw for a companion's patches. Reads the tables once, at the first view of main
#include "dm.h"
#include <errno.h>
#include <fcntl.h>
#include <stdatomic.h>
#include <strings.h>
#include <sys/mman.h>
#include <unistd.h>

typedef struct { uint32_t off, len, pos; } run_t;   // a changed run of main's text, and where its file bytes start in main.orig.bin
static run_t *g_run; static int g_nrun; static uint8_t *g_orig; static int g_state;   // 0 not read, 1 read, -1 not there

static void tables_load(void) {
    g_state = -1;
    char p[1100], line[128], bid[40] = ""; snprintf(p, sizeof p, "%s/main.changed.tsv", dm_main_dir());
    FILE *f = fopen(p, "r");
    if (!f) { LOG("[RED] hooks: no %s: what a hook module writes into main is not checked", p); return; }
    int cap = 0; uint32_t pos = 0; unsigned long off, len;
    while (fgets(line, sizeof line, f)) {
        if (sscanf(line, "# BUILD_ID %39s", bid) == 1 || sscanf(line, "%lx %lx", &off, &len) != 2 || !len || len > (1u << 24)) continue;
        if (g_nrun == cap) { cap = cap ? 2 * cap : 1024; run_t *r = realloc(g_run, (size_t)cap * sizeof *r); if (!r) { fclose(f); g_nrun = 0; return; } g_run = r; }
        g_run[g_nrun++] = (run_t){(uint32_t)off, (uint32_t)len, pos}; pos += (uint32_t)len;
    }
    fclose(f);
    if (strcasecmp(bid, dm_main_build())) { LOG("[RED] hooks: %s is for build %s, not main's %s: hooks into main are not checked", p, bid, dm_main_build()); g_nrun = 0; return; }
    snprintf(p, sizeof p, "%s/main.orig.bin", dm_main_dir());
    int fd = open(p, O_RDONLY); char more;
    if (fd < 0 || !(g_orig = malloc(pos ? pos : 1)) || read(fd, g_orig, pos) != (ssize_t)pos || read(fd, &more, 1) != 0) {
        LOG("[RED] hooks: %s is missing or not the size main.changed.tsv says: hooks into main are not checked (build the game again)", p);
        if (fd >= 0) close(fd);
        g_nrun = 0; return;
    }
    close(fd);
    g_state = 1;
}
static int run_at(uint64_t off) {   // the changed run holding the word at off, or -1
    int lo = 0, hi = g_nrun;
    while (lo < hi) { int mid = (lo + hi) / 2; if ((uint64_t)g_run[mid].off + g_run[mid].len <= off) lo = mid + 1; else hi = mid; }
    return lo < g_nrun && g_run[lo].off <= off ? lo : -1;
}

// A word a hook module writes into main that sets x18 at run time (The CSK Collection's stage redirection writes `movz x18, #id; nop` and puts an inline hook on the
// nop, whose callback reads the id from the saved context's x18). Main runs rewritten: guest x18 lives in the thread slot K18 ([[tpidr_el0 + 0x10] + 0]), and the
// hook module's own context save reads it from there, so a live write to x18 is lost (the host's x18) and the callback read a stale id: unwrap on None at
// table.rs:111. Such a word becomes a branch to a stub that does the same write into the slot. Stubs sit in the unused gap between main's patch area and its base
// (within a branch's reach of all of main's text), mapped through the shared module arena's writable alias
#define X18_STUB_BYTES 0x20000
#define X18_STUB_WORDS 8
static uint32_t *g_x18_rx, *g_x18_rw; static unsigned g_x18_n, g_x18_cap; static int g_x18_state;   // 0 not tried, 1 ready, -1 unavailable
static int x18_stubs_ready(const module_t *m) {
    if (g_x18_state) return g_x18_state > 0;
    g_x18_state = -1;
    if (!PLAT_ANDROID || m->patch_off >= 0 || (uint64_t)-m->patch_off < m->patch_len + X18_STUB_BYTES) { LOG("[RED] hooks: no room for x18 stubs before main: hook writes to x18 stay as written"); return 0; }
    uint8_t *rx = m->base - X18_STUB_BYTES;
    if (mprotect(rx, X18_STUB_BYTES, PROT_READ | PROT_EXEC)) { LOG("[RED] hooks: x18 stub page mprotect errno %d", errno); return 0; }
    void *plat_mem_alias(void *addr, size_t len);
    uint8_t *rw = plat_mem_alias(rx, X18_STUB_BYTES);
    if (!rw) { mprotect(rx, X18_STUB_BYTES, PROT_NONE); return 0; }
    g_x18_rx = (uint32_t *)rx; g_x18_rw = (uint32_t *)rw; g_x18_cap = X18_STUB_BYTES / (4 * X18_STUB_WORDS); g_x18_state = 1;
    LOG("hooks: x18 stubs at %p (%u)", rx, g_x18_cap);
    return 1;
}
// movz / movn / movk (32 or 64 bit) with Rd = x18, mov x18, xM (orr x18, xzr, xM), or add/sub imm to x18 with Rn not x16/x17/x18/sp: instruction with Rd replaced by x16, or 0
static uint32_t x18_as_x16(uint32_t w) {
    if ((w & 0x1f800000u) == 0x12800000u && ((w >> 29) & 3) != 1 && (w & 0x1f) == 18) return (w & ~0x1fu) | 16;   // movn / movz / movk
    if ((w & 0x7fe0ffffu) == 0x2a0003f2u) { unsigned rm = (w >> 16) & 0x1f; if (rm < 16 || (rm > 18 && rm != 31)) return (w & ~0x1fu) | 16; }   // mov w18/x18, wM/xM
    if ((w & 0x1f80001fu) == 0x11000012u) { unsigned rn = (w >> 5) & 0x1f; if (rn < 16 || (rn > 18 && rn != 31)) return (w & ~0x1fu) | 16; }    // add/sub (imm) w18/x18, wN/xN, #imm
    return 0;
}
static uint32_t b_to(const void *from, const void *to) { int64_t d = (int64_t)((uintptr_t)to - (uintptr_t)from); return 0x14000000u | ((uint32_t)(d >> 2) & 0x3ffffffu); }
static int x18_fix(const module_t *m, uint64_t off, uint8_t *view) {
    uint32_t w; memcpy(&w, view, 4);
    uint32_t ins = x18_as_x16(w);
    if (!ins || !x18_stubs_ready(m)) return 0;
    const uint32_t *site = (const uint32_t *)(m->base + off);
    unsigned k;   // the same write at the same site again (each table pass rewrites it): reuse its stub
    for (k = 0; k < g_x18_n; k++) if (g_x18_rw[k * X18_STUB_WORDS + 4] == ins && g_x18_rw[k * X18_STUB_WORDS + 7] == b_to(&g_x18_rx[k * X18_STUB_WORDS + 7], site + 1)) break;
    if (k == g_x18_n) {
        if (g_x18_n == g_x18_cap) { static int told; if (!told++) LOG("[RED] hooks: x18 stubs used up (%u)", g_x18_cap); return 0; }
        uint32_t *s = &g_x18_rw[k * X18_STUB_WORDS], *sx = &g_x18_rx[k * X18_STUB_WORDS];
        s[0] = 0xa9bf47f0u;   // stp x16, x17, [sp, #-16]!
        s[1] = 0xd53bd051u;   // mrs x17, tpidr_el0
        s[2] = 0xf9400a31u;   // ldr x17, [x17, #0x10]   (the thread's slot block)
        s[3] = 0xf9400230u;   // ldr x16, [x17]          (guest x18, for movk)
        s[4] = ins;           // the instruction on x16
        s[5] = 0xf9000230u;   // str x16, [x17]          (back into K18)
        s[6] = 0xa8c147f0u;   // ldp x16, x17, [sp], #16
        s[7] = b_to(&sx[7], site + 1);
        plat_icache_invalidate(sx, 4 * X18_STUB_WORDS);
        g_x18_n++;
    }
    uint32_t b = b_to(site, &g_x18_rx[k * X18_STUB_WORDS]);
    memcpy(view, &b, 4);
    plat_icache_invalidate((void *)site, 4);
    static _Atomic int nl; if (nl++ < 16) LOG("hooks: main+%#llx: %08x writes x18 live: sent to stub %u, which writes the thread slot", (unsigned long long)off, w, k);
    return 1;
}

int dm_hook_guard(const module_t *m, uint64_t off, uint8_t *view, const uint8_t *before, size_t n) {
    if (!g_state) tables_load();
    int refused = 0;
    for (size_t i = 0; i + 4 <= n; i += 4)   // x18 writes first, so the words below are compared as they will run
        if (memcmp(view + i, before + i, 4) && off + i < m->text_end) x18_fix(m, off + i, view + i);
    for (size_t i = 0, j; i + 4 <= n; i = j) {
        if (!memcmp(view + i, before + i, 4)) { j = i + 4; continue; }
        for (j = i; j + 4 <= n && memcmp(view + j, before + j, 4); j += 4) {}   // [i, j): words written in one piece
        unsigned long long at = off + i; unsigned words = (unsigned)((j - i) / 4);
        if (at >= m->text_end) { LOG("hooks: main+%#llx: %u word%s of data written", at, words, words == 1 ? "" : "s"); continue; }
        if (g_state < 0) { LOG("[RED] hooks: main+%#llx: %u word%s written, not checked", at, words, words == 1 ? "" : "s"); continue; }
        unsigned changed = 0, copied = 0;
        for (uint64_t w = at; w < off + j; w += 4) {
            int k = run_at(w); if (k < 0) continue;
            changed++;
            if (!memcmp(before + (w - off), g_orig + g_run[k].pos + (w - g_run[k].off), 4)) copied++;   // the file's own word, run from a copy
        }
        uint32_t w[3] = {0}; memcpy(w, view + i, j - i < sizeof w ? j - i : sizeof w);
        int far = (w[0] == 0x58000051u && w[1] == 0xd61f0220u) || (w[0] == 0xd503201fu && w[1] == 0x58000051u && w[2] == 0xd61f0220u);   // ldr x17, #8; br x17 (after a nop)
        if (changed && far) {
            memcpy(view + i, before + i, j - i); refused += (int)words;
            LOG("[RED] hooks: main+%#llx refused: a %u-word hook over %u word(s) the rewriter changed, whose stub or copy would return into it (main+%#llx stays as rewritten)", at, words, changed, at);
        } else if (copied) LOG("[RED] hooks: main+%#llx (%u word%s): %u run from a copy the rewriter made (a moved sequence or a spin wait), so what was written there does not run", at, words, words == 1 ? "" : "s", copied);
        else if (changed) { static _Atomic int nch; if (g_flag.svc || atomic_fetch_add(&nch, 1) < 32) LOG("hooks: main+%#llx (%u word%s): on %u word(s) the rewriter changed in place, which keep working through the rewritten word", at, words, words == 1 ? "" : "s", changed); }
        else { static _Atomic int nwr; if (g_flag.svc || atomic_fetch_add(&nwr, 1) < 32) LOG("hooks: main+%#llx (%u word%s) written", at, words, words == 1 ? "" : "s"); }
    }
    return refused;
}
