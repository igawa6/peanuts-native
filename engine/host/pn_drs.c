// The generic live dynamic-resolution adapter (pn_drs.h): profile rows select the declarative
// `state` adapter or a C provider by main build ID, never a title ID or a shared-code game branch.
#include "pn_drs.h"
#include "pn_drs_api_rows.h"
#include <pthread.h>
#include <stdatomic.h>
#include <sys/mman.h>
#include <unistd.h>

#define MAX_PROVIDERS 8
static const pn_drs_provider_t *g_providers[MAX_PROVIDERS];
static int g_nproviders;

int pn_drs_provider_register(const pn_drs_provider_t *p) {
    if (!p || !p->name || !*p->name || !p->install || !p->apply || !strcmp(p->name, "state")) return 0;
    for (int i = 0; i < g_nproviders; i++) if (!strcmp(g_providers[i]->name, p->name)) return 0;
    if (g_nproviders == MAX_PROVIDERS) return 0;
    g_providers[g_nproviders++] = p;
    return 1;
}

enum { KIND_NONE = 0, KIND_STATE, KIND_PROVIDER };
static _Atomic int g_kind;
static module_t *g_main;
static pn_drs_api_row_t g_row;
static const pn_drs_provider_t *g_provider;
static _Atomic int g_want_pct;      // kind state: 1..100, 0 = no slider request yet
static _Atomic int g_applied_pct;
static pthread_once_t g_worker_once = PTHREAD_ONCE_INIT;

static int state_ptr(uint64_t *out) {
    uint64_t p = 0;
    if (!g_main || g_row.state_slot > g_main->size || g_main->size - g_row.state_slot < 8) return 0;
    if (plat_mem_read((uint64_t)(uintptr_t)(g_main->base + g_row.state_slot), &p, 8)) return 0;
    if (p < 0x10000 || (p & 3)) return 0;
    *out = p;
    return 1;
}

// Write the descriptor's fields in row order (the profile chooses whether enable/override come before or after the scale).
static int state_write(int pct) {
    uint64_t S = 0;
    if (!state_ptr(&S)) return 0;
    if (pct < 1) pct = 1; if (pct > 100) pct = 100;
    for (unsigned i = 0; i < g_row.nfields; i++) {
        const pn_drs_field_t *f = &g_row.fields[i];
        uint32_t bits; size_t width;
        if (f->kind == DRS_API_SCALE) {
            float v = f->pct ? (float)pct : (float)pct / 100.0f;
            memcpy(&bits, &v, 4); width = 4;
        } else if (f->kind == DRS_API_U8) { bits = f->bits; width = 1; }
        else if (f->kind == DRS_API_U16) { bits = f->bits; width = 2; }
        else { bits = f->bits; width = 4; }
        uint64_t a = S + f->off;
        uint8_t chk[4];
        if (plat_mem_read(a, chk, width)) return 0;
        dm_guest_write_prepare((void *)(uintptr_t)a, width);
        if (width == 1) __atomic_store_n((uint8_t *)(uintptr_t)a, (uint8_t)bits, __ATOMIC_RELEASE);
        else if (width == 2) __atomic_store_n((uint16_t *)(uintptr_t)a, (uint16_t)bits, __ATOMIC_RELEASE);
        else __atomic_store_n((uint32_t *)(uintptr_t)a, bits, __ATOMIC_RELEASE);
    }
    return 1;
}

static void *state_worker(void *arg) {
    (void)arg;
    for (;;) {
        usleep(100000);
        int want = atomic_load_explicit(&g_want_pct, memory_order_acquire);
        if (want <= 0 || want == atomic_load_explicit(&g_applied_pct, memory_order_relaxed)) continue;
        if (state_write(want)) {
            atomic_store_explicit(&g_applied_pct, want, memory_order_release);
            LOG("dynamic resolution: %s: %d%% of the display (native controller state)", g_row.what, want);
        }
    }
    return NULL;
}

static void spawn_state_worker(void) {
    pthread_attr_t a;
    if (pthread_attr_init(&a) != 0) return;
    pthread_attr_setdetachstate(&a, PTHREAD_CREATE_DETACHED);
    pthread_t th;
    if (pthread_create(&th, &a, state_worker, NULL) != 0) LOG("[RED] dynamic resolution: %s: could not start the live state worker", g_row.what);
    pthread_attr_destroy(&a);
}

