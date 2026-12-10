// Mod libraries (hle_mod.c, dm_mod.h) against the CTGP mod library built for this machine (DM_MOD_LIBS=<its path>, the Makefile builds it from dm/mods/ctgp):
// a run whose modules name none of its gates (any other game) opens nothing and every hook gives the host's own answer; a run that names a gate no library
// lists opens nothing either; a run that names its gates opens it once, its gates registered by name and number (a gate a part of the host serves stays the
// host's) and its hooks then answer. The table's layout: the fields of the first ABI 1 libraries keep their offsets, the later ones follow them; through them a
// library reads main's build and the frame, sets the renderer's vertex hook (one library's only) and asks for a draw's viewport.
#include "../dm_mod.h"
#include <assert.h>
#include <dlfcn.h>
#include <stdio.h>
#include <stdlib.h>
#include <stddef.h>
#include <string.h>
#include <unistd.h>

enum { OBS_UE_REGION = 26, OBS_SEAD_RATE = 27, OBS_MAX = 38 };   // dm.h's (which brings the platform's headers)
int gate_obs_max(void) { return OBS_MAX; }
uint8_t *dm_module_base(const char *name, uint64_t *size) { (void)name; if (size) *size = 0; return NULL; }
static int present[OBS_MAX]; static void (*attached[OBS_MAX])(uint64_t *, int);
int gate_obs_present(int id) { return id > 0 && id < OBS_MAX && present[id]; }
int gate_obs_attached(int id) { return id > 0 && id < OBS_MAX && attached[id]; }
void gate_obs_set(int id, void (*fn)(uint64_t *, int)) { assert(id > 0 && id < OBS_MAX); attached[id] = fn; }
uint64_t dm_guest_x18(void) { return 0; }
void dm_pad_raw(uint32_t *npad, uint64_t *buttons, int32_t axes[4]) { (void)npad; (void)axes; if (buttons) *buttons = 0; }
int dm_aoc_usable(int index) { (void)index; return 0; }
static const char *t_build = "";
const char *dm_main_build_id(void) { return t_build; }   // hle.c
static int t_frames;
uint64_t vka_frame(void) { t_frames++; return 7; }   // the renderer's (dm/gfx/vk_android)
dm_mod_vertex_hook_t vka_vertex_hook;
static dm_mod_vp_adjust_t t_vp; static int t_vp_calls;
dm_mod_vp_adjust_t *vka_vp_adjust_get(void) { t_vp_calls++; return &t_vp; }
static void one_hook(uint64_t vs, uint64_t vb, uint32_t stride, uint64_t ib, int itype, int32_t bv, int32_t first, int32_t count, float vpw, float vph) {
    (void)vs; (void)vb; (void)stride; (void)ib; (void)itype; (void)bv; (void)first; (void)count; (void)vpw; (void)vph;
}
static void other_hook(uint64_t vs, uint64_t vb, uint32_t stride, uint64_t ib, int itype, int32_t bv, int32_t first, int32_t count, float vpw, float vph) {
    (void)vs; (void)vb; (void)stride; (void)ib; (void)itype; (void)bv; (void)first; (void)count; (void)vpw; (void)vph;
}
static void builtin(uint64_t *regs, int param) { (void)regs; (void)param; }
#include "../hle_mod.c"   // (its table, g_host, is read below)

static int is_open(const char *path) { void *h = dlopen(path, RTLD_NOW | RTLD_NOLOAD); if (h) dlclose(h); return h != NULL; }
static void host_answers(const char *dir) {   // the host's own answers: nothing redirected, nothing hidden, nothing written into a save
    assert(!dm_mod_rom_redirect("UI/EUen/message.sarc") && !dm_mod_rom_redirect("/Audio/Resource/Stream/pBGM_WU_OCEAN_N.bfstm"));
    assert(!dm_mod_save_hidden("peanuts_extra_cups.bin") && !dm_mod_save_hidden("sg109.dat") && !dm_mod_save_hidden("userdata.dat"));
    dm_mod_save_commit_extra("UserSave", dir);
    char p[700]; snprintf(p, sizeof p, "%s/peanuts_extra_cups.bin", dir); assert(access(p, F_OK) != 0);
}

