# Live dynamic resolution adapters

The in-game **Dynamic resolution** slider (launcher: `Prefs.DRS`, `SidePanel`, `Native.drsSet`) calls
`nxhost_drs_set(min_pct, max_pct)`. On Android, `probe.c` first offers that call to the profile-driven
adapter registry in `engine/host/pn_drs.c`. If the running main build has a `drs_api` row, that
row's adapter owns the slider; otherwise the existing `drs_ctl` / Unreal paths run unchanged.

No shared code branches on a title ID or game name. The profile row names the **main build ID** and
either describes the game's controller with data (`kind state`) or names a C provider
(`PN_DRS_PROVIDER`). A contributor who finds a game's own dynamic-resolution interface only adds the
profile data or a provider source file; the launcher, slider, checks and logging are already there.

## 1. Profile row

`games/<title ID>/game.tsv`, one row per main build:

```
drs_api	<main build ID: 32 lowercase hex>	<kind>	<spec>	<short name>
```

- `state` is the built-in declarative adapter (below).
- Any other `<kind>` names a C provider registered with `PN_DRS_PROVIDER`.
- A game cannot have both `drs_api` and `drs_ctl`; `build.gradle drsApiOf` and `games/game.py`
  check that, the build ID format, unique builds and the allowed characters. The Android build turns
  the rows into column 57 of its profile table (`Profile.drsApis`) and passes
  `DM_DRS_API_ROWS=<build>,<kind>,<spec>,<name>;...` at start (`GameActivity.settingsEnv`).
- Having a `drs_api` row makes `drsOf` true, so the launcher offers Dynamic resolution and the
  in-game panel shows the slider automatically.

## 2. `kind state`: data-only controller descriptor

Use this when the game reads a float scale field every frame from a state object reachable through
one pointer slot in `main` (for example, a controller that clamps its own render size to
`display * scale`, then sizes its scene targets itself). The descriptor is:

```
state=@0x<slot>&fields=<field>|<field>...&check=@0x<off>:<word>[:<word>...]&patch=@0x<off>:<from>:<to>[|...]
```

- `state=@0x<slot>`: `main`-relative 8-aligned slot holding a pointer to the state object (`u64`).
  The host re-reads the pointer on each apply.
- `fields`: written in listed order; each field is state-relative and at most eight fields, exactly
  one `f32` scale field:
  - `@0x<off>:u8:0x<value>`, `@0x<off>:u16:0x<value>`, `@0x<off>:u32:0x<value>`: constants
    (for example enable/override flags).
  - `@0x<off>:f32`: the scale field: the slider's lower bound (`30`..`80`) is written as a factor
    `0.30`..`0.80`; Off/`100` writes `1.0`.
  - `@0x<off>:f32:pct`: same, written as `30`..`80` / `100` instead of a factor.
- `check=@0x<off>:<8 hex word>[:...]` (optional): words in `main` that must match before anything is
  written; a mismatch leaves the game untouched and logs a `[RED]` line. Separate words are read at
  `off`, `off+4`, ...; at most eight, 4-aligned.
- `patch=@0x<off>:<from 8 hex>:<to 8 hex>[|...]` (optional): 32-bit code words to change once before
  guest threads start (for example removing a controller's native floor clamp). Every `check` and
  every patch's current word is validated first; the whole patch is refused on a mismatch or an
  `mprotect` failure. A word already equal to `to` is accepted. At most four words.
- Tokens are joined by `&`; entries inside `fields`, `check` words and `patch` are joined by `:` as
  shown (`fields` and `patch` entries by `|`). The spec uses no commas, semicolons or spaces.

Example (the shape of a Scimitar-style controller; substitute your own verified offsets):

```
drs_api	0123456789abcdef0123456789abcdef	state	state=@0x590eae8&fields=@0x14:u8:0x1|@0x18:f32|@0x16:u8:0x1&check=@0x912330:d0025368:f944e908:f9400108:39405109&patch=@0x912418:710e111f:7100011f|@0x91241c:52807089:52800009	Scimitar native scale
```

`pn_drs.c` starts a small worker for a `state` row. It waits (100 ms polls) for the state
pointer to become valid, writes the descriptor's fields, and only writes again when the slider
changes. It never writes the game's render-target width/height or presentation textures itself, so
the game's render thread stays in charge of its scene size (no tearing from resizing a target under
a draw). `DM_DRS=<min>,<max>` at start sets the initial request; unset leaves the game's own size
until the player moves the slider.

## 3. A C provider (`PN_DRS_PROVIDER`)

Use a provider when the interface needs more than one pointer, a calculation, a worker thread, or
engine-specific state. Add one source file under `engine/host/` (it is picked up by the host build
glob) and register a static provider:

```c
#include "pn_drs.h"

static int mygame_install(module_t *main, const char *spec) {
    (void)spec;
    // main->build_id already matched the profile row. Validate every instruction/pointer you
    // depend on here; return 0 (leaving the game untouched) if anything does not match.
    return 1;
}

static void mygame_apply(int min_pct, int max_pct) {
    // Thread-safe: called from the launcher's UI thread when the slider moves (and at start
    // from DM_DRS). 0,0 = the game's own range; otherwise 10 <= min <= max <= 100.
    // Write only the game's own controller state. Leave its render-thread sizing in charge.
}

static const pn_drs_provider_t mygame = {"mygame", mygame_install, mygame_apply};
PN_DRS_PROVIDER(mygame);
```

Then the profile row is:

```
drs_api	<main build ID>	mygame	<any provider-specific spec with no comma/semicolon>	MyGame live DRS
```

`PN_DRS_PROVIDER` runs a constructor that calls `pn_drs_provider_register` when `libnxhost` loads,
so no central list in `probe.c` changes. Only a profile row naming `kind mygame` calls
`mygame_install`; a provider cannot activate itself without profile data.

## 4. Finding and verifying an interface

1. Find the game's own dynamic-resolution code/state: the place that computes the scene target size
   from a display size and a scale/level, or the controller function that updates it. Identify the
   state object pointer slot in `main` and the float scale (and enable/override flags) offsets.
2. Prefer a state descriptor: record the slot and fields in a `drs_api` row. If the game's own
   controller clamps the scale (a native floor) and you must relax it, add exact instruction checks
   and patches; never patch without `check` words.
3. Start the game with `DM_DRS=40,100` (or move the in-game slider) and check the log:
   `dynamic resolution: <name>: 40% of the display (native controller state)` and the status bar /
   rendered frame. A mismatch logs a `[RED]` line and leaves the game's own controller running.
4. If there are no useful state fields, write a provider in `engine/host/pn_drs_<game>.c` and submit it
   with the profile row; keep game-specific addresses out of `pn_drs.c` and `probe.c`.

## 5. Files

- Engine: `engine/host/pn_drs_api_rows.h` (strict parser), `engine/host/pn_drs.h` /
  `pn_drs.c` (registry, state adapter, patch validation), `probe.c` (`nxhost_drs_set` dispatch
  and `probe_install`), `engine/host/tests/t_drs_api.c` (parser, state writes, provider dispatch).
- Launcher/profile: `app/build.gradle` (`drsOf`, `drsApiOf`, column 57), `Profile.java`
  (`drsApis`), `GameActivity.java` (`DM_DRS_API_ROWS`), `PnkStore.java` / `Kits.java` (column 57 is a
  code-address-bearing kit write column; only verified Tier 0/1 kits may change it), `games/game.py`
  (validation), `games/README.md`, `peanuts-docs/reference/env_switches.tsv`.
