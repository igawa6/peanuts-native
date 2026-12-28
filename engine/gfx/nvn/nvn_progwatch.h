// the programs whose shader code a companion may write while the game runs (nvn_program.c "Code a companion writes"; peanuts-docs/development/android/SHADERS.md
// "Shaders a companion changes"). NVN draws with the code as it is at the draw. The host knows a shader by the key made at SetShaders from its control section and its
// code, so code written later was drawn as it had been. A stage's key can be made again from its code alone: what the control section, good only during SetShaders,
// left in the hash is kept here. Free of locks and of NVN; the caller holds its lock (engine/host/tests/t_nvn_progwrite.c).
#ifndef NVN_PROGWATCH_H
#define NVN_PROGWATCH_H
#include <stdint.h>
#include <stdlib.h>
#include <string.h>   // and plat_sha256_t with its functions, from the file that includes this one (plat.h; the test has a stand-in)

typedef struct { uint64_t serial, code; uint32_t ncode; uint8_t stage, nstage; plat_sha256_t ctl; } nvn_pwatch_t;   // one stage of a program of nstage: its code area, the hash after its control section
typedef struct { nvn_pwatch_t *w; unsigned n, cap; } nvn_pwatch_tab;

static inline int nvn_pwatch_add(nvn_pwatch_tab *t, const nvn_pwatch_t *w) {
    if (t->n == t->cap) {
        unsigned cap = t->cap ? 2 * t->cap : 16; nvn_pwatch_t *m = realloc(t->w, cap * sizeof *m);
        if (!m) return 0;
        t->w = m; t->cap = cap;
    }
    t->w[t->n++] = *w; return 1;
}
// A program's stages go with its serial: at its finalize and at a new SetShaders
static inline void nvn_pwatch_drop(nvn_pwatch_tab *t, uint64_t serial) {
    for (unsigned i = 0; i < t->n;) if (t->w[i].serial == serial) t->w[i] = t->w[--t->n]; else i++;
}
// [*lo, *hi) holds all the watched code; empty when there is none
static inline void nvn_pwatch_span(const nvn_pwatch_tab *t, uint64_t *lo, uint64_t *hi) {
    *lo = UINT64_MAX; *hi = 0;
    for (unsigned i = 0; i < t->n; i++) { uint64_t a = t->w[i].code, e = a + t->w[i].ncode; if (a < *lo) *lo = a; if (e > *hi) *hi = e; }
}
static inline int nvn_pwatch_hit(uint64_t lo, uint64_t hi, uint64_t a, uint64_t n) { return n && a < hi && a + n > lo; }
// The stage's key with this code, as keys_hash makes it
static inline void nvn_pwatch_key(const nvn_pwatch_t *w, const void *code, uint8_t out[8]) {
    plat_sha256_t h = w->ctl; uint8_t md[32];
    plat_sha256_update(&h, code, w->ncode); plat_sha256_final(md, &h); memcpy(out, md, 8);
}

#endif
