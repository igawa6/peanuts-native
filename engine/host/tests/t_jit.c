// The nn::jit service (hle_jit.c) with a synthetic plugin: no game files and no guest code. The plugin writes a native ret into the writable code view, and the test runs it
// through the executable view, which checks the two-view mapping and the instruction-cache step without an AArch64 process.
#include "../hle_jit.c"
#include <assert.h>
#include <stdlib.h>

__thread _Atomic int dm_host_work;

static module_t fake_module;
static int unloads, fini_calls;
static jit_config *seen_cfg;
static uint64_t fake_now;

uint64_t now_ns(void) { return ++fake_now; }
void plat_sha256(const void *p, size_t n, uint8_t out[32]) { (void)p; (void)n; memset(out, 0, 32); }
void plat_icache_invalidate(void *p, size_t n) { (void)p; (void)n; }
module_t *nro_find(const uint8_t sha256[32]) { (void)sha256; return &fake_module; }
void nro_load_alone(module_t *m) { m->loaded = 1; m->alone = 1; m->loads++; }
void nro_unload_alone(module_t *m) { assert(m->alone); m->loaded = 0; m->alone = 0; unloads++; }

static void fake_fini(void) { fini_calls++; }
static uint64_t fake_get_version(void) { return 1; }
static void fake_configure(uint32_t *flags) { *flags = 0; }
static void fake_on_prepared(jit_config *cfg) {
    assert(cfg->user_rx.offset && cfg->sys_rx.offset && cfg->user_rx.offset != cfg->sys_rx.offset);   // Horizon's two views
    assert(cfg->user_rx.size == cfg->sys_rx.size && cfg->user_rx.size >= 0x200000);
    assert(cfg->user_ro.offset == cfg->sys_ro.offset && cfg->user_ro.size >= 0x200000);
    seen_cfg = cfg;
}
static size_t emit_ret(uint8_t *p) {
#if defined(__x86_64__) || defined(__i386__)
    p[0] = 0xc3; return 1;   // the host the test runs on, not the Android target the as-if flags name
#else
    uint32_t w = 0xd65f03c0u; memcpy(p, &w, 4); return 4;
#endif
}
static uint64_t fake_generate(int *ret, jit_range *o0, jit_range *o1, jit_config *cfg, uint64_t cmd, const void *in, size_t in_size, const jit_range *c0_in,
                              const jit_range *c1_in, const void *data, size_t data_size, void *out, size_t out_size) {
    assert(cmd == 4 && in && in_size == 8 && c0_in->offset == 0 && c0_in->size == 0x100 && c1_in->size == 0 && data_size == 8 && out && out_size == 16);
    size_t n = emit_ret((uint8_t *)(uintptr_t)(cfg->sys_rx.offset + 0x100));   // the writable view
    *o0 = (jit_range){0x100, n}; *o1 = (jit_range){0, 0}; *ret = 0;
    return 0;
}
static uint64_t fake_control(int *ret, jit_config *cfg, uint64_t cmd, const void *in, size_t in_size, void *out, size_t out_size) {
    (void)cfg; (void)in; (void)in_size; (void)out; (void)out_size;
    *ret = (int)cmd + 3;
    return 0;
}
void *module_sym(module_t *m, const char *name) {
    (void)m;
    static const struct { const char *name; void *fn; } t[] = {
        {"nnjitpluginGetVersion", (void *)fake_get_version}, {"nnjitpluginConfigure", (void *)fake_configure},
        {"nnjitpluginOnPrepared", (void *)fake_on_prepared}, {"nnjitpluginGenerateCode", (void *)fake_generate},
        {"nnjitpluginControl", (void *)fake_control},
    };
    for (unsigned i = 0; i < sizeof t / sizeof *t; i++) if (!strcmp(name, t[i].name)) return t[i].fn;
    return NULL;
}

int main(void) {
    static uint8_t nro[0x100] = {0};
    memcpy(nro + 0x10, "NRO0", 4); *(uint32_t *)(nro + 0x18) = sizeof nro;
    memset(&fake_module, 0, sizeof fake_module);
    strcpy(fake_module.name, "fakejit"); fake_module.nro = 1;
    fake_module.base = (uint8_t *)&fake_module;
    fake_module.fini = (uint64_t)((uintptr_t)fake_fini - (uintptr_t)fake_module.base);

    void *work = NULL;
    assert(posix_memalign(&work, 0x200000, 0x600000) == 0);
    uint64_t cfg[2] = {0x200000, 0x200000};
    uint64_t plug[5] = {(uint64_t)(uintptr_t)nro, sizeof nro, 0, 0, 0x200000};   // NRR empty, NRO first, transfer memory 2 MB
    void *out = NULL;
    assert(h_jit_Create(&out, cfg, plug, (uint8_t *)work, 0x600000) == 0 && out);
    jit_env *e = out;
    assert(seen_cfg == &e->cfg && e->rx && e->cfg.sys_rx.offset && e->rx != e->cfg.sys_rx.offset);

    jit_range o0 = {0}, o1 = {0}, c0 = {0, 0x100}, c1 = {0, 0};
    uint64_t in = 0x1234, data = 0x5678; uint8_t outbuf[16] = {0};
    assert(h_jit_Generate(&o0, &o1, e, 4, &in, sizeof in, &c0, &c1, &data, sizeof data, outbuf, sizeof outbuf) == 0);
    assert(o0.offset == 0x100 && o0.size && o1.size == 0);
    int (*generated)(void) = (int (*)(void))(uintptr_t)(e->rx + o0.offset);
    (void)generated();   // the ret through the executable view
    assert(h_jit_Control(e, 4, NULL, 0, NULL, 0) == 7);
    jit_info info = h_jit_Info(e);
    assert(info.rx == e->rx && info.rx_size == 0x200000 && info.ro == e->ro && info.ro_size == 0x200000);
    assert(e->ncalls[4] == 1 && e->nbytes[4] == o0.size);

    h_jit_Destroy(e);
    assert(fini_calls == 1 && unloads == 1 && !fake_module.loaded && !fake_module.alone);
    free(work);
    puts("nn::jit service: two code views, generated ret executed, Control, info, fini before unload: OK");
    return 0;
}