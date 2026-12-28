// Live steering of a game's own dynamic-resolution controller (the launcher's Dynamic resolution slider).
//
// A profile row `drs_api <main build> <kind> <spec> <name>` (DM_DRS_API_ROWS) selects an adapter for one
// main build. Two kinds are built in:
//   state   a native controller whose float scale field sits at <state> -> fields: the declarative
//           adapter in pn_drs_api_rows.h; no C code is needed when the game reads a scale field every frame.
//   <name>  a C provider registered with PN_DRS_PROVIDER below, for interfaces that need their own
//           reads/writes (multiple pointers, a mode-dependent calculation, a worker thread, ...).
//
// A provider's install() runs once from probe_install(), before guest threads start, only after its
// profile row's main build ID matched. It must check any code/data it depends on and return 1 only
// when it has taken responsibility. apply() runs from nxhost_drs_set() when the slider moves (and at
// start from DM_DRS); it must be thread-safe, write only the game's own state, and leave the game's
// render thread in charge of its render-target width and height. min_pct/max_pct are 0,0 (the game's
// own range) or 10 <= min_pct <= max_pct <= 100.
#ifndef PN_DRS_H
#define PN_DRS_H
#include "dm.h"

typedef struct pn_drs_provider {
    const char *name;   // the profile row's kind (lowercase, no spaces)
    int  (*install)(module_t *main, const char *spec);   // 1 = handles this main, 0 = refused
    void (*apply)(int min_pct, int max_pct);
} pn_drs_provider_t;

int pn_drs_provider_register(const pn_drs_provider_t *provider);

/** Register a static provider before probe_install (constructors run when libnxhost is loaded). */
#define PN_DRS_PROVIDER(p) \
    static void __attribute__((constructor)) pn_drs_provider_##p##_ctor(void) { pn_drs_provider_register(&(p)); }

/** Match this main's drs_api row and install its adapter. Returns 1 when installed (apply owns nxhost_drs_set). */
int pn_drs_install(module_t *main);
/** Apply a slider range through the installed adapter. Returns 1 when an adapter handled it, 0 when none is installed. */
int pn_drs_set(int min_pct, int max_pct);
int pn_drs_active(void);
#endif
