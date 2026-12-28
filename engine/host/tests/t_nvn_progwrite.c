// a companion writes into a shader's code while the game runs, through nvn_program.c itself ("Code a companion writes"): the program made at SetShaders, the writes told by
// peanuts.c rt_mem_write, the end of the companion's tick, and what the replay is told to draw. The replay, its libraries, the pointer map and SHA-256 are small stand-ins.
// Kirby's Return to Dream Land Deluxe's companion writes 33 words of Kirby's pixel shader for a colour: before, the program kept the key made at SetShaders
#include "../../gfx/nvn/nvn_program.c"
#include <unistd.h>

static int fails;
#define CHECK(c, ...) do { if (!(c)) { fails++; printf("FAIL %s:%d: ", __FILE__, __LINE__); printf(__VA_ARGS__); printf("\n"); } } while (0)

// ---------- Stand-ins ----------
void plat_sha256_init(plat_sha256_t *c) { memset(c, 0, sizeof *c); c->ctx[0] = 0xcbf29ce484222325ull; }
void plat_sha256_update(plat_sha256_t *c, const void *p, size_t n) { const uint8_t *b = p; while (n--) c->ctx[0] = (c->ctx[0] ^ *b++) * 0x100000001b3ull; }
void plat_sha256_final(uint8_t out[32], plat_sha256_t *c) { for (int i = 0; i < 32; i++) out[i] = (uint8_t)(c->ctx[0] >> 8 * (i & 7)); }
struct plat_ptrmap { const void *k[64]; void *v[64]; };   // (its NULL keys are the free slots: nvn_progkeys.h gives none)
plat_ptrmap_t *plat_ptrmap_create(void) { return calloc(1, sizeof(struct plat_ptrmap)); }
void *plat_ptrmap_get(plat_ptrmap_t *m, const void *k) { for (int i = 0; i < 64; i++) if (m->k[i] == k) return m->v[i]; return NULL; }
void plat_ptrmap_set(plat_ptrmap_t *m, const void *k, void *v) { int i = 0; while (m->k[i] && m->k[i] != k) i++; m->k[i] = k; m->v[i] = v; }
void plat_ptrmap_remove(plat_ptrmap_t *m, const void *k) { for (int i = 0; i < 64; i++) if (m->k[i] == k) { m->k[i] = NULL; m->v[i] = NULL; } }
static int unmapped;   // the game gave the code's memory back
static int rd(void *u, uint64_t addr, void *dst, size_t len) { (void)u; if (unmapped) return 0; memcpy(dst, (const void *)(uintptr_t)addr, len); return 1; }   // peanuts.c rt_mem_read
pthread_mutex_t g_sub_mu = PTHREAD_MUTEX_INITIALIZER; int g_log;
void dm_backtrace(uint64_t fp) { (void)fp; }
uint64_t nvn_new_serial(void) { static uint64_t s; return ++s; }
int gpb_addr(uint64_t a, uint64_t n, void **b, uint64_t *o) { (void)a; (void)n; (void)b; (void)o; return 1; }
int nvn_shader_code_readable(uint64_t a, uint64_t n) { (void)a; (void)n; return 0; }
void nvn_tf_ctl_note(const uint8_t key[8], const void *control) { (void)key; (void)control; }
void gpb_prog_release(prog_t *p) { (void)p; }
void gpb_prog_forget(const prog_t *p, uint64_t serial) { (void)p; (void)serial; }
void gpb_prog_prefetch(const prog_t *p) { (void)p; }

// the companion's library (the shaders it changes, as the game has them and changed) and the game's
static uint8_t clib[8][8], glib[8][8]; static int nclib, nglib;
static int in(uint8_t (*l)[8], int n, const uint8_t *k) { for (int i = 0; i < n; i++) if (!memcmp(l[i], k, 8)) return 1; return 0; }
int gpb_shader_watched(const uint8_t k[8]) { return in(clib, nclib, k); }
int gpb_shader_known(const uint8_t k[8]) { return in(clib, nclib, k) || in(glib, nglib, k); }
static int rekeys; static uint64_t re_serial; static uint8_t re_key[6][8]; static unsigned re_n;   // what the replay was told last
void gpb_prog_rekey(uint64_t serial, const uint8_t key[6][8], unsigned n) { rekeys++; re_serial = serial; memcpy(re_key, key, sizeof re_key); re_n = n; }

