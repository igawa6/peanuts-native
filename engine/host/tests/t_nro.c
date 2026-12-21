// Synthetic modules exercise real relocation and nn::ro calls; no game files or executable guest code required.
#include "../loader.c"
#include "../hle_ro.c"
void dm_thread_service_connect(void) {}   // threads started so far have nothing to wait for here
#include <assert.h>
#include <stddef.h>
#include <sys/wait.h>
#include <unistd.h>

struct dm_flags g_flag;
uint64_t now_ns(void) { return 0; }
void gate_register(uint64_t a, const char *k, int n, uint64_t o) { (void)a; (void)k; (void)n; (void)o; }
void hlecount_seal(void) {}
void *hlecount_wrap(const char *kind, const char *name, void *fn) { (void)kind; (void)name; return fn; }
static uint64_t missing;
uint64_t resolve_import(module_t *m, const char *name) { (void)m; (void)name; return (uint64_t)&missing; }
int hle_implements(const char *name) { (void)name; return 0; }
int svc_nro_deactivate(module_t *m) { m->loaded = 0; return 1; }   // no memory mappings in this fixture
static int eos_on;
int eos_standin_on(void) { return eos_on; }   // DM_EOS_STANDIN (hle_eos.c), set by the test

typedef struct {
    Elf64_Sym sym[4];
    char names[32];
    Elf64_Dyn dyn[3];
    Elf64_Rela rel[3];
    uint64_t slots[3], value, bss;
} image;
static image images[3];
static uint8_t raw[2][128];
static ro_module handles[2];
static int inits, finis;
static void init(void) { assert(guest_sym("shared")); inits++; }
static void fini(void) { assert(guest_sym("shared")); finis++; }

static void fixture(int i) {
    image *im = &images[i]; module_t *m = &g_mod[i];
    m->base = (uint8_t *)im; m->size = sizeof *im;
    snprintf(m->name, sizeof m->name, "test%d", i);
    memcpy(im->names, "\0shared\0late\0absent\0", 20);
    m->symtab = im->sym; m->strtab = im->names; m->nsym = 4; m->dyn = im->dyn;
    im->sym[1] = (Elf64_Sym){.st_name = 1, .st_info = 1 << 4, .st_shndx = i ? 1 : 0, .st_value = offsetof(image, value)};
    im->sym[2] = (Elf64_Sym){.st_name = 8, .st_info = STB_WEAK << 4, .st_shndx = i == 1 ? 1 : 0, .st_value = offsetof(image, value)};
    im->sym[3] = (Elf64_Sym){.st_name = 13, .st_info = STB_WEAK << 4};
    im->dyn[0] = (Elf64_Dyn){.d_tag = DT_RELA, .d_un.d_ptr = offsetof(image, rel)};
    im->dyn[1] = (Elf64_Dyn){.d_tag = DT_RELASZ, .d_un.d_val = sizeof im->rel};
    for (int k = 0; k < 3; k++) im->rel[k] = (Elf64_Rela){.r_offset = offsetof(image, slots) + 8 * k, .r_info = (uint64_t)(k + 1) << 32 | R_AARCH64_ABS64, .r_addend = k == 0 ? 8 : 0};
    build_symhash(m);
    if (!i) { m->loaded = 1; g_loaded[g_nloaded++] = m; return; }
    m->nro = 1; m->data_off = offsetof(image, slots); m->pristine_len = offsetof(image, bss) - m->data_off; m->key_page_off = sizeof *im;
    im->value = 123;
    uint8_t *h = raw[i - 1]; memcpy(h + 0x10, "NRO0", 4); *(uint32_t *)(h + 0x18) = sizeof raw[0]; h[0x40] = (uint8_t)i;
    *(uint32_t *)(h + 0x38) = 32; m->nro_size = sizeof raw[0]; plat_sha256(h, sizeof raw[0], m->sha256);
    m->init = (uintptr_t)init - (uintptr_t)m->base; m->fini = (uintptr_t)fini - (uintptr_t)m->base;
}
static void load(int i) { assert(h_ro_LoadModule(&handles[i - 1], raw[i - 1], NULL, 32, 1) == 0); }
static void unload(int i) { h_ro_UnloadModule(&handles[i - 1]); assert(!g_mod[i].loaded); }

