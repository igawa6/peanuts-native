<!-- PEANUTS: new profile (not in Banana Native), added 2026-12-03 -->
# AO Tennis 2 (`010047000E9AA000`)

Update v458752 (display version 1.7.0), SDK 8.3.0. Big Ant Studios' own engine on **NVN**, with Wwise audio: the engine of [Tiebreak](../010008301AA96000/README.md), five years older. The ExeFS holds `main` and `sdk`. The update carries the whole RomFS, so the `.nup` has one package (`update/458752`) and no `base/` folder.

## Status

Started from the NSP script's provisional profile (survey on the Mac, which stops at the Metal check: the memory keys are the survey's guess, the same as Tiebreak's).

- **Plays on Android** (AYN Thor, Adreno 740, 16 GB, Android 13, Turnip 27.0.0-R2; 2026-12-03): the menus (Play Now › Select Players) and a match on Melbourne's centre court with points scored, 59.1 fps at the game's own interval 1, no crash and no new `[RED]` line in about 5 minutes. Build ID from the log: `PN_BUILD_ID=01EB7A6DE827BFD9D12CC4E5DFCCA722…`.
- **Resolved: `[RED] vk: graphics pipeline (vertex 9b96d65862361aa4 fragment b162fe1b5c97951d, 1 colour targets, topology 3): -13; its draws are skipped`** on Qualcomm's system driver (Vulkan 1.3.128) only: the pixel shader reads location 6, which the vertex shader does not write. → [Single-stage programs paired with a cover](../../../docs/reference/shaders.md#single-stage-programs-paired-with-a-cover). With the fix (2026-12-03, AYN Thor): System driver 151 graphics pipelines, 0 failed, 59 fps in a match; Turnip 27.0.0-R2 no new `[RED]` line. That pipeline is not the crowd's (skipping `b162fe1b5c97951d` leaves the crowd as it is).
- **All modes on Turnip 27.0.0-R2** (2026-12-03, with the cover fix): about 12.5 minutes (44,700 frames) through every mode on the menu, 340 pipelines, 0 failed, no shader missing from the library, no new `[RED]` line, no stall over 3 s.
- **Open: one hang in the cutscene before a match** (Turnip, about 5.5 minutes in, frame 19,557): the picture stopped while sound went on; the game's main thread kept running (about 40 % CPU), no crash and no `[RED]` line. It did not happen again in the next run through the same cutscene and every mode, with `DM_HITCH_DUMP=3000:30` set to log the guest threads if it does. Cause unknown.
- **Open: the crowd in replays (close cameras).** On Qualcomm's system driver many spectators are blue cards and white silhouettes; on Turnip some are plain white silhouettes. During play (far camera) it looks right on both. The white silhouettes are there on Turnip without the cover fix too (A/B, 2026-12-03), so they are older. No `[RED]` line, no failed pipeline, and no pipeline uses alpha to coverage or an alpha test. Not found yet: the crowd's shaders (a bisect over a moving 5-second replay was too noisy, and a paused replay shows a stored picture).
- **Resolved: no shader for three compute programs.** The first run drew black with `[RED] vk: shader … (program stage 0) is not in the shader library` for three keys: compute shaders the split had left out (headerless compute code, below).
- **Resolved: a black picture with the frame loop at 59 fps, sound and about 500 draws a frame.** The game draws each frame through a new texture object over a window texture's storage and finalizes it after presenting; the window textures themselves never had an image, and the present looked them up by serial only. → [The window texture drawn through another texture object](../../../docs/reference/rendering.md#the-window-texture-drawn-through-another-texture-object-android)
- **Open, not a cause of anything seen:** about 6,000 write-protection faults a frame (`packaged textures: … write-protection faults`), and `[RED] NVN unimplemented function called: nvnDeviceRegisterFastClearColorui` once at boot.
- The match draws right without `dual_want.tsv` (Tiebreak's white wash-out does not happen here).
- Not done yet: the crowd in replays (above), the first-launch shader seed, the companion (none in the catalog), NSP direct, the release list.

## Found on this game

- [Single-stage programs paired with a cover](../../../docs/reference/shaders.md#single-stage-programs-paired-with-a-cover) (Big Ant's blob)
- [The window texture drawn through another texture object (Android)](../../../docs/reference/rendering.md#the-window-texture-drawn-through-another-texture-object-android)

## Files and shaders

- **Chunk chains**, as on Tiebreak: the RomFS is 25,905 files under `data/<2 hex>/<14 hex>`, no extensions; 16,090 of them are chains of length-prefixed zstd chunks, read by `shader_split.py` `chained` with no change. 8,299 are RIFF audio.
- **One shader blob.** `data/e4/5e4095ee55f1e2` (23.0 MB decoded) holds 2,146 NVN control sections: 1,993 graphics, then 153 compute. `bigant_shaders` pairs the graphics ones as on Tiebreak (code areas in their controls' order).
- **Headerless compute code.** The 153 compute code areas fill the end of the blob (from `0x15678d4`) and start straight with Maxwell code, with no `79563412` code header (Tiebreak's have it), so the header search missed them: `1993 of its 2146 control sections paired`. The blob's records still name each one; `bigant_shaders` now looks up, for the controls left unpaired only, a record whose code area lies after the last headered one and starts with a scheduling word. All 153 pair with exactly one code area and pass `check`; Tiebreak's blob, whose controls all pair, reads as before.
- Split result: `shaders: 2146 (compute 153, pixel 1815, vertex 178)`, about 1 minute on the Mac from the dump. No vertex–pixel pair table, so every vertex shader is paired with a cover of one pixel shader (`0dc5b886ee998aa6`, 178 rows in `shader_pairs.tsv`). `shader_files.tsv` (from `DM_SPLIT_FILES`) names the one blob for the targeted split.
