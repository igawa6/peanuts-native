# Peanuts Native — Linux Port Parity Checklist

What exists in the **Android** (or **Mac**) host but is still **missing / partial on Linux** (arm64 glibc/Wayland, Odin 3). Scope: runtime parity only.

Status key: ❌ missing · ⚠️ partial/degraded · 📝 polish/diagnostic
Ratings: **Worth** = player impact /10 · **Ease** = how easy /10 (higher = easier).
**Items are listed in the order to tackle them.**

## Phase 1 — motion (one subsystem, biggest wins)
- [x] **1. Controller six-axis motion** — ❌ · Worth 8 · Ease 7 · *Input.* `nxhost_input_motion` (`pad_motion_feed`→`dm_motion_set`) sits inside the `PLAT_ANDROID` block; controller gyro/accel is dropped. SDL exposes `SDL_GameControllerGetSensorData`, so wiring is small — do this first and stand up the `dm_motion_set` path. `dm/host/android/input_android.c:410-425`
  - ⚠️ **Follow-up — controller layout detection is name-string hacky:** `SDL_GameControllerGetType()` returns a non-Nintendo type for a physical Switch Pro Controller when InputPlumber presents it as an Xbox target. Current workaround: name-substring fallback (`"Nintendo"`, `"Switch Pro"`, `"Joy-Con"`) in `ctrl_added` (`linux/host/dmhost_main.c`). Proper fix is either (a) configure InputPlumber to use a Nintendo/DualSense target so SDL sees the real type, or (b) query InputPlumber's D-Bus API for the physical device identity rather than trusting SDL's view.