int main(void) {
    FILE *manifest = tmpfile(); assert(manifest);
    fputs("# NRO manifest\n\nrefused 00 128\n", manifest);
    for (int i = 0; i < 1432; i++) fprintf(manifest, "nro%d 00 128\n", i);
    rewind(manifest); allocate_modules(3, manifest);
    assert(g_mod_capacity == 1435 && ftell(manifest) == 0); fclose(manifest);
    g_nmod = 3; for (int i = 0; i < 3; i++) fixture(i);
    // An NRO's imports count, loaded or not (Mario Tennis Fever: main is a boot stub, and the game's code is one NRO): test2 imports "late", no module is named main
    assert(dm_game_imports("lat") && !dm_game_imports("nothing"));
    relocate(&g_mod[0]);
    assert(images[0].slots[0] == (uint64_t)&missing + 8);
    assert(images[0].slots[1] == 0 && images[0].slots[2] == 0);
    assert(!guest_sym("shared"));
    size_t size = 0; assert(h_ro_GetBufferSize(&size, raw[0]) == 0 && size == 32);

    assert(!g_mod[1].pristine && !g_mod[2].pristine);
    load(2); load(1);   // deliberately opposite to manifest/hash order
    assert(g_mod[1].pristine && g_mod[2].pristine);
    uint64_t second = (uint64_t)&images[2].value, first = (uint64_t)&images[1].value;
    assert((uint64_t)guest_sym("shared") == second);
    assert(images[0].slots[0] == second + 8 && images[1].slots[0] == second + 8);
    assert(images[0].slots[1] == first && images[2].slots[1] == first);
    assert(images[0].slots[2] == 0);
    uintptr_t p; assert(h_ro_LookupModuleSymbol(&p, &handles[0], "shared") == 0 && p == first);
    assert(h_ro_LoadModule(&handles[0], raw[0], NULL, 32, 1) != 0);

    unload(2);
    assert((uint64_t)guest_sym("shared") == first && images[0].slots[0] == first + 8);
    assert(h_ro_LookupModuleSymbol(&p, &handles[1], "shared") != 0);
    images[2].value = 999; images[2].bss = 456; load(2);
    assert(images[2].value == 123 && images[2].bss == 0 && images[2].slots[0] == first + 8);
    assert((uint64_t)guest_sym("shared") == first);
    unload(1);
    assert(images[0].slots[0] == second + 8 && images[0].slots[1] == 0 && images[2].slots[1] == 0);
    unload(2);
    assert(!guest_sym("shared") && images[0].slots[0] == (uint64_t)&missing + 8);
    assert(inits == 3 && finis == 3);

    // A JIT plugin is loaded alone (hle_jit.c), and a second CreateJitEnvironment after DestroyJitEnvironment loads it again: from its data as rewritten and a zero bss,
    // relocated against itself only. Start from a module never loaded, as the plugin is.
    module_t *alone = &g_mod[1];
    free(alone->pristine); alone->pristine = NULL; alone->loads = 0; alone->loaded = 0; alone->alone = 0;
    memset(images[1].slots, 0, sizeof images[1].slots); images[1].value = 123; images[1].bss = 0;
    uint64_t own = (uint64_t)&images[1].value;
    nro_load_alone(alone);
    assert(alone->pristine && alone->loads == 1 && alone->loaded && alone->alone);
    assert(images[1].slots[0] == own + 8 && images[1].slots[1] == own && images[1].slots[2] == 0);
    assert(!guest_sym("shared"));
    // Not linked with the game: a linked NRO loaded and unloaded meanwhile binds nothing into it
    load(2);
    assert(images[1].slots[2] == 0);
    unload(2);
    // Loaded again while it is loaded (a second environment of the plugin before the first is destroyed): refused, its state not reset under it
    fflush(stdout); fflush(stderr);
    pid_t child = fork();
    if (!child) { nro_load_alone(alone); _exit(0); }
    int st; waitpid(child, &st, 0); assert(WIFSIGNALED(st) && images[1].value == 123);
    images[1].value = 999; images[1].bss = 456; images[1].slots[0] = images[1].slots[1] = images[1].slots[2] = 7;
    nro_unload_alone(alone);   // as h_jit_Destroy ends it, after the plugin's fini
    assert(!alone->loaded && !alone->alone);
    nro_load_alone(alone);
    assert(alone->loads == 2 && images[1].value == 123 && images[1].bss == 0);
    assert(images[1].slots[0] == own + 8 && images[1].slots[1] == own && images[1].slots[2] == 0);
    assert(!guest_sym("shared"));
    nro_unload_alone(alone);
    // No initialized data at all: the first load snapshots nothing, a reload zeroes the bss
    size_t alone_data_off = alone->data_off, alone_plen = alone->pristine_len; free(alone->pristine); alone->pristine = NULL;
    alone->data_off = offsetof(image, bss); alone->pristine_len = 0;
    nro_load_alone(alone); images[1].bss = 5; nro_unload_alone(alone);
    nro_load_alone(alone); assert(images[1].bss == 0 && alone->pristine); nro_unload_alone(alone);
    alone->data_off = alone_data_off; alone->pristine_len = alone_plen;

    // The last manifest slot must support the same lookup, relocation and unload lifecycle as the first ones.
    module_t *first_slot = &g_mod[1];
    int last = g_mod_capacity - 1;
    g_mod[last] = g_mod[2]; memset(&g_mod[2], 0, sizeof g_mod[2]); g_nmod = g_mod_capacity;
    load(2);
    assert(handles[1].module == &g_mod[last] && &g_mod[1] == first_slot);
    assert(nro_find(g_mod[last].sha256) == &g_mod[last]);
    assert((uint64_t)guest_sym("shared") == second && images[0].slots[0] == second + 8);
    h_ro_UnloadModule(&handles[1]); assert(!g_mod[last].loaded && !guest_sym("shared"));

    memcpy(g_refused[0], g_mod[1].sha256, 32); g_nrefused = 1;
    uint8_t nrr[0x380] = {0}; memcpy(nrr, "NRR0", 4); *(uint32_t *)(nrr + 0x340) = 0x350; *(uint32_t *)(nrr + 0x344) = 1;
    memcpy(nrr + 0x350, g_mod[1].sha256, 32);
    assert(h_ro_RegisterModuleInfo(NULL, nrr) != 0);
    // Version 1 (the byte at +5; the Switch 2's: Mario Tennis Fever): a header 0x180 bytes longer, so the hash table's offset and count are at +0x4c0 and +0x4c4.
    // Its +0x340 holds no table (zero here): read there, the NRR would register nothing, and one of only refused hashes would be taken
    uint8_t nrr1[0x500] = {0}; memcpy(nrr1, "NRR0", 4); nrr1[5] = 1; *(uint32_t *)(nrr1 + 0x4c0) = 0x4d0; *(uint32_t *)(nrr1 + 0x4c4) = 1;
    memcpy(nrr1 + 0x4d0, g_mod[1].sha256, 32);
    assert(h_ro_RegisterModuleInfo(NULL, nrr1) != 0);
    assert(h_ro_LoadModule(&handles[0], raw[0], NULL, 32, 1) != 0 && !g_mod[1].loaded);
    // DM_EOS_STANDIN=1: the refused SDK's NRR registers and its load succeeds without loading anything; the handle names the stand-in, whose EOS_* names are the stubs
    // the stand-in answers (here resolve_import's), and nothing else is defined in it. Unloaded, the names are gone again
    eos_on = 1;
    assert(h_ro_RegisterModuleInfo(NULL, nrr) == 0);
    ro_module eh = {0};
    assert(h_ro_LoadModule(&eh, raw[0], NULL, 32, 1) == 0 && eh.module == &g_eos_module && eh.state == 1 && eh.image == raw[0] && !g_mod[1].loaded);
    assert(h_ro_LookupModuleSymbol(&p, &eh, "EOS_Platform_Create") == 0 && p == (uintptr_t)&missing);
    assert(h_ro_LookupModuleSymbol(&p, &eh, "shared") != 0);
    assert(h_ro_LookupModuleSymbol(&p, &eh, "EOS_NotAnExport") != 0);   // an EOS_* name the SDK does not export: not defined, as on Horizon
    assert(h_ro_LookupSymbol(&p, "EOS_Initialize") == 0 && p == (uintptr_t)&missing);
    h_ro_UnloadModule(&eh); assert(eh.state == 0 && !eh.module && g_eos_loads == 0);
    assert(h_ro_LookupSymbol(&p, "EOS_Initialize") != 0);
    eos_on = 0;
    for (int i = 0; i < g_nmod; i++) { free(g_mod[i].symh); free(g_mod[i].pristine); }
    free(g_mod); free(g_loaded);
    puts("NRO relocation, load order, lifecycle, weak symbols, refusal, loading alone and the EOS stand-in: OK");
    return 0;
}

