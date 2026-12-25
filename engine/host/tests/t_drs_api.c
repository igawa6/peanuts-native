// Live dynamic-resolution adapters (engine/host/pn_drs_api_rows.h, pn_drs.h/.c): strict row parsing,
// transactional check/patch installation, the state worker's writes, and provider dispatch.
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <unistd.h>
#include <sys/mman.h>
#include "../../host/dm.h"
#include "../../host/pn_drs_api_rows.h"
#include "../../host/pn_drs.c"

static int fails;
#define CHECK(c, ...) do { if (!(c)) { fails++; printf("FAIL %s:%d: ", __FILE__, __LINE__); printf(__VA_ARGS__); printf("\n"); } } while (0)

int plat_mem_read(uint64_t addr, void *out, size_t len) { memcpy(out, (void *)(uintptr_t)addr, len); return 0; }
int plat_mem_write(uint64_t addr, const void *src, size_t len) { memcpy((void *)(uintptr_t)addr, src, len); return 0; }
void plat_icache_invalidate(void *p, size_t len) { (void)p; (void)len; }
void dm_guest_write_prepare(void *addr, size_t len) { (void)addr; (void)len; }

static const char *B = "0123456789abcdef0123456789abcdef";
static void t_parse(void) {
    char list[2048];
    const char *spec = "state=@0x1000&fields=@0x14:u8:0x1|@0x18:f32|@0x16:u8:0x1&check=@0x2000:12345678:9abcdef0&patch=@0x2010:710e111f:7100011f|@0x2014:52807089:52800009";
    snprintf(list, sizeof list, "%s,state,%s,Native scale", B, spec);
    pn_drs_api_row_t r; memset(&r, 0xaa, sizeof r);
    CHECK(pn_drs_api_parse(list, B, &r) == 1, "valid state row");
    CHECK(r.state_slot == 0x1000 && r.nfields == 3 && r.nchecks == 2 && r.npatches == 2, "parsed counts: slot %#x fields %u checks %u patches %u", r.state_slot, r.nfields, r.nchecks, r.npatches);
    CHECK(r.fields[0].kind == DRS_API_U8 && r.fields[0].bits == 1 && r.fields[1].kind == DRS_API_SCALE && !r.fields[1].pct && r.fields[2].off == 0x16, "field order and kinds");
    CHECK(r.checks[0].off == 0x2000 && r.checks[0].want == 0x12345678u && r.checks[1].off == 0x2004 && r.checks[1].want == 0x9abcdef0u, "checks");
    CHECK(r.patches[0].off == 0x2010 && r.patches[0].from == 0x710e111fu && r.patches[0].to == 0x7100011fu, "patch");
    CHECK(pn_drs_api_parse(list, "ffffffffffffffffffffffffffffffff", &r) == 0, "another build: no row");

    snprintf(list, sizeof list, "%s,mygame,opaque=1&x,Native scale", B);
    CHECK(pn_drs_api_parse(list, B, &r) == 1 && !strcmp(r.kind, "mygame") && !strcmp(r.spec, "opaque=1&x") && r.nfields == 0, "opaque provider row");
    snprintf(list, sizeof list, "%s,state,state=@0x1000&fields=@0x18:f32:pct,Native pct", B);
    CHECK(pn_drs_api_parse(list, B, &r) == 1 && r.fields[0].pct == 1, "percent scale field");

    const char *bad[] = {
        "0123456789abcdef0123456789abcdef,state,state=@0x1000&fields=@0x18:f32,Native scale;0123456789abcdef0123456789abcdef,state,state=@0x1000&fields=@0x18:f32,second",
        "0123,state,state=@0x1000&fields=@0x18:f32,x",
        "0123456789abcdef0123456789abcdef,BAD,spec,x",
        "0123456789abcdef0123456789abcdef,state,state=@0x1000&fields=@0x18:f32|@0x20:f32,x",
        "0123456789abcdef0123456789abcdef,state,state=@0x1000&fields=@0x18:u8:0x1,x",
        "0123456789abcdef0123456789abcdef,state,fields=@0x18:f32,x",
        "0123456789abcdef0123456789abcdef,state,state=@0x1001&fields=@0x18:f32,x",
        "0123456789abcdef0123456789abcdef,state,state=@0x1000&fields=@0x18:f32&check=@0x2000:1234,x",
        "0123456789abcdef0123456789abcdef,state,state=@0x1000&fields=@0x18:f32&patch=@0x2000:12345678:12345678,x",
        "0123456789abcdef0123456789abcdef,state,state=@0x1000&fields=@0x18:f32&unknown=1,x",
        "0123456789abcdef0123456789abcdef,state,state=@0x1000&fields=@0x18:u32:0x100000000,x",
        "0123456789abcdef0123456789abcdef,state,state=@0x1000&fields=@0x18:f32,wrong name!",
        "0123456789abcdef0123456789abcdef,state,state=@0x1000&fields=@0x18:f32",
        "0123456789abcdef0123456789abcdef,state,state=@0x1000&fields=@0x18:f32,a,b",
        "0123456789abcdef0123456789abcdef,state,state=@0x1000&fields=@0x18:f32&fields=@0x18:f32,x",
    };
    for (size_t i = 0; i < sizeof bad / sizeof *bad; i++) CHECK(pn_drs_api_parse(bad[i], B, &r) == -1, "bad row %zu accepted: %s", i, bad[i]);
    char many[4096] = ""; for (int i = 0; i < DRS_API_MAX_ROWS + 1; i++) { char b[33]; snprintf(b, sizeof b, "%032x", i + 1); char row[600]; sprintf(row, "%s%032x,mygame,x,n", many, i + 1); strcpy(many, row); (void)b; if (i < DRS_API_MAX_ROWS) strcat(many, ";"); }
    CHECK(pn_drs_api_parse(many, B, &r) == -1, "too many rows accepted");
}

