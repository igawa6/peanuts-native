// Names of the guest functions a crash report's addresses lie in (crash.c), from each module's own dynamic symbols, the table guest_sym reads. A module names what it exports: the
// SDK's API functions, little of a game's main. An address in a hidden function, in the rewriter's patch area or in data has no name and prints nothing.
// It runs in the signal handler: no allocation, no lock, and every byte of the tables is copied through the kernel (plat_mem_read), so one the game damaged gives no name instead of a second
// fault. A part of crash.c, in a file of its own so that a test compiles it (tests/test_crash_names.py). Include dm.h first
#pragma once
enum { CRASH_NAMES_AT = 34, CRASH_NAMES_MAX = 12, CRASH_NAME_LEN = 240, CRASH_NAMES_SYMS = 128 };   // addresses taken, names printed, characters of a name, symbols read at a time
typedef struct { const module_t *m; uint64_t off, in, start; uint32_t name; int hit; } crash_name_t;   // in = the offset looked up; start, name = the function's offset and st_name

// One pass over m's symbols for all of its addresses: an sdk has tens of thousands of them. The function that starts nearest below an address and reaches past it wins, the first
// one in the table when several names share it
static void crash_names_scan(const module_t *m, crash_name_t *w, int n) {
    uint64_t base = (uint64_t)(uintptr_t)m->base, tab = (uint64_t)(uintptr_t)m->symtab;
    if (tab < base || tab - base >= m->size || m->nsym > (m->size - (tab - base)) / sizeof(Elf64_Sym)) return;
    Elf64_Sym s[CRASH_NAMES_SYMS];
    for (unsigned i = 0, k; i < m->nsym; i += k) {
        k = m->nsym - i < CRASH_NAMES_SYMS ? m->nsym - i : CRASH_NAMES_SYMS;
        if (plat_mem_read(tab + (uint64_t)i * sizeof *s, s, k * sizeof *s)) continue;
        for (unsigned j = 0; j < k; j++) {
            if ((s[j].st_info & 15) != 2 || !s[j].st_shndx || s[j].st_value >= m->size || s[j].st_size > m->size - s[j].st_value) continue;   // 2 = STT_FUNC, defined here
            for (int q = 0; q < n; q++) if (w[q].m == m && w[q].in >= s[j].st_value && w[q].in - s[j].st_value < s[j].st_size && (!w[q].hit || s[j].st_value > w[q].start)) {
                w[q].hit = 1; w[q].start = s[j].st_value; w[q].name = s[j].st_name;
            }
        }
    }
}
// The name at st_name into o (CRASH_NAME_LEN + 4 bytes), "..." where a longer one is cut; 0 when it cannot be read or is no name
static int crash_name_read(const module_t *m, uint32_t st_name, char *o) {
    uint64_t base = (uint64_t)(uintptr_t)m->base, a = (uint64_t)(uintptr_t)m->strtab + st_name;
    for (int n = 0;;) {
        char b[64]; size_t k = 64 - (a & 63);   // never across a page
        if (a < base || a - base >= m->size) return 0;
        if (k > m->size - (a - base)) k = m->size - (a - base);
        if (plat_mem_read(a, b, k)) return 0;
        for (size_t i = 0; i < k; i++) {
            if (!b[i]) { o[n] = 0; return n > 0; }
            if (b[i] <= ' ' || b[i] > '~') return 0;
            if (n == CRASH_NAME_LEN) { memcpy(o + n, "...", 4); return 1; }
            o[n++] = b[i];
        }
        a += k;
    }
}
// at[0] is a pc, the others return addresses: those lie behind their call, which can be the last instruction of its function (a call that never returns, as every abort is), so the call is
// looked up. "[dm] bt names: sdk+0x1f44=_ZN...+0x24 main+...", each address as pc=, lr= and bt: print it; no line when nothing has a name
static void crash_names_print(FILE *f, const uint64_t *at, int n) {
    crash_name_t w[CRASH_NAMES_AT]; int shown = 0;
    if (n > CRASH_NAMES_AT) n = CRASH_NAMES_AT;
    for (int i = 0; i < n; i++) {
        const module_t *m = module_of((void *)(uintptr_t)at[i]); uint64_t off = m ? at[i] - (uint64_t)(uintptr_t)m->base : 0, back = i ? 4 : 0;
        w[i] = (crash_name_t){.m = m && off >= back && off < m->size ? m : NULL, .off = off, .in = off - back};   // a patch area before the base: off wraps, no symbol there
    }
    for (int i = 0; i < n; i++) { int k = 0; while (w[k].m != w[i].m) k++; if (w[i].m && k == i) crash_names_scan(w[i].m, w, n); }
    for (int i = 0; i < n && shown < CRASH_NAMES_MAX; i++) {
        char name[CRASH_NAME_LEN + 4]; int k = 0;
        while (k < i && !(w[k].hit && w[k].m == w[i].m && w[k].off == w[i].off && w[k].start == w[i].start)) k++;   // lr is often the first frame too
        if (!w[i].hit || k < i || !crash_name_read(w[i].m, w[i].name, name)) continue;
        fprintf(f, "%s %s+%#llx=%s+%#llx", shown++ ? "" : "[dm] bt names:", w[i].m->name, (unsigned long long)w[i].off, name, (unsigned long long)(w[i].off - w[i].start));
    }
    if (shown) fputc('\n', f);
}