// Test-local stand-ins for the Android platform layer: plat.h refuses a build that is not Android arm64, and this test runs as if for Android on Linux.
// The SHA-256 stand-in only has to tell the fixtures apart; the loader and nn::ro compare the value they both get from it.
void plat_sha256(const void *p, size_t n, uint8_t out[32]) {
    const uint8_t *b = p; uint32_t h = 2166136261u;
    for (size_t i = 0; i < n; i++) { h ^= b[i]; h *= 16777619u; }
    for (int i = 0; i < 32; i++) { out[i] = (uint8_t)(h >> ((i & 3) * 8)); h = h * 1664525u + 1013904223u; }
}
void plat_icache_invalidate(void *p, size_t n) { (void)p; (void)n; }
uint64_t plat_slot_key_entry(unsigned slot) { return 8ull * slot; }
void plat_slot_check(uint64_t k18_entry) { (void)k18_entry; }
const void *plat_table(const char *name, unsigned long *size) { (void)name; if (size) *size = 0; return NULL; }
void *pn_force_lookup(const char *name) { (void)name; return NULL; }
int dm_host_has_pac(void) { return 1; }
void plat_slots_init(void) {}
void *plat_mem_reserve_shared(size_t size) { (void)size; return NULL; }
void plat_sha256_init(plat_sha256_t *c) { memset(c, 0, sizeof *c); }
void plat_sha256_update(plat_sha256_t *c, const void *p, size_t n) { (void)c; (void)p; (void)n; }
void plat_sha256_final(uint8_t out[32], plat_sha256_t *c) { (void)c; memset(out, 0, 32); }
int vka_a32_host_ensure(void) { return 0; }
uint32_t vka_a32_host_import_token(const char *name) { (void)name; return 0; }
