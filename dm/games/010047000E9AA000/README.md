<!-- PEANUTS: new profile (not in Banana Native), added 2026-12-03 -->
# AO Tennis 2 (`010047000E9AA000`)

Update v458752 (display version 1.7.0), SDK 8.3.0. Big Ant Studios' own engine on **NVN**, with Wwise audio: the engine of [Tiebreak](../010008301AA96000/README.md), five years older. The ExeFS holds `main` and `sdk`. The update carries the whole RomFS, so the `.nup` has one package (`update/458752`) and no `base/` folder.

## Status

Started from the NSP script's provisional profile (survey on the Mac, which stops at the Metal check: the memory keys are the survey's guess, the same as Tiebreak's).

- **Plays on Android** (AYN Thor, Adreno 740, 16 GB, Android 13, Turnip 27.0.0-R2; 2026-12-03): the menus (Play Now › Select Players) and a match on Melbourne's centre court with points scored, 59.1 fps at the game's own interval 1, no crash and no new `[RED]` line in about 5 minutes. Build ID from the log: `PN_BUILD_ID=01EB7A6DE827BFD9D12CC4E5DFCCA722…`.
- **Open: on Qualcomm's system driver (Vulkan 1.3.128) the crowd turns blue and its graphics look broken**; Turnip draws it right. The run itself held for about 5 minutes into a match, no crash, 51–55 fps (GPU about 37 ms a frame in the match, against Turnip's 59 fps). One red line, on this driver only, about 7 s into the boot: `[RED] vk: graphics pipeline (vertex 9b96d65862361aa4 fragment b162fe1b5c97951d, 1 colour targets, topology 3): -13; its draws are skipped` (Turnip makes the same pipeline). Whether that pipeline is the crowd's is not known yet.
- **Resolved: no shader for three compute programs.** The first run drew black with `[RED] vk: shader … (program stage 0) is not in the shader library` for three keys: compute shaders the split had left out (headerless compute code, below).
- **Resolved: a black picture with the frame loop at 59 fps, sound and about 500 draws a frame.** The game draws each frame through a new texture object over a window texture's storage and finalizes it after presenting; the window textures themselves never had an image, and the present looked them up by serial only. → [The window texture drawn through another texture object](../../../docs/reference/rendering.md#the-window-texture-drawn-through-another-texture-object-android)
- **Open, not a cause of anything seen:** about 6,000 write-protection faults a frame (`packaged textures: … write-protection faults`), and `[RED] NVN unimplemented function called: nvnDeviceRegisterFastClearColorui` once at boot.
- The match draws right without `dual_want.tsv` (Tiebreak's white wash-out does not happen here).
- Not done yet: the crowd on the system driver (above), the first-launch shader seed, the companion (none in the catalog), NSP direct, a 10-minute run, the release list.

## Found on this game

- [The window texture drawn through another texture object (Android)](../../../docs/reference/rendering.md#the-window-texture-drawn-through-another-texture-object-android)

## Files and shaders

- **Chunk chains**, as on Tiebreak: the RomFS is 25,905 files under `data/<2 hex>/<14 hex>`, no extensions; 16,090 of them are chains of length-prefixed zstd chunks, read by `shader_split.py` `chained` with no change. 8,299 are RIFF audio.
- **One shader blob.** `data/e4/5e4095ee55f1e2` (23.0 MB decoded) holds 2,146 NVN control sections: 1,993 graphics, then 153 compute. `bigant_shaders` pairs the graphics ones as on Tiebreak (code areas in their controls' order).
- **Headerless compute code.** The 153 compute code areas fill the end of the blob (from `0x15678d4`) and start straight with Maxwell code, with no `79563412` code header (Tiebreak's have it), so the header search missed them: `1993 of its 2146 control sections paired`. The blob's records still name each one; `bigant_shaders` now looks up, for the controls left unpaired only, a record whose code area lies after the last headered one and starts with a scheduling word. All 153 pair with exactly one code area and pass `check`; Tiebreak's blob, whose controls all pair, reads as before.
- Split result: `shaders: 2146 (compute 153, pixel 1815, vertex 178)`, about 1 minute on the Mac from the dump. No vertex–pixel pair table, so `shader_pairs.tsv` is empty. `shader_files.tsv` (from `DM_SPLIT_FILES`) names the one blob for the targeted split.
