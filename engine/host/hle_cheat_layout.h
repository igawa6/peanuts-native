// The game's modules as the console lays them out, for a cheat's addresses and code (hle_cheats.c; GitHub issues #2378, #3393). The console maps main, subsdk0, subsdk1, ... one
// right after the other, each taking its segments and bss rounded up to a 4 KiB page (packer/xmod.py has the rule and its source). A cheat file knows only main's base, so one
// that keeps its code in the free end of subsdk0's text writes to main + the console's distance and branches there from main by that distance. The host's modules stand
// farther apart (each carries a key page and a patch area), so both the address and the branch must be aimed again.
// Header only, no host state: engine/host/tests/t_cheats.c and tests/test_cheat_layout.py check it
#ifndef DM_HLE_CHEAT_LAYOUT_H
#define DM_HLE_CHEAT_LAYOUT_H
#include <stdint.h>
#include <string.h>

#define CHL_MAX 11   // main, subsdk0 to subsdk9
typedef struct { uint64_t off, size, host; int mod; } chl_mod;   // the module's place on the console from main's base, its size there, its base here, its index in the caller's table

// A module's size on the console, from its image: the end of its bss as its MOD0 header has it, on a page. 0 when the image has none
static inline uint64_t chl_size(const uint8_t *base, uint64_t mapped) {
    uint32_t at, end; int32_t magic_ok;
    if (mapped < 0x20) return 0;
    memcpy(&at, base + 4, 4);
    if (at & 3 || (uint64_t)at + 0x1C > mapped) return 0;
    magic_ok = !memcmp(base + at, "MOD0", 4);
    memcpy(&end, base + at + 0xC, 4);   // bss end, from the header's own start
    uint64_t e = (uint64_t)at + (uint64_t)(int64_t)(int32_t)end;
    return magic_ok && (int32_t)end > 0 ? (e + 0xFFF) & ~0xFFFull : 0;
}

// The place in the table that holds the console address main + rel, or -1
static inline int chl_find(const chl_mod *m, int n, uint64_t rel) {
    for (int i = 0; i < n; i++) if (rel - m[i].off < m[i].size) return i;
    return -1;
}

// An instruction that reaches relative to its own address: 1, its distance in bytes (adrp: between pages) and its immediate's place; 0 for any other word
typedef struct { int64_t d; int bits, shift, scale, adr; } chl_rel;
static inline int64_t chl_sext(uint64_t v, int bits) { return (int64_t)(v << (64 - bits)) >> (64 - bits); }
static inline int chl_pcrel(uint32_t w, chl_rel *r) {
    if ((w & 0x7C000000) == 0x14000000) *r = (chl_rel){0, 26, 0, 2, 0};                                                        // b, bl
    else if ((w & 0xFF000010) == 0x54000000 || (w & 0x7E000000) == 0x34000000 || (w & 0x3B000000) == 0x18000000) *r = (chl_rel){0, 19, 5, 2, 0};   // b.cond, cbz / cbnz, ldr (literal)
    else if ((w & 0x7E000000) == 0x36000000) *r = (chl_rel){0, 14, 5, 2, 0};                                                    // tbz / tbnz
    else if ((w & 0x1F000000) == 0x10000000) *r = (chl_rel){0, 21, 0, w >> 31 ? 12 : 0, 1};                                      // adr, adrp
    else return 0;
    uint64_t imm = r->adr ? (((w >> 5) & 0x7FFFF) << 2 | ((w >> 29) & 3)) : (w >> r->shift) & ((1u << r->bits) - 1);
    r->d = chl_sext(imm, r->bits) * ((int64_t)1 << r->scale);
    return 1;
}

// The word w of a cheat, an instruction at offset off of module i, for where the modules stand here: an instruction that reaches into another module gets the distance the two
// have here, any other word stays. 1, and *out; 0 when a branch leaves the modules the table has, or the place is farther than the instruction reaches (*to: the console
// address it names, from main)
static inline int chl_aim(const chl_mod *m, int n, int i, uint64_t off, uint32_t w, uint32_t *out, int64_t *to) {
    chl_rel r;
    *out = w; *to = 0;
    if (!n || !chl_pcrel(w, &r)) return 1;
    int page = r.adr && r.scale == 12;
    uint64_t from = m[i].off + off;
    int64_t t = (int64_t)(page ? from & ~0xFFFull : from) + r.d;
    *to = t;
    int k = t < 0 ? -1 : chl_find(m, n, (uint64_t)t);
    if (k == i) return 1;
    if (k < 0) return r.bits != 26;   // (a word that is no b / bl may as well be a cheat's data)
    uint64_t here = m[i].host + off, there = m[k].host + ((uint64_t)t - m[k].off);
    int64_t d = (int64_t)(there - (page ? here & ~0xFFFull : here)) >> r.scale;
    if (d != chl_sext((uint64_t)d, r.bits)) return 0;
    uint32_t imm = (uint32_t)d & ((1u << r.bits) - 1);
    *out = r.adr ? (w & 0x9F00001F) | (imm & 3) << 29 | (imm >> 2) << 5 : (w & ~(((1u << r.bits) - 1) << r.shift)) | imm << r.shift;
    return 1;
}
#endif
