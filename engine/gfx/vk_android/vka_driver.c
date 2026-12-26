// Custom GPU drivers: DM_VK_DRIVER names a Vulkan driver the launcher installed into the app's private files (app/README.md "Custom GPU drivers"), such as a Mesa Turnip
// build or another Qualcomm release, and the replay runs on it instead of the system's. The driver is loaded as Eden does it, through libadrenotools (BSD-2-Clause,
// third_party/libadrenotools): a private copy of the system libvulkan.so (the loader) in a linker namespace of its own whose hook answers the loader's request for the
// vendor driver with the custom one. libadrenotools is a library of its own, libnxadreno.so, opened here only when a driver is named: its constructor (liblinkernsbypass)
// changes dlopen's page protection, which the system driver path must not see.
//   DM_VK_DRIVER=<folder>   the folder holds the driver and its meta.json ("libraryName": the .so to load), as the driver zips Eden and others use
//   DM_VK_DRIVER=<path>.so  that library (its folder must hold whatever else it loads)
//   unset, empty, "system"  the system libvulkan.so, as before
// DM_VK_HOOKDIR overrides where the hook libraries are (by default the folder libnxhost.so was loaded from, inside the APK). Restart only (vka_ctl.c g_restart).
// A driver that fails to load falls back to the system one, with a [RED] line saying why; one that only fails once the loader asks for it is found by vka_driver_check.
#include "vka.h"
#include <ctype.h>
#include <dlfcn.h>
#include <fcntl.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/stat.h>
#include <sys/sysmacros.h>
#include <unistd.h>

#define ADRENOTOOLS_DRIVER_CUSTOM 1   // third_party/libadrenotools/include/adrenotools/priv.h
typedef void *(*open_libvulkan_fn)(int dlopen_mode, int feature_flags, const char *tmp_lib_dir, const char *hook_lib_dir, const char *custom_driver_dir,
                                   const char *custom_driver_name, const char *file_redirect_dir, void **user_mapping_handle);

static char g_tag[96];     // the custom driver in use (file-name safe), empty for the system's
static char g_asked[96];   // the driver DM_VK_DRIVER names, named the same way, in use or not
static char g_so[1280];    // its library's path, and the file's device and inode (g_so_st, when g_so_ok)
static struct stat g_so_st; static int g_so_ok;

const char *vka_driver_tag(void) { return g_tag[0] ? g_tag : NULL; }
const char *vka_driver_asked(void) { return g_asked[0] ? g_asked : NULL; }

// "libraryName" from a driver folder's meta.json: the one string value the loader needs (a small JSON file; no parser for one key)
static int meta_library(const char *dir, char *out, size_t cap) {
    char p[1024]; snprintf(p, sizeof p, "%s/meta.json", dir);
    FILE *f = fopen(p, "rb"); if (!f) return 0;
    char buf[8192]; size_t n = fread(buf, 1, sizeof buf - 1, f); fclose(f); buf[n] = 0;
    char *k = strstr(buf, "\"libraryName\""); if (!k) return 0;
    char *c = strchr(k + 13, ':'); if (!c) return 0;
    char *q = strchr(c, '"'); if (!q) return 0;
    char *e = strchr(q + 1, '"'); if (!e || (size_t)(e - q - 1) >= cap || e == q + 1) return 0;
    memcpy(out, q + 1, (size_t)(e - q - 1)); out[e - q - 1] = 0;
    return !strchr(out, '/');
}

// The driver's name: its folder's, else the library's
static void set_asked(const char *drv) {
    size_t l = strlen(drv), n = 0;
    const char *sl = strrchr(drv, '/'); if (sl && sl > drv && l > 3 && !strcmp(drv + l - 3, ".so")) l = (size_t)(sl - drv);
    while (l > 1 && drv[l - 1] == '/') l--;
    const char *s = drv + l; while (s > drv && s[-1] != '/') s--;
    for (; s < drv + l && n + 1 < sizeof g_asked; s++) g_asked[n++] = isalnum((unsigned char)*s) || *s == '-' || *s == '_' || *s == '.' ? *s : '_';
    g_asked[n] = 0;
}

