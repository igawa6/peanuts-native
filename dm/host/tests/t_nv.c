// nv::GetGraphicsMemoryInfo writes exactly the record its SDK defines: 0x20 bytes on SDK 10 and older, 0x40 from SDK 11 on (and when the version is unknown)
#include "../../gfx/hle_nv.c"
#include <assert.h>

// The modules nv::SetGraphicsAllocator looks through: a driver module with the SDK's own function and, when `player` is on, one with the movie player's
module_t *g_mod; int g_nmod;
static module_t mods[2]; static int player, sdk_calls; static void *sdk_user;
static void sdk_set(nv_alloc_fn a, nv_free_fn f, nv_realloc_fn r, void *u) { (void)a; (void)f; (void)r; sdk_calls++; sdk_user = u; }
void *module_sym(module_t *m, const char *name) {
    if (m == &mods[0] && strstr(name, "SetGraphicsAllocator")) return (void *)sdk_set;
    if (m == &mods[1] && player && !strncmp(name, "_ZN5movie12SetAllocator", 23)) return (void *)sdk_set;
    return NULL;
}
static int sdk;
int dm_sdk_major(void) { return sdk; }

// The record between two guard words; after it, the old record again in an allocation of exactly its size, for AddressSanitizer
static void check(int major, uint64_t pool) {
    sdk = major;
    unsigned n = DM_SDK_OLD(major) ? 4 : 8;
    const uint64_t guard = UINT64_C(0xa5a5a5a5a5a5a5a5);
    struct { uint64_t before, out[8], after; } block;
    memset(&block, 0xa5, sizeof(block));
    h_nv_MemInfo(block.out);
    assert(block.before == guard && block.after == guard);
    for (unsigned i = 0; i < 8; i++) assert(block.out[i] == (i >= n ? guard : i == 0 || i == 2 ? pool : 0));
    uint64_t *exact = malloc(n * 8); assert(exact);
    h_nv_MemInfo(exact);
    free(exact);
}
int main(void) {
    static const int majors[] = {3, 10, 11, 20, 22, 0};
    unsigned char storage[4096];
    for (unsigned i = 0; i < sizeof(majors) / sizeof(majors[0]); i++) {
        check(majors[i], 0);
        h_nv_Init(storage, sizeof(storage));
        check(majors[i], sizeof(storage));
        h_nv_Fin();
        check(majors[i], 0);
    }
    g_mod = mods; g_nmod = 2;
    h_nv_SetAlloc(NULL, NULL, NULL, &player);
    assert(g_nv_alloc.user == &player && sdk_calls == 0);   // no movie player: recorded only
    player = 1; sdk = 11;
    h_nv_SetAlloc(NULL, NULL, NULL, &sdk_calls);
    assert(g_nv_alloc.user == &sdk_calls && sdk_calls == 0);   // a newer SDK with the player: recorded only
    sdk = 1;
    h_nv_SetAlloc(NULL, NULL, NULL, &sdk_calls);
    assert(g_nv_alloc.user == &sdk_calls && sdk_calls == 1 && sdk_user == &sdk_calls);   // SDK 1.x with the player: the SDK's own function runs too
    h_nv_SetAlloc(NULL, NULL, NULL, &player);
    assert(g_nv_alloc.user == &player && sdk_calls == 1);   // and only once
    puts("NV memory: the 0x20-byte record on SDK 10 and older, 0x40 bytes from SDK 11 on, pool figures in both");
    return 0;
}