// ---------- The game and the companion ----------
#define NCODE 0x200
static uint8_t ctl_vs[0x880], ctl_ps[0x880], code_vs[NCODE], code_ps[NCODE];
static void key_of(const uint8_t *ctl, const uint8_t *code, uint8_t out[8]) {
    NVNshaderData sd = {.data = (uint64_t)(uintptr_t)code, .control = ctl}; CHECK(keys_hash(&sd, 1, out, NULL), "no key");
}
static void put(uint8_t *at, uint64_t v) { memcpy(at, &v, 8); nvn_prog_code_written((uint64_t)(uintptr_t)at, 8); }   // peanuts.c rt_mem_write
static void set_shaders(NVNprogram *p) {
    NVNshaderData sd[2] = {{.data = (uint64_t)(uintptr_t)code_vs, .control = ctl_vs}, {.data = (uint64_t)(uintptr_t)code_ps, .control = ctl_ps}};
    h_nvnProgramSetShaders(p, 2, sd);
}

// the table alone (nvn_progwatch.h): nothing watched, more than its first size, stages dropped in another order than added, the edges of the watched code
static void table(void) {
    nvn_pwatch_tab t = {0}; uint64_t lo, hi;
    nvn_pwatch_span(&t, &lo, &hi); CHECK(!nvn_pwatch_hit(lo, hi, 0, 8) && !nvn_pwatch_hit(lo, hi, UINT64_MAX - 8, 8), "a write is a hit with nothing watched");
    for (uint64_t s = 1; s <= 40; s++) for (uint8_t st = 0; st < 2; st++) {
        nvn_pwatch_t w = {.serial = s, .code = 0x10000 * s + 0x4000 * st, .ncode = 0x1000, .stage = st, .nstage = 2}; CHECK(nvn_pwatch_add(&t, &w), "no memory");
    }
    for (uint64_t s = 40; s; s -= 2) nvn_pwatch_drop(&t, s);
    int even = 0; for (unsigned i = 0; i < t.n; i++) even += !(t.w[i].serial & 1);
    nvn_pwatch_span(&t, &lo, &hi);
    CHECK(t.n == 40 && !even && lo == 0x10000 && hi == 0x275000, "%u stages, %d of dropped programs, span %#llx..%#llx", t.n, even, (unsigned long long)lo, (unsigned long long)hi);
    CHECK(nvn_pwatch_hit(lo, hi, lo - 4, 8) && nvn_pwatch_hit(lo, hi, hi - 8, 8), "a write into watched code is no hit");
    CHECK(!nvn_pwatch_hit(lo, hi, lo - 8, 8) && !nvn_pwatch_hit(lo, hi, hi, 8) && !nvn_pwatch_hit(lo, hi, lo, 0), "a write outside it is a hit");
    free(t.w);
}