static module_t *fake_main(uint8_t **base_out, size_t size) {
    uint8_t *base = NULL; if (posix_memalign((void **)&base, (size_t)getpagesize(), size)) abort();
    memset(base, 0, size);
    module_t *m = calloc(1, sizeof *m);
    m->base = base; m->size = size; strcpy(m->build_id, B);
    *base_out = base; return m;
}
static const char *STATE_ROW = "0123456789abcdef0123456789abcdef,state,state=@0x1000&fields=@0x14:u8:0x1|@0x18:f32|@0x16:u8:0x1&check=@0x2000:12345678:9abcdef0&patch=@0x2010:710e111f:7100011f|@0x2014:52807089:52800009,Test native scale";
static void t_state(void) {
    uint8_t *base; module_t *m = fake_main(&base, 0x4000);
    uint32_t w = 0x12345678u; memcpy(base + 0x2000, &w, 4); w = 0x9abcdef0u; memcpy(base + 0x2004, &w, 4);
    w = 0x710e111fu; memcpy(base + 0x2010, &w, 4); w = 0x52807089u; memcpy(base + 0x2014, &w, 4);
    uint64_t st = (uint64_t)(uintptr_t)calloc(1, 0x100); memcpy(base + 0x1000, &st, 8);
    setenv("DM_DRS_API_ROWS", STATE_ROW, 1);
    // a wrong check refuses the whole row and leaves every patch word alone
    w = 0xdeadbeefu; memcpy(base + 0x2004, &w, 4);
    CHECK(pn_drs_install(m) == 0 && !pn_drs_active(), "bad check must refuse");
    uint32_t got = 0; memcpy(&got, base + 0x2010, 4); CHECK(got == 0x710e111fu, "refused row patched anything: %08x", got);
    memcpy(base + 0x2004, &(uint32_t){0x9abcdef0u}, 4);
    CHECK(pn_drs_install(m) == 1 && pn_drs_active(), "valid state row installs");
    memcpy(&got, base + 0x2010, 4); uint32_t got2 = 0; memcpy(&got2, base + 0x2014, 4);
    CHECK(got == 0x7100011fu && got2 == 0x52800009u, "patches: %08x %08x", got, got2);
    pn_drs_set(40, 100);
    for (int i = 0; i < 30; i++) { usleep(50000); uint8_t *p = (uint8_t *)(uintptr_t)st; if (*(uint8_t *)(p + 0x14) == 1 && *(uint8_t *)(p + 0x16) == 1) break; }
    uint8_t *p = (uint8_t *)(uintptr_t)st; float f = 0; memcpy(&f, p + 0x18, 4);
    CHECK(p[0x14] == 1 && p[0x16] == 1 && f > 0.399f && f < 0.401f, "state at 40%%: en %u ov %u scale %.4f", p[0x14], p[0x16], f);
    pn_drs_set(70, 100); usleep(250000);
    memcpy(&f, p + 0x18, 4);
    CHECK(f > 0.699f && f < 0.701f, "state at 70%%: %.4f", f);
    pn_drs_set(100, 100); usleep(250000);
    memcpy(&f, p + 0x18, 4);
    CHECK(f > 0.999f && f < 1.001f, "state off: %.4f", f);
    free(base); free(m);
}

static int g_installed, g_calls, g_lo, g_hi; static char g_spec[64];
static int p_install(module_t *main, const char *spec) { g_installed++; (void)main; snprintf(g_spec, sizeof g_spec, "%s", spec); return 1; }
static void p_apply(int lo, int hi) { g_calls++; g_lo = lo; g_hi = hi; }
static const pn_drs_provider_t testp = {"testp", p_install, p_apply};
static void t_provider(void) {
    CHECK(pn_drs_provider_register(&testp) == 1 && pn_drs_provider_register(&testp) == 0, "register once");
    pn_drs_provider_t bad = {"state", p_install, p_apply}; CHECK(pn_drs_provider_register(&bad) == 0, "reserved kind");
    uint8_t *base; module_t *m = fake_main(&base, 0x1000);
    setenv("DM_DRS_API_ROWS", "0123456789abcdef0123456789abcdef,unknown,x,n", 1);
    CHECK(pn_drs_install(m) == 0 && !pn_drs_active(), "unknown provider refuses");
    setenv("DM_DRS_API_ROWS", "0123456789abcdef0123456789abcdef,testp,opaque-spec,Test provider", 1);
    CHECK(pn_drs_install(m) == 1 && pn_drs_active() && g_installed == 1 && !strcmp(g_spec, "opaque-spec"), "provider install");
    pn_drs_set(40, 100); CHECK(g_calls == 1 && g_lo == 40 && g_hi == 100, "provider apply 40,100: %d %d %d", g_calls, g_lo, g_hi);
    pn_drs_set(5, 200); CHECK(g_calls == 2 && g_lo == 0 && g_hi == 100, "provider clamps 5,200 -> 0,100: %d %d", g_lo, g_hi);
    pn_drs_set(30, 20); CHECK(g_calls == 3 && g_lo == 20 && g_hi == 20, "provider clamps 30,20 -> 20,20: %d %d", g_lo, g_hi);
    free(base); free(m);
}

int main(int argc, char **argv) {
    const char *mode = argc > 1 ? argv[1] : "parse";
    if (!strcmp(mode, "parse")) t_parse(); else if (!strcmp(mode, "state")) t_state(); else if (!strcmp(mode, "provider")) t_provider(); else return 2;
    if (fails) { printf("t_drs_api %s: %d FAILED\n", mode, fails); return 1; }
    printf("t_drs_api %s: ok\n", mode); return 0;
}