// Validate every check and patch word before touching one: a mismatched build leaves the game's code unchanged.
static int state_patches_install(module_t *m, const pn_drs_api_row_t *r) {
    for (unsigned i = 0; i < r->nchecks; i++) {
        if (r->checks[i].off > m->size || m->size - r->checks[i].off < 4) {
            LOG("[RED] dynamic resolution: %s: drs_api check at main+%#x is outside main", r->what, r->checks[i].off);
            return 0;
        }
        uint32_t got = 0;
        memcpy(&got, m->base + r->checks[i].off, 4);
        if (got != r->checks[i].want) {
            LOG("[RED] dynamic resolution: %s: main+%#x is %08x, expected %08x (drs_api check): the game keeps its own controller", r->what, r->checks[i].off, got, r->checks[i].want);
            return 0;
        }
    }
    uintptr_t pages[DRS_API_MAX_PATCHES]; int npages = 0, pending = 0;
    for (unsigned i = 0; i < r->npatches; i++) {
        if (r->patches[i].off > m->size || m->size - r->patches[i].off < 4) {
            LOG("[RED] dynamic resolution: %s: drs_api patch at main+%#x is outside main", r->what, r->patches[i].off);
            return 0;
        }
        uint32_t got = 0; memcpy(&got, m->base + r->patches[i].off, 4);
        if (got == r->patches[i].to) continue;
        if (got != r->patches[i].from) {
            LOG("[RED] dynamic resolution: %s: main+%#x is %08x, expected %08x (drs_api patch): the game keeps its own controller", r->what, r->patches[i].off, got, r->patches[i].from);
            return 0;
        }
        pending++;
        uintptr_t pg = (uintptr_t)(m->base + r->patches[i].off) & ~(uintptr_t)(getpagesize() - 1);
        int seen = 0; for (int j = 0; j < npages; j++) if (pages[j] == pg) seen = 1;
        if (!seen) { if (npages < DRS_API_MAX_PATCHES) pages[npages++] = pg; }
    }
    if (!pending) return 1;
    size_t ps = (size_t)getpagesize(); int prot = 0;
    for (int j = 0; j < npages; j++) {
        if (mprotect((void *)pages[j], ps, PROT_READ | PROT_WRITE) != 0) {
            LOG("[RED] dynamic resolution: %s: mprotect failed for the drs_api patch: %s", r->what, strerror(errno));
            prot = j; break;
        }
        prot = j + 1;
    }
    if (prot != npages) { for (int j = 0; j < prot; j++) mprotect((void *)pages[j], ps, PROT_READ | PROT_EXEC); return 0; }
    for (unsigned i = 0; i < r->npatches; i++) {
        uint32_t got = 0; memcpy(&got, m->base + r->patches[i].off, 4);
        if (got != r->patches[i].from) continue;
        memcpy(m->base + r->patches[i].off, &r->patches[i].to, 4);
        plat_icache_invalidate(m->base + r->patches[i].off, 4);
        LOG("dynamic resolution: %s: patched main+%#x %08x -> %08x (drs_api)", r->what, r->patches[i].off, r->patches[i].from, r->patches[i].to);
    }
    for (int j = 0; j < npages; j++) mprotect((void *)pages[j], ps, PROT_READ | PROT_EXEC);
    return 1;
}

int pn_drs_install(module_t *m) {
    if (!m) return 0;
    const char *list = getenv("DM_DRS_API_ROWS");
    if (!list || !*list) return 0;
    pn_drs_api_row_t row;
    int r = pn_drs_api_parse(list, m->build_id, &row);
    if (r < 0) { LOG("[RED] dynamic resolution: DM_DRS_API_ROWS: a malformed drs_api row; none applied"); return 0; }
    if (!r) return 0;
    if (!strcmp(row.kind, "state")) {
        if (!state_patches_install(m, &row)) return 0;
        g_main = m; g_row = row;
        atomic_store_explicit(&g_kind, KIND_STATE, memory_order_release);
        LOG("dynamic resolution: %s: drs_api state controller ready (main build %.32s)", row.what, row.build);
        pthread_once(&g_worker_once, spawn_state_worker);
        return 1;
    }
    const pn_drs_provider_t *p = NULL;
    for (int i = 0; i < g_nproviders; i++) if (!strcmp(g_providers[i]->name, row.kind)) p = g_providers[i];
    if (!p) { LOG("[RED] dynamic resolution: %s: drs_api provider '%s' is not registered in this host", row.what, row.kind); return 0; }
    if (!p->install(m, row.spec)) { LOG("[RED] dynamic resolution: %s: drs_api provider '%s' refused this main", row.what, row.kind); return 0; }
    g_provider = p; g_main = m; g_row = row;
    atomic_store_explicit(&g_kind, KIND_PROVIDER, memory_order_release);
    LOG("dynamic resolution: %s: drs_api provider '%s' ready (main build %.32s)", row.what, row.kind, row.build);
    return 1;
}

int pn_drs_active(void) { return atomic_load_explicit(&g_kind, memory_order_acquire) != KIND_NONE; }

int pn_drs_set(int min_pct, int max_pct) {
    int kind = atomic_load_explicit(&g_kind, memory_order_acquire);
    if (kind == KIND_NONE) return 0;
    if (min_pct < 10) min_pct = 0;
    if (max_pct > 100) max_pct = 100;
    if (max_pct < 0) max_pct = 0;
    if (min_pct > max_pct) min_pct = max_pct;
    if (kind == KIND_STATE) {
        int pct = min_pct >= 10 ? min_pct : 100;   // the slider's lower bound is the requested size; 0/100% = full size
        atomic_store_explicit(&g_want_pct, pct, memory_order_release);
        return 1;
    }
    g_provider->apply(min_pct, max_pct);
    return 1;
}
