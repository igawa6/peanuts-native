// nv:: (the GPU driver glue layer beneath NVN: creates transfer memory, connects to the nvdrv service). NVN has been replaced wholesale with a host null device, so this layer has nothing to do.
// The allocator callbacks are recorded in the host global g_nv_alloc; the graphics layer takes them from here later when it needs to allocate memory with the game's allocator.
#include "../host/hle.h"

typedef void *(*nv_alloc_fn)(unsigned long size, unsigned long align, void *user);
typedef void (*nv_free_fn)(void *p, void *user);
typedef void *(*nv_realloc_fn)(void *p, unsigned long size, void *user);
struct nv_allocator { nv_alloc_fn alloc; nv_free_fn free; nv_realloc_fn realloc; void *user; };
struct nv_allocator g_nv_alloc, g_nv_devtools_alloc;
// The graphics pool the game installs (nv::MemoryInfo reports on it). Nothing is allocated from it on the host: the graphics layer allocates its own Metal objects
static struct { void *mem; unsigned long size; int inited; } g_nv_pool;

#define WHY "NVN has been replaced wholesale with a host null device, so the driver glue layer has nothing to do"
// PEANUTS begin: the SDK's own movie player (a module that defines movie::SetAllocator: Android's media framework over NVMM) runs natively and takes its objects from the driver's NvOs
// heap (android::HeapObject::operator new → NvOsAlloc), which is the allocator given here. Recorded only, NvOsAlloc returned null and the player constructed an AMessage at address 0
// (Ben 10, SDK 1.6.0, at the first logo movie). The SDK's own function only stores the callbacks and points the NvOs table at them, so it runs too in such a process.
// Only on SDK 1.x, the one version where that framework was seen to need it: other games keep the recorded-only path, and one with the movie module on a newer SDK
// leaves a line, so a like crash there names its cause
#define NV_SET_ALLOC "_ZN2nv20SetGraphicsAllocatorEPFPvmmS0_EPFvS0_S0_EPFS0_S0_mS0_ES0_"
static void nv_native_allocator(nv_alloc_fn a, nv_free_fn f, nv_realloc_fn r, void *u) {
    static int given;   // once: the SDK's function refuses a second allocator, and the host's nv::FinalizeGraphics leaves the driver's pointers set
    if (given) return;
    void (*set)(nv_alloc_fn, nv_free_fn, nv_realloc_fn, void *) = NULL; int player = 0;
    for (int i = 0; i < g_nmod; i++) {
        if (module_sym(&g_mod[i], "_ZN5movie12SetAllocatorEPFPvmmS0_EPFvS0_S0_EPFS0_S0_mS0_ES0_")) player = 1;
        void *p = module_sym(&g_mod[i], NV_SET_ALLOC); if (p) set = p;
    }
    if (!player || !set) return;
    int m = dm_sdk_major();
    if (m != 1) { static int said; if (!said) { said = 1; LOG("nv::SetGraphicsAllocator: the movie player's module is here (SDK %d): recorded only, as for every SDK after 1.x", m); } return; }
    given = 1; set(a, f, r, u);
    LOG("nv::SetGraphicsAllocator: also given to the SDK's own driver heap (NvOsAlloc), for its native movie player");
}
// PEANUTS end
HLE_FORCE("_ZN2nv20SetGraphicsAllocatorEPFPvmmS0_EPFvS0_S0_EPFS0_S0_mS0_ES0_", WHY "; allocator recorded in g_nv_alloc",
          void, h_nv_SetAlloc, nv_alloc_fn a, nv_free_fn f, nv_realloc_fn r, void *u) { g_nv_alloc = (struct nv_allocator){a, f, r, u}; nv_native_allocator(a, f, r, u); }