// The layout of the table: the fields the first ABI 1 libraries (CTGP) were built with keep their offsets; the ones appended after them follow in order
_Static_assert(offsetof(dm_mod_host_t, abi) == 0 && offsetof(dm_mod_host_t, size) == 4 && offsetof(dm_mod_host_t, log) == 8, "table moved");
_Static_assert(offsetof(dm_mod_host_t, module_base) == 8 + 1 * sizeof(void *) && offsetof(dm_mod_host_t, guest_x18) == 8 + 2 * sizeof(void *), "table moved");
_Static_assert(offsetof(dm_mod_host_t, pad_raw) == 8 + 3 * sizeof(void *) && offsetof(dm_mod_host_t, aoc_usable) == 8 + 4 * sizeof(void *), "table moved");
_Static_assert(offsetof(dm_mod_host_t, gate) == 8 + 5 * sizeof(void *) && offsetof(dm_mod_host_t, hooks) == 8 + 6 * sizeof(void *), "table moved");
_Static_assert(offsetof(dm_mod_host_t, main_build) == 8 + 7 * sizeof(void *) && offsetof(dm_mod_host_t, frame) == 8 + 8 * sizeof(void *), "appended out of order");
_Static_assert(offsetof(dm_mod_host_t, vertex_hook) == 8 + 9 * sizeof(void *) && offsetof(dm_mod_host_t, vp_adjust) == 8 + 10 * sizeof(void *), "appended out of order");
_Static_assert(sizeof(dm_mod_host_t) == 8 + 11 * sizeof(void *) && DM_MOD_ABI == 1, "the table grows at its end, its ABI stays");
_Static_assert(sizeof(dm_mod_vp_adjust_t) == 20 && offsetof(dm_mod_vp_adjust_t, fx) == 4 && offsetof(dm_mod_vp_adjust_t, ky) == 16, "the viewport request moved");

int main(void) {
    const char *lib = getenv("DM_MOD_LIBS");
    assert(lib && *lib);
    char dir[512]; snprintf(dir, sizeof dir, "%s/t_mod.XXXXXX", getenv("TMPDIR") ? getenv("TMPDIR") : "/tmp"); assert(mkdtemp(dir));
    // another game: its modules name none of the library's gates (a gate a part of the host serves is no reason either)
    present[OBS_SEAD_RATE] = 1; attached[OBS_SEAD_RATE] = builtin;
    dm_mod_load(); assert(!is_open(lib) && !vka_vertex_hook); host_answers(dir);
    // a gate nothing serves that the library does not list: still nothing opened
    present[OBS_UE_REGION] = 1;
    dm_mod_load(); assert(!is_open(lib) && !attached[35] && !attached[36]); host_answers(dir);
    present[OBS_UE_REGION] = 0;
    // the library's two gates (35 and 36, peanuts/obs-gates.tsv), the first already served by a part of the host: that one stays the host's
    present[35] = present[36] = 1; attached[35] = builtin;
    dm_mod_load();
    assert(is_open(lib) && attached[35] == builtin && attached[36] && attached[36] != builtin && !vka_vertex_hook);
    assert(dm_mod_save_hidden("peanuts_extra_cups.bin") && !dm_mod_save_hidden("userdata.dat"));   // its hooks answer now
    assert(!dm_mod_rom_redirect("UI/EUen/message.sarc"));   // no extra track raced: the path as asked
    dm_mod_save_commit_extra("UserSave", dir);   // no cups table: nothing of its own to write
    char p[700]; snprintf(p, sizeof p, "%s/peanuts_extra_cups.bin", dir); assert(access(p, F_OK) != 0);
    // its init refuses a host table of another ABI
    void *h = dlopen(lib, RTLD_NOW | RTLD_NOLOAD); assert(h);
    dm_mod_init_t init = (dm_mod_init_t)dlsym(h, DM_MOD_INIT); const int *gates = dlsym(h, DM_MOD_GATES);
    assert(init && gates && gates[0] == 35 && gates[1] == 36 && !gates[2]);
    dm_mod_host_t other = {.abi = DM_MOD_ABI + 1, .size = sizeof other}; assert(init(&other) < 0);
    dlclose(h);
    // the table's appended fields are the host's own; one library's vertex hook: another is refused, the same one taken again
    assert(g_host.size == sizeof(dm_mod_host_t) && g_host.main_build == dm_main_build_id && g_host.frame == vka_frame && g_host.vp_adjust == vka_vp_adjust_get);
    assert(t_build && t_frames == 0 && t_vp_calls == 0 && !t_vp.on && g_host.main_build() == t_build && g_host.frame() == 7 && g_host.vp_adjust() == &t_vp);
    dm_mod_vertex_hook_t mine = one_hook;
    assert(g_host.vertex_hook(mine) == 0 && vka_vertex_hook == mine);
    assert(g_host.vertex_hook(other_hook) < 0 && vka_vertex_hook == mine && g_host.vertex_hook(NULL) < 0 && g_host.vertex_hook(mine) == 0 && vka_vertex_hook == mine);
    rmdir(dir);
    puts("t_mod: ok");
    return 0;
}
