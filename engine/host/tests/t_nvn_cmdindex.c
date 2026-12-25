// The index of a command list's fences, waits, signals and CALLs (engine/gfx/nvn/nvn_cmdindex.h): what a submit finds through it is what reading every record finds.
//   1. random lists, some of them calling others, recorded again and again at the same handles, with lists the index never saw, more records than an entry holds, and slots two
//      handles share: the walk through the index gives the records of the whole walk, in order (signals and event waits: up to a list's first wait or signal, all a submit uses);
//   2. a list recorded again while another thread records lists of the same slots: a lookup gives the list's own positions or nothing, never the older recording's or a mix.
#include "../../gfx/nvn/nvn_cmdindex.h"
#include <assert.h>
#include <pthread.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
enum { END, JUMP, CALL, DRAW, FENCE, WSYNC, WEVENT, SIGNAL };
typedef struct { uint32_t op, size; uint64_t a; } rec_t;   // every record 16 bytes
static nvn_cix_tab g_tab;
static uint32_t g_rng = 1;
static uint32_t rnd(uint32_t n) { g_rng ^= g_rng << 13; g_rng ^= g_rng >> 17; g_rng ^= g_rng << 5; return g_rng % n; }

enum { LISTS = 600, RECS = 64, SEGS = 3 };
static rec_t g_mem[LISTS][SEGS][RECS + 2];
static const uint8_t *list_at(int i) { return (const uint8_t *)g_mem[i][0]; }
// As nvn_cmdmem.c cmd_index_note
static void note(nvn_cix *x, const rec_t *r) {
    if (r->op != CALL && r->op != FENCE && r->op != WSYNC && r->op != WEVENT && r->op != SIGNAL) return;
    if ((r->op == SIGNAL || r->op == WEVENT) && x->w0) return;
    if (r->op != CALL && r->op != FENCE) x->w0 = 1;
    nvn_cix_add(x, (const uint8_t *)r);
}
static void record(int l, int file) {
    nvn_cix x = {0}; int seg = 0, n = 0, total = (int)rnd(RECS * SEGS - 8), dense = rnd(3) ? !rnd(4) : 9;   // 9: no such record, as most lists
    for (int k = 0; k < total; k++) {
        if (n == RECS) { g_mem[l][seg][n] = (rec_t){JUMP, 16, (uint64_t)(uintptr_t)g_mem[l][seg + 1]}; seg++; n = 0; }
        rec_t *r = &g_mem[l][seg][n++]; uint32_t v = dense == 9 ? 9 : rnd(dense ? 8 : 60);
        *r = (rec_t){v == 0 ? FENCE : v == 1 ? WSYNC : v == 2 ? WEVENT : v == 3 ? SIGNAL : v == 4 && l > 0 ? CALL : DRAW, 16, 0};
        r->a = r->op == CALL ? (uint64_t)(uintptr_t)list_at((int)rnd((uint32_t)l)) : rnd(1u << 30);   // calls go to lower lists: no cycle
        note(&x, r);
    }
    g_mem[l][seg][n] = (rec_t){END, 8, 0};
    if (file) nvn_cix_put(&g_tab, list_at(l), &x);
}
// What a submit does with each record, as a trace (vka_worker.c sync_rec): fences, sync waits, and the first of the waits and signals
typedef struct { const uint8_t *p[200000]; int n, w0; long read; } trace;
static void walk(const uint8_t *p, int index, int depth, trace *t);
static void one(const uint8_t *p, int index, int depth, trace *t) {
    rec_t r; memcpy(&r, p, sizeof r); int use = r.op == FENCE || r.op == WSYNC || ((r.op == WEVENT || r.op == SIGNAL) && !t->w0);
    if (r.op == CALL && depth < 3) walk((const uint8_t *)(uintptr_t)r.a, index, depth + 1, t);
    if (r.op == WSYNC || r.op == WEVENT || r.op == SIGNAL) t->w0 = 1;
    if (use) { assert(t->n < 200000); t->p[t->n++] = p; }
}
static void walk(const uint8_t *p, int index, int depth, trace *t) {
    nvn_cix x;
    if (index && nvn_cix_get(&g_tab, p, &x)) {
        for (uint32_t i = 0; i + (x.more != 0) < x.n; i++) { t->read++; one(x.at[i], index, depth, t); }
        if (!x.more) return;
        p = x.at[x.n - 1];
    }
    for (;;) {
        rec_t r; memcpy(&r, p, 8); t->read++;
        if (r.op == END) return;
        if (r.op == JUMP) { memcpy(&p, p + 8, 8); continue; }
        one(p, index, depth, t); p += r.size;
    }
}
// Part 2: one writer records h again with a new count each time and tells the reader which (as a game hands a list over); another fills the slot with other handles
static _Atomic int g_stop; static uint8_t g_h[8], g_others[1 << 22]; static const uint8_t *g_same[64]; static int g_nsame;
static void *fill(void *a) { (void)a; for (uint32_t i = 0; !atomic_load(&g_stop); i++) { nvn_cix x = {0}; const uint8_t *h = g_same[i % (uint32_t)g_nsame]; for (int k = 0; k < 14 && i % 3; k++) nvn_cix_add(&x, h); nvn_cix_put(&g_tab, h, &x); } return NULL; }
int main(void) {
    static trace a, b; long whole = 0, less = 0; int lookups = 0;
    for (int l = 0; l < LISTS; l++) record(l, l % 7 != 0);
    for (int round = 0; round < 4000; round++) {
        for (int k = 0; k < 6; k++) { int l = (int)rnd(LISTS); record(l, l % 7 != 0); }   // l % 7 == 0: lists the index never holds
        int l = (int)rnd(LISTS); a.n = a.w0 = b.n = b.w0 = 0; a.read = b.read = 0;
        walk(list_at(l), 0, 0, &a); walk(list_at(l), 1, 0, &b); whole += a.read; less += b.read; lookups++;
        assert(a.n == b.n && a.w0 == b.w0 && !memcmp(a.p, b.p, (size_t)a.n * sizeof a.p[0]));
    }
    assert(less < whole);
    printf("  the same records in %d submits: %ld read whole, %ld through the index\n", lookups, whole, less);
    // two handles of one slot: the later one puts the earlier one out, which then reads as not held
    for (size_t i = 0; i < sizeof g_others && g_nsame < 64; i += 8) if (nvn_cix_slot(&g_tab, g_others + i) == nvn_cix_slot(&g_tab, g_h)) g_same[g_nsame++] = g_others + i;
    assert(g_nsame > 1); nvn_cix x = {0}, y; nvn_cix_add(&x, g_h);
    nvn_cix_put(&g_tab, g_h, &x); assert(nvn_cix_get(&g_tab, g_h, &y) && y.n == 1 && !y.more && y.at[0] == g_h);
    nvn_cix_put(&g_tab, g_same[0], &x); assert(!nvn_cix_get(&g_tab, g_h, &y) && nvn_cix_get(&g_tab, g_same[0], &y));
    // a list recorded again without such a record, then with one: never the older recording's; more empty lists than places: an unlisted one is not held
    nvn_cix none = {0};
    nvn_cix_put(&g_tab, g_same[0], &none); assert(nvn_cix_empty(&g_tab, g_same[0]) && nvn_cix_get(&g_tab, g_same[0], &y) && !y.n && !y.more);
    nvn_cix_put(&g_tab, g_same[1], &none); nvn_cix_put(&g_tab, g_h, &none); assert(nvn_cix_empty(&g_tab, g_h) && nvn_cix_empty(&g_tab, g_same[0]) + nvn_cix_empty(&g_tab, g_same[1]) == 1);
    for (int i = 0; i < 2; i++) if (!nvn_cix_empty(&g_tab, g_same[i])) assert(!nvn_cix_get(&g_tab, g_same[i], &y));
    nvn_cix_put(&g_tab, g_h, &x); assert(!nvn_cix_empty(&g_tab, g_h) && nvn_cix_get(&g_tab, g_h, &y) && y.n == 1);
    pthread_t th[2]; for (int i = 0; i < 2; i++) pthread_create(&th[i], NULL, fill, NULL);
    long held = 0, missing = 0;
    for (uint32_t i = 0; i < 3000000; i++) {
        nvn_cix r = {0}; uint32_t n = i % 15; for (uint32_t k = 0; k < n; k++) nvn_cix_add(&r, (const uint8_t *)(uintptr_t)(0x1000 + i));
        nvn_cix_put(&g_tab, g_h, &r);
        if (!nvn_cix_get(&g_tab, g_h, &y)) { missing++; continue; }
        held++; assert(y.n == n && !y.more); for (uint32_t k = 0; k < n; k++) assert(y.at[k] == (const uint8_t *)(uintptr_t)(0x1000 + i));
    }
    atomic_store(&g_stop, 1); for (int i = 0; i < 2; i++) pthread_join(th[i], NULL);
    assert(held > 0); printf("  recorded again under contention: %ld lookups held the new list, %ld held nothing, none an old one\n", held, missing);
    puts("t_nvn_cmdindex: all passed"); return 0;
}