- [x] **2. Shake gesture (`DM_BTN_SHAKE`)** — ✅ · *Input.* Android detects shakes on its ASensorManager phone-IMU thread. On Linux, gyro aiming is already delivered by item 1 (controller-sensor path covers the Odin's built-in IMU in DualShock mode and any external gyro pad). Added shake detection (`nxin_shake_feed`) inside `nxhost_input_motion` gated `#if !PLAT_ANDROID`, so the accel that arrives via `SDL_CONTROLLERSENSORUPDATE` also drives `DM_BTN_SHAKE`. A standalone iio IMU reader is not needed: the Odin's IMU is ADSP-backed with no iio node. `dm/host/android/input_android.c`

## Phase 2 — unblock games & pacing
- [x] **3. Software keyboard applet** — ✅ · *Applet.* `front_text_input` now forwards to the shared dispatcher `android_text_input` (reusing the input-hold + `nxhost_text_input_callback` machinery, same as Android). The launcher registers an SDL callback that marshals the request to the main thread and runs `SDL_StartTextInput` + `SDL_TEXTINPUT` — this pops the **Steam on-screen keyboard** under Steam and accepts a physical keyboard otherwise (Enter confirms once `min_chars` met, Esc cancels, Backspace deletes). `dm/host/plat/front_linux.c`, `linux/host/dmhost_main.c`. Backup OSK for no-Steam/no-keyboard sessions tracked as item 11.
- [x] **4. Frame rate cap + generic sleep-limiter** — ✅ · *Pacing.*
  - **Finding:** `dm_fps_lock_tick` (the engine-write cap, `DM_FPS_TARGET`) was never `PLAT_ANDROID`-gated — it already ran on Linux from day one. The cap writes the game's own frame limiter at correct speed; it covers BotW/TotK/Octopath/NieR/UE/Frostbite and other known engines.
  - **Added:** `fps_limit_wait` / `fps_limit_start` now also run on Linux (`PLAT_LINUX` guard relaxation, `hle_fpslock.c:638,715`), enabling `DM_FPS_LIMIT` as an env-only generic sleep-limiter for games without a known engine row. ⚠️ Causes slow motion on frame-counting games — not advertised as a default, power-user env only.
  - **Intentionally Android-only:** the sead GPU-clock-trap (patience/retry) `sead_ctl_tune`, the interval pin `sead_pin`, `sead_rate` decoupling, `dm_fps_hold60`, and `nxhost_fps_decoupled`. These are phone GPU-governor workarounds that do not apply on the Odin 3.
  - `dm/host/hle_fpslock.c:638,715`; docs: `linux/README.md` Frame rate section, `docs/guides/linux-getting-started.md`.

## Phase 3 — robustness & correctness
- [ ] **5. Module arena reservation** — ⚠️ · Worth 6 · Ease 5 · *Loader.* `arena_reserve` keeps inter-module branches within 128 MB; Android-only, so large multi-module games may branch out of range. Port the mmap reservation. `dm/host/loader.c:1196`
- [ ] **6. AVC B-frame reorder queue + SPS reorder-depth** — ⚠️ · Worth 5 · Ease 5 · *Movie.* Mac's `hle_movie_avc.c` sorts decoded frames into presentation order; the Linux openh264 path has no reorder queue — risk of out-of-order frames on High/Main-profile movies (Odyssey cutscenes). `linux/host/movie_avc_linux.c` vs `dm/host/hle_movie_avc.c:48-81,196`
- [ ] **7. Dynamic resolution (DRS) override** — ❌ · Worth 5 · Ease 5 · *Graphics.* Entire DRS path is `PLAT_ANDROID`; `drs_install` never called on Linux, though the `uc_sreg` helper has a real `__linux__` impl so plumbing is partly there. `dm/host/probe.c:582-620,715`

## Phase 4 — remaining input & applets
- [ ] **8. Touch input (raw) → `nxhost_input_touch`** — ❌ · Worth 5 · Ease 4 · *Input.* Host side is present and pure-C; the SDL launcher never calls it. Wire raw SDL touch first (on-screen control *rendering* is a later, harder follow-up). `dm/host/android/input_android.h:30-42`, `linux/host/dmhost_main.c`
- [ ] **9. User selector applet** — ❌ · Worth 4 · Ease 6 · *Applet.* `front_user_select` returns -2 (host picks preselected — usually fine). A minimal picker or persistent auto-answer. `dm/host/plat/front_linux.c:24`
- [ ] **10. Controller join / support screen** — ❌ · Worth 3 · Ease 5 · *Applet.* `front_controller_support` returns -2 (answers immediately); mostly invisible with a single pad. `dm/host/plat/front_linux.c:26`
- [ ] **11. Backup on-screen keyboard (no Steam / no hardware keyboard)** — ❌ · Worth 5 · Ease 3 · *Applet.* Follows item 3: that covers Steam's OSK (`SDL_StartTextInput`) and physical keyboards. When neither is present (bare Wayland session, controller-only), nothing visible appears. Add an SDL-rendered, gamepad-navigable key grid in the launcher that feeds the same `text_req` buffer as item 3. Harder: needs glyph rendering + D-pad focus nav. Gate behind detection or `DM_OSK=1`. `linux/host/dmhost_main.c`

## Phase 5 — dev experience
- [x] **12. Write the missing Linux docs** — ⚠️ · *Docs.* `linux/README.md` (build guide) and `linux/PORTING.md` (Stage 1/2/3 bring-up) are done. `linux/TESTING.md` (device test loop, log sharing) and `linux/FRONTENDS.md` (Wayland/X11/gamescope notes) are still missing.
- [ ] **13. Crash tombstone / debuggerd chaining** — ⚠️ · Worth 3 · Ease 4 · *Robustness.* Android re-raises into debuggerd for a symbolized backtrace; Linux just `_exit(128+sig)` (the `/proc/self/maps` dump + PAC-aware SIGILL handling ARE present). Linux core dumps are an alternative. `dm/host/crash.c:141,273,311`
- [ ] **14. Code cheats (writable guest alias)** — ⚠️ · Worth 3 · Ease 2 · *Cheats.* `plat_mem_alias` is stubbed to NULL, so only data-write cheats work. Needs memfd-backed module mapping — a real rework; schedule late. `dm/host/plat/plat_linux.c:94`; consumer `dm/host/hle_cheats.c:176,1810`

## Phase 6 — low-value polish (batch together)
- [ ] **15. Packer artifact labels** — 📝 · Worth 2 · Ease 7. `pack_android.py --target linux` works but outputs are named `<module>.android.key`, key string embeds `target=android`, default dir `android-pack`. Cosmetic rename. `scripts/pack_android.py:231,239,1270`
- [ ] **16. Progress / loading screen** — 📝 · Worth 2 · Ease 6. `front_progress` logs `[RED] no progress screen on Linux yet` (also absent on Android). `dm/host/plat/front_linux.c:17`
- [ ] **17. Host-side output resampler (`nx_rs`)** — 📝 · Worth 2 · Ease 6. PipeWire requests fixed 48 kHz and never instantiates `nx_rs`; low risk (PipeWire resamples server-side). `dm/host/hle_audio.c:537` vs `:342,382,386`
- [ ] **18. Audio device disconnect / route-change reopen** — 📝 · Worth 2 · Ease 5. PipeWire `pw_on_state_changed` only logs (it migrates streams itself). `dm/host/hle_audio.c:473-477` vs `:414,427`
- [ ] **19. `nxhost_codecs_log`** — 📝 · Worth 1 · Ease 8. Empty on Linux; bring-up diagnostic only. `dm/host/android/input_android.c:638-651`

---

## Already at parity (reference — no action)
Core `plat.h` layer (72 fns in `plat_linux.c`), gamepad + rumble/haptics, lifecycle/suspend/focus, AVC (openh264), AAC (libavcodec), AV1 (dav1d), VP8/VP9 (libvpx), Vorbis/Opus, PipeWire audio out incl. 6→2 downmix & multi-output, atomic save-swap + crash recovery, xattrs, SHA-256, thread suspend/regs, NSO rewriter `--target linux` (`patch_nso.py:56,280`).

## Out of scope / won't-port
- Android Kotlin launcher UI (game library, settings, saves/users mgmt, HUD overlay, mods/mii, driver fetch & blocklist).
- Custom Turnip/Vulkan driver loading (`DM_VK_DRIVER` + adrenotools) — Armada OS selects GPU drivers at the OS level, so the host-side loader is redundant.
- Mac-only: iCloud save sync, cheat safe-mode, Metal layer, screen-refresh matching / VRR.
- Android Bionic-specific workarounds Linux doesn't need (per-thread PAC key rewrites `fiber_pac_apply`/`pac_patch_text`).