// Opened once per process: the readiness check (vka_readiness.c) may open it before the replay's vka_init does, and both get the same library (adrenotools would
// otherwise load the custom driver into a second namespace)
static void *driver_open(void);
void *vka_driver_open(void) {
    static pthread_mutex_t mu = PTHREAD_MUTEX_INITIALIZER; static int tried; static void *lib;
    pthread_mutex_lock(&mu);
    if (!tried) { tried = 1; lib = driver_open(); }
    pthread_mutex_unlock(&mu);
    return lib;
}
// Adreno 740: the texture unit's UBWC flag hint (TPL1_DBG_ECO_CNTL1.TP_UBWC_FLAG_HINT) is one register for every driver on the GPU, and it has to match the system
// driver's: Qualcomm's v6xx drivers leave it off, v7xx ones set it. Mesa's default for the 740 is off (most 740 phones shipped v6xx), so Turnip next to a v7xx
// system driver flips it under SurfaceFlinger, and what the system then composites from compressed buffers comes out garbled: the picture flickers while Android
// composites on the GPU (a screenshot, an overlay). So Turnip on a 740 gets FD_DEV_FEATURES=enable_tp_ubwc_flag_hint=<1 or 0> from the system driver's version
// (the "V@0863" of libGLESv2_adreno.so: 863, at least 700), as DroidDeck does (its #963). The environment's own FD_DEV_FEATURES wins; DM_VK_TU_UBWC_HINT=0 leaves it alone
static int adreno_system_version(void) {   // the system driver's version (863 for 512.863), 0 when not found
    int fd = open("/vendor/lib64/libGLESv2_adreno.so", O_RDONLY | O_CLOEXEC); if (fd < 0) return 0;
    static char buf[1 << 20]; size_t keep = 0; int v = 0; ssize_t n;
    while (!v && (n = read(fd, buf + keep, sizeof buf - keep)) > 0) {
        size_t len = keep + (size_t)n;
        for (size_t i = 0; i + 7 <= len && !v; i++)
            if (buf[i] == 'V' && buf[i + 1] == '@' && isdigit((unsigned char)buf[i + 2]) && isdigit((unsigned char)buf[i + 5])) v = atoi(buf + i + 2);
        keep = len < 8 ? len : 8; memmove(buf, buf + len - keep, keep);
    }
    close(fd); return v;
}
static char g_ubwc_note[200];   // what the hint did, logged at device creation (vka_driver_notes): the driver is opened before the game's log is
static void ubwc_hint(void) {
    if (getenv("FD_DEV_FEATURES") || !VKA_ENV("DM_VK_TU_UBWC_HINT", 1)) { snprintf(g_ubwc_note, sizeof g_ubwc_note, "Turnip: FD_DEV_FEATURES %s", getenv("FD_DEV_FEATURES") ? "set by the environment, kept" : "left alone (DM_VK_TU_UBWC_HINT=0)"); return; }
    char m[64] = ""; int fd = open("/sys/class/kgsl/kgsl-3d0/gpu_model", O_RDONLY | O_CLOEXEC);
    if (fd >= 0) { ssize_t n = read(fd, m, sizeof m - 1); close(fd); if (n > 0) m[n] = 0; }
    if (strncmp(m, "Adreno740", 9)) { snprintf(g_ubwc_note, sizeof g_ubwc_note, "Turnip: not an Adreno 740 (gpu_model \"%s\"): FD_DEV_FEATURES left alone", m); return; }
    int v = adreno_system_version();
    if (!v) { snprintf(g_ubwc_note, sizeof g_ubwc_note, "Turnip on an Adreno 740: the system driver's version was not found, FD_DEV_FEATURES left alone"); return; }
    setenv("FD_DEV_FEATURES", v >= 700 ? "enable_tp_ubwc_flag_hint=1" : "enable_tp_ubwc_flag_hint=0", 0);
    snprintf(g_ubwc_note, sizeof g_ubwc_note, "Turnip on an Adreno 740 (%s), system driver V@%04d: FD_DEV_FEATURES=%s (DM_VK_TU_UBWC_HINT)", m, v, getenv("FD_DEV_FEATURES"));
}
void vka_driver_notes(void) { if (g_ubwc_note[0]) { VLOG("%s", g_ubwc_note); g_ubwc_note[0] = 0; } }   // at device creation, once the log is open