int main(void) {
    table();
    for (int i = 0; i < 0x880; i++) { ctl_vs[i] = (uint8_t)(i * 3); ctl_ps[i] = (uint8_t)(i * 5); }
    for (int i = 0; i < NCODE; i++) { code_vs[i] = (uint8_t)(i * 7); code_ps[i] = (uint8_t)(i * 11); }
    uint32_t n = NCODE, own = 0x880;
    memcpy(ctl_vs + 0x704, &n, 4); memcpy(ctl_ps + 0x704, &n, 4); memcpy(ctl_vs + 0x20, &own, 4); memcpy(ctl_ps + 0x20, &own, 4);
    uint64_t was[2]; memcpy(&was[0], code_ps + 0x98, 8); memcpy(&was[1], code_ps + 0xf0, 8);
    uint8_t vs[8], pink[8], purple[8], now[8];
    key_of(ctl_vs, code_vs, vs); key_of(ctl_ps, code_ps, pink);
    memset(code_ps + 0x98, 0x51, 8); memset(code_ps + 0xf0, 0x52, 8); key_of(ctl_ps, code_ps, purple);
    memcpy(code_ps + 0x98, &was[0], 8); memcpy(code_ps + 0xf0, &was[1], 8);
    memcpy(glib[nglib++], vs, 8); memcpy(glib[nglib++], pink, 8);
    memcpy(clib[nclib++], pink, 8); memcpy(clib[nclib++], purple, 8);   // companion_shaders.py: the shader and its changed copy

    NVNprogram a; h_nvnProgramInitialize(&a, NULL); set_shaders(&a);
    const prog_t *pa = (const prog_t *)&a;
    CHECK(g_pw.n == 1, "%u stages watched: the pixel shader alone is one the companion changes", g_pw.n);
    nvn_prog_code_flush(rd); CHECK(!rekeys, "a tick without writes made a key again");
    memset(ctl_ps, 0xee, 0x700);   // the control section is the game's again after SetShaders

    // a change half made is no shader of a library: the program stays as it is drawn
    put(code_ps + 0x98, 0x5151515151515151ull); nvn_prog_code_flush(rd);
    CHECK(!rekeys && prog_key(pa, 1, now) && !memcmp(now, pink, 8), "half a change was drawn");
    // the rest of it: the program's keys are the new pixel shader's and the old vertex shader's
    put(code_ps + 0xf0, 0x5252525252525252ull); nvn_prog_code_flush(rd);
    CHECK(rekeys == 1 && re_serial == pa->serial && re_n == 2 && !memcmp(re_key[0], vs, 8) && !memcmp(re_key[1], purple, 8), "the change is not drawn (%d)", rekeys);
    CHECK(prog_key(pa, 1, now) && !memcmp(now, purple, 8), "a later bind would record the old key");
    nvn_prog_code_flush(rd); CHECK(rekeys == 1, "the keys were made again without a write");
    put(code_ps + 0xf0, 0x5252525252525252ull); nvn_prog_code_flush(rd); CHECK(rekeys == 1, "a write of the same bytes told the replay again");
    uint8_t other[64]; put(other, 1); nvn_prog_code_flush(rd); CHECK(rekeys == 1, "a write elsewhere told the replay");

    // a program made from code already changed (the next scene), and the game's own look put back
    for (int i = 0; i < 0x700; i++) ctl_ps[i] = (uint8_t)(i * 5);
    memcpy(ctl_ps + 0x20, &own, 4);
    NVNprogram b; h_nvnProgramInitialize(&b, NULL); set_shaders(&b);
    CHECK(prog_key((const prog_t *)&b, 1, now) && !memcmp(now, purple, 8) && g_pw.n == 2, "a program made after the change has another key");
    put(code_ps + 0x98, was[0]); put(code_ps + 0xf0, was[1]); nvn_prog_code_flush(rd);
    CHECK(rekeys == 3 && !memcmp(re_key[1], pink, 8), "putting the game's code back told the replay %d times", rekeys - 1);

    // the write may come with a game thread stopped while it holds the keys' lock: it must not wait for it
    alarm(20); pthread_mutex_lock(&g_pk_mu); put(code_ps + 0x98, 0x5151515151515151ull); pthread_mutex_unlock(&g_pk_mu); alarm(0);
    put(code_ps + 0xf0, 0x5252525252525252ull);
    unmapped = 1; nvn_prog_code_flush(rd); CHECK(rekeys == 3, "code the game gave back was read"); unmapped = 0;

    // finalized programs are watched no more
    h_nvnProgramFinalize(&a); CHECK(g_pw.n == 1, "a finalized program is still watched");
    put(code_ps + 0x98, 0x5151515151515151ull); nvn_prog_code_flush(rd); CHECK(rekeys == 4 && re_serial == ((const prog_t *)&b)->serial, "the program left did not change");
    h_nvnProgramFinalize(&b); put(code_ps + 0x98, was[0]); nvn_prog_code_flush(rd); CHECK(rekeys == 4 && !g_pw.n, "a program that is gone was drawn anew");

    printf(fails ? "t_nvn_progwrite: %d FAILED\n" : "t_nvn_progwrite: ok\n", fails);
    return fails != 0;
}