HLE_FORCE("_ZN2nv28SetGraphicsDevtoolsAllocatorEPFPvmmS0_EPFvS0_S0_EPFS0_S0_mS0_ES0_", WHY "; allocator recorded in g_nv_devtools_alloc",
          void, h_nv_SetDevAlloc, nv_alloc_fn a, nv_free_fn f, nv_realloc_fn r, void *u) { g_nv_devtools_alloc = (struct nv_allocator){a, f, r, u}; }
HLE_FORCE("_ZN2nv18InitializeGraphicsEPvm", WHY "; pool recorded for nv::GetGraphicsMemoryInfo", void, h_nv_Init, void *mem, unsigned long size) {
    g_nv_pool = (typeof(g_nv_pool)){mem, size, 1};
    LOG("nv::InitializeGraphics: pool %.2f MB, recorded (the host's graphics layer allocates its own)", size / 1048576.0);
}
HLE_FORCE("_ZN2nv16FinalizeGraphicsEv", WHY, void, h_nv_Fin, void) { g_nv_pool = (typeof(g_nv_pool)){0}; }
// nv::InitCheck aborts unless graphics are initialised. Its own implementation tests the SDK's flag, which nv::InitializeGraphics sets, and that runs on the host instead:
// Donkey Kong Bananza (SDK 20.5.19 Ounce) calls it from main+0xe19d04 once gameplay starts, and aborted at sdk+0x57582c. The host's record of the initialisation answers it
HLE_FORCE("_ZN2nv9InitCheckEv", WHY "; nv::InitializeGraphics recorded on the host", void, h_nv_InitCheck, void) {
    if (!g_nv_pool.inited) die("nv::InitCheck: graphics not initialised (nv::InitializeGraphics was not called)");
}
// The Switch 2's form of the same check: nn::gs::sdk::CheckGraphicsSystemInitialized(caller name) aborts unless BootGraphicsSystem set the sdk's flag, and BootGraphicsSystem runs only
// inside the driver's nv::InitializeGraphics, which the host takes over. Mario Kart World 1.8.0's nn::camera::Initialize (in its main, main+0xcdebc0, at boot) aborted at sdk+0x46e8b8
HLE_FORCE("_ZN2nn2gs3sdk30CheckGraphicsSystemInitializedEPKcm", "the graphics system's boot is nv::InitializeGraphics, recorded on the host", void, h_gs_CheckInit, const char *who, unsigned long n) {
    if (!g_nv_pool.inited) die("%.*s: the graphics system is not booted (nv::InitializeGraphics was not called)", (int)(n < 64 ? n : 64), who ? who : "?");
}
// nv::MemoryInfo is 64-bit counters, the SDK fills them from sign-extended 32-bit driver counters. Its size follows the SDK: 0x20 bytes (four counters) on SDK 10 and older,
// 0x40 bytes from SDK 11 on (where the SDK zeroes all 0x40 when nv is not initialised). Writing 0x40 on an old SDK overran the caller's record by 32 bytes (Hyrule Warriors:
// Definitive Edition, SDK 3.5.1). Its own implementation reads the NV driver object, which the host never creates, so it faults: Well Dweller crashed there (sdk+0x4656c8,
// x0 = 0) while reporting video memory at startup. Report the pool the game installed, with nothing used from it
HLE_FORCE("_ZN2nv21GetGraphicsMemoryInfoEPNS_10MemoryInfoE", WHY "; pool figures from nv::InitializeGraphics, no driver statistics", void, h_nv_MemInfo, uint64_t *out) {
    memset(out, 0, DM_SDK_OLD(dm_sdk_major()) ? 0x20 : 0x40);
    if (g_nv_pool.inited) { out[0] = g_nv_pool.size; out[2] = g_nv_pool.size; }   // [0] total, [1] used (0), [2] free: within the four counters of both sizes
}
HLE_FORCE("_ZN2nv22DumpGraphicsMemoryInfoEv", WHY "; the dump goes to the host log", void, h_nv_Dump, void) {
    LOG("nv::DumpGraphicsMemoryInfo: pool %.2f MB, 0 used (host graphics layer)", g_nv_pool.size / 1048576.0);
}