static void *driver_open(void) {
    const char *drv = getenv("DM_VK_DRIVER");
    if (!drv || !*drv || !strcmp(drv, "system")) return NULL;
    set_asked(drv);
    char dir[1024], name[256];
    size_t l = strlen(drv);
    if (l > 3 && !strcmp(drv + l - 3, ".so")) {
        const char *sl = strrchr(drv, '/');
        if (!sl || (size_t)(sl - drv) + 2 > sizeof dir || strlen(sl + 1) >= sizeof name) { VRED("DM_VK_DRIVER=%s: not a full path: the system driver is used", drv); return NULL; }
        snprintf(dir, sizeof dir, "%.*s/", (int)(sl - drv), drv); snprintf(name, sizeof name, "%s", sl + 1);
    } else {
        snprintf(dir, sizeof dir, "%s%s", drv, drv[l - 1] == '/' ? "" : "/");
        if (!meta_library(drv, name, sizeof name)) { VRED("DM_VK_DRIVER=%s: no meta.json with a libraryName there: the system driver is used", drv); return NULL; }
    }
    if (!strncmp(dir, "/sdcard/", 8) || !strncmp(dir, "/storage/", 9))   // shared storage is mounted without exec: dlopen fails there (adrenotools' own note)
        VRED("DM_VK_DRIVER=%s is on shared storage, where libraries cannot be loaded: install the driver from the launcher (it goes into the app's private files)", drv);
    char hook[1024];
    const char *hd = getenv("DM_VK_HOOKDIR");
    if (hd && *hd) snprintf(hook, sizeof hook, "%s%s", hd, hd[strlen(hd) - 1] == '/' ? "" : "/");
    else {   // the folder libnxhost.so came from: inside the APK ("…/base.apk!/lib/arm64-v8a"), where the hook libraries are beside it; the linker searches zip paths too
        Dl_info di; const char *sl;
        if (!dladdr((void *)vka_driver_open, &di) || !di.dli_fname || !(sl = strrchr(di.dli_fname, '/'))) { VRED("DM_VK_DRIVER: cannot tell where libnxhost.so is: the system driver is used"); return NULL; }
        snprintf(hook, sizeof hook, "%.*s/", (int)(sl - di.dli_fname), di.dli_fname);
    }
    if (!strncmp(name, "vulkan.ad0", 10)) ubwc_hint();   // Turnip (Mesa's Adreno driver): before the driver reads FD_DEV_FEATURES at its first device
    void *at = dlopen("libnxadreno.so", RTLD_NOW | RTLD_LOCAL);
    open_libvulkan_fn open_vk = at ? (open_libvulkan_fn)dlsym(at, "adrenotools_open_libvulkan") : NULL;
    if (!open_vk) { VRED("DM_VK_DRIVER: libnxadreno.so not loaded (%s): the system driver is used", dlerror()); return NULL; }
    void *lib = open_vk(RTLD_NOW, ADRENOTOOLS_DRIVER_CUSTOM, NULL, hook, dir, name, NULL, NULL);
    if (!lib) { VRED("DM_VK_DRIVER: adrenotools could not load %s%s (hooks in %s; logcat tags adrenotools / hook_impl say why): the system driver is used", dir, name, hook); return NULL; }
    memcpy(g_tag, g_asked, sizeof g_tag);   // until vka_driver_check
    snprintf(g_so, sizeof g_so, "%s%s", dir, name); g_so_ok = !stat(g_so, &g_so_st);
    VLOG("custom GPU driver: %s%s (hooks in %s), pipeline cache vk_pipelines-%s" VKA_PCACHE_GEN ".bin", dir, name, hook, g_tag);
    return lib;
}

// A loader from adrenotools is no proof that the picked driver runs: the loader opens its driver later, by the time the first instance is made, and when Android cannot load
// the custom one then (a library built for a newer Android: "cannot locate symbol"), the hook hands out the phone's own driver and tells only logcat (hook_impl.cpp
// hook_android_dlopen_ext). A library the linker loaded stays mapped from its file, so the file is looked for in /proc/self/maps: by device and inode, or by its folder and
// file name, for a file system whose maps show another device than stat does. 1 = mapped, 0 = not, -1 = cannot tell (no readable maps)
static int driver_mapped(void) {
    FILE *f = fopen("/proc/self/maps", "re"); if (!f) return -1;
    const char *tail = strrchr(g_so, '/'); while (tail && tail > g_so && *--tail != '/') {}   // "/<folder>/<file>"
    static char line[2048]; int r = -1;
    while (r != 1 && fgets(line, sizeof line, f)) {
        unsigned maj, min; unsigned long long ino; int at = 0;
        if (sscanf(line, "%*s %*s %*s %x:%x %llu %n", &maj, &min, &ino, &at) != 3) continue;
        const char *p = tail && at ? strstr(line + at, tail) : NULL; char end = p ? p[strlen(tail)] : 0;   // the name ends there, or " (deleted)" follows it
        r = (g_so_ok && ino == g_so_st.st_ino && maj == major(g_so_st.st_dev) && min == minor(g_so_st.st_dev)) || (p && (!end || end == '\n' || end == ' '));
    }
    fclose(f); return r;
}
static int g_lost; static void driver_lost(void) { g_lost = g_tag[0] && !driver_mapped(); }
// Called once an instance has listed its devices: a picked driver that did not load gives its name up (vka_driver_tag), so everything named after the driver in use follows the
// phone's own. Decided once per process; said at each call, since the readiness check's comes before the game's log is open
void vka_driver_check(void) {
    static pthread_once_t once = PTHREAD_ONCE_INIT; static pthread_mutex_t mu = PTHREAD_MUTEX_INITIALIZER; static int said;
    pthread_once(&once, driver_lost);
    pthread_mutex_lock(&mu);
    if (g_lost) {
        g_tag[0] = 0;
        if (said++ < 4) VRED("DM_VK_DRIVER: %s did not load on this device (logcat tag hook_impl says why; often a driver built for a newer Android): the system driver is used", g_so);
    }
    pthread_mutex_unlock(&mu);
}
