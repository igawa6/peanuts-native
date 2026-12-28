# NARUTO SHIPPUDEN: Ultimate Ninja STORM TRILOGY (`0100EC800800C000`)
<!-- games table row: sdk=4.4.0 | engine=CyberConnect2 NUCC, CRIWARE -->

Base game 1.0.0 (`v0`), SDK 4.4.0. CyberConnect2's NUCC engine on NVN with CRIWARE / Sofdec2 video. Single program containing the trilogy launcher plus Ultimate Ninja STORM 1, Ultimate Ninja STORM 2, and Ultimate Ninja STORM 3 Full Burst. Modules `main` and `sdk`.

## Status

Tier A evidence supports the profile; Tier B is not claimed. Two 30m48s endurance runs were made on 2026-12-19 at stacked commit `af24add53` (build stamp `af24add537fa`, shader chain `077302b21a05`, profile `0100EC800800C000`) and remain historical evidence at that commit. Short Storm 1 checks at `af24add53`, `4c5f0d7e4b89`, and stacked `aee66578765c` (PR 1 `90c7a65d0`) were smoke-only and are not benchmark-grade; their device results are historical on those exact heads. The current stacked head has host checks only and still needs a short Storm 1 check on both drivers.

- **Turnip `27.0.0-R2` (Mesa 27.0.0-devel, `git-2648b2059f`, Vulkan 1.4.367):**
  - Historical 30-minute Storm 3 Full Burst endurance run, Hidden Leaf Village Practice with the CPU opponent active and no manual input during the timed window (Storm 2 opening sampled before it only): 30m48s (155 heartbeat rows, same process, span 1,848.17 s); 8 PSS samples from 3,819,389 to 3,825,852 KiB, largest sample gap 240.29 s, final sample 166.59 s before the last heartbeat; 270 300-frame frame-time windows (p50 median 33.31 ms, p95 median 35.68 ms), footprint peak 3,558 MiB, GPU memory peak 1,121 MiB; 16 over-level-0 receipts. Pipeline `.bin` and keys started fresh (0 bytes read); the shader-parts cache was warm (614,757 bytes read, plus a 14,325-byte `.parts.delta` merged; 629,045 bytes written).
  - Short Storm 1 smoke-only check at `4c5f0d7e4b89` (Turnip run `turnip-154300-01`), Training Field Free Battle: 16 over-level-0 receipts, capture-bounded live-combat interval 25.52 s (between live captures inside a 63.80 s mark that later included KO and post-KO scenes); no crash or rendering fault. Pipeline `.bin` and keys started fresh; warm `.parts` cache read 629,045 bytes (64 programs). No PSS or benchmark metrics from this run.
  - Exact-head short Storm 1 smoke-only check at stacked `aee66578765c` (PR 1 `90c7a65d0`, signed APK SHA-256 `8c2633f4442337f1a175a26be243e3cb06e73295ab7b726828046960a3062b35`), same scripted Training Field Free Battle route: 16 over-level-0 receipts, active-combat samples span 31.73 s (timer 82 to 67) before the KO/rematch menu; no crash or rendering fault. Pipeline `.bin`, `.parts` and keys started fresh and new cache was written. No PSS or benchmark metrics from this run.
- **Qualcomm system driver (Adreno Vulkan Driver, build `69e13475cb`, Vulkan 1.3.128):**
  - Historical 30-minute Storm 3 Full Burst endurance run, same Practice mode (Storm 2 opening sampled only): 30m48s (155 heartbeat rows, same process, span 1,848.32 s); 9 PSS samples from 3,779,555 to 3,800,537 KiB, largest sample gap 240.24 s, final sample 10.75 s before the last heartbeat; 242 300-frame frame-time windows (p50 median 33.29 ms, p95 median 34.91 ms), footprint peak 2,753 MiB, GPU memory peak 1,129 MiB; 16 over-level-0 receipts. Pipeline `.bin`, keys and `.parts` started fresh (0 bytes read; 593,239-byte `.bin` and 102,984-byte keys written by the end).
  - Short Storm 1 smoke-only check at `4c5f0d7e4b89`, same scripted route: 16 over-level-0 receipts, capture-bounded live-combat interval 21.53 s (inside a 27.75 s mark); no crash or rendering fault. Pipeline `.bin` and keys started fresh; no `.parts` cache read. No PSS or benchmark metrics from this run.
  - Exact-head short Storm 1 smoke-only check under the Qualcomm system driver at stacked `aee66578765c` (PR 1 `90c7a65d0`, signed APK SHA-256 `8c2633f4442337f1a175a26be243e3cb06e73295ab7b726828046960a3062b35`), same scripted Training Field Free Battle route: 16 over-level-0 receipts, all six captures active combat spanning 49.89 s (timer 81 to 56); no crash or rendering fault. Pipeline `.bin` and keys started fresh and new cache was written. No PSS or benchmark metrics from this run.

Each run launched from the normal library with `[adv] none` and used the game's own 30 fps pacing. Each log contains one baseline startup `[dm] [RED] [nvn] shader-code pools: more than 1024 live...` line (not a rendering error), zero other `[RED]` lines and zero rendering faults. Each game was force-stopped after the evaluated window, so the logs end without a normal exit line ("log cut short"); no save commits were written. The original app, preferences and saves were verified and restored after every run. Verified cache restoration covered the tracked `vk_pipelines*.bin` and `vk_pipelines.keys` files, plus the system-driver `vk_pipelines-fp0.bin.parts` when present on the `4c5f0d7e` runs. Other cache sidecars (the Turnip `.parts` cache, `.parts.delta`, `.parts.done`, `.parts.inflight`, `.bin.lib`, `.programs2`) were not in the restore manifest and are not claimed restored for those runs; on the exact-head `aee66578765c` checks the transaction parked and verified restored all nine top-level title-cache files present at start. Audio callback diagnostics (each line covers 2000 callbacks) reported non-zero underruns in every listed run: historical 30m48s Turnip 8 of 294 lines (16 underruns) and Qualcomm 8 of 264 lines (16); `4c5f0d7e4b89` Turnip run `turnip-154300-01` 1 of 182 lines (1) and Qualcomm 2 of 92 lines (3); exact-head short Turnip 2 of 242 lines (4) and Qualcomm 1 of 154 lines (3). These are reported callback events only, not a sound-quality or by-ear check; listening by ear was not checked.

The games run at their own native 30 fps pacing; the profile sets no frame-rate key and no alternate cap was measured.

Requires [level-0 mip-prefix sharing](../../peanuts-docs/reference/rendering.md#a-shorter-mip-chain-samples-a-blank-texture) so Storm 1's BC1 textures (copied with `N` mip levels and sampled with `N - 1` levels over the same `CPU_NO_ACCESS` storage) do not sample black.

## Tested on

- AYN Thor: Snapdragon 8 Gen 2 (QCS8550, Adreno 740), 16 GB, Android 13.
- Drivers: Turnip `27.0.0-R2` (Mesa 27.0.0-devel, git-2648b2059f, Vulkan 1.4.367) and Qualcomm Adreno Vulkan Driver (build `69e13475cb`, Vulkan 1.3.128).
- The 2026-12-19 endurance runs used the stacked profile build at commit `af24add53`, build stamp `af24add537fa`; the short `4c5f0d7e4b89` runs used the later stacked build; the exact-head short runs used stacked `aee66578765c` (PR 1 `90c7a65d0`) and signed APK SHA-256 `8c2633f4442337f1a175a26be243e3cb06e73295ab7b726828046960a3062b35`. Those device results are historical on those exact commits; the current stacked head has host checks only and has not been run on a device. The pack was built on Linux.

## Builds

| Module | Build ID |
|---|---|
| `main` | `577efdfdbb7545cf2053ce028f9347b9` |
| `sdk` | `ba520906609c503227871a314a94fb5f` |

## What it needs

| Setting | Where | Why |
|---|---|---|
| `mem_reserve 0x140000000`, `mem_alias 0x50000000`, `mem_used 0x6000000`, `sys_resource 0x2000000`, `address_space 39` | `game.tsv` | `main` has 1,023.7 MB of BSS plus ~94.6 MB of non-BSS module and patch space; NPDM declares 32 MB system resource and a 39-bit address space |
| `shader_groups /data_ns1/=datans1 /data/=data /data_ns3/=datans3 /data_ns2/=datans2` | `game.tsv` | separates the launcher (`data/`) and the three games (`data_ns1/`, `data_ns2/`, `data_ns3/`) |
| `OBS_GUEST_LOCK` around four NUCC upload helpers (`main+0x147dcd4`, `+0x147edfc`, `+0x147f020`, `+0x1482bc4`) | `patches.tsv` | game bug: NUCC shares one singleton upload `NVNcommandBuffer` (`[gfx + 0x90c8]`) with a mutex at `+0x2e0`, but two of the four upload helpers (`+0x147edfc` and Sofdec2 YUV upload `+0x147f020`) omit the mutex lock; switching Storm 1 to Storm 2 overlaps streaming BC1/BC3 uploads with Sofdec2 R8 video uploads on the same command buffer, corrupting the cutscene with red/green stripes or 4x tiled luma |

The profile keeps the standard `game.tsv` identity rows (`ipa`, `app_category`); its NUCC lock binding is recorded as `now=build goal=unreviewed` in `patches.tsv`.

## Files and shaders

- RomFS metadata lists 531 entries: 530 files under `data/`, `data_ns1/`, `data_ns2/` and `data_ns3/` (18.87 GB total) plus the root `narutoNext123_Release_NX64.nspd_root` marker. The four trees hold `.cpk` archives and `.nvn` / `.nsh` shader data.
- 534 shaders (26 compute, 279 pixel, 229 vertex; 459 in `data/`, 59 in `data_ns1/`, 8 in `data_ns2/`, 7 in `main`, 1 in `data_ns3/`); 26 compute fact rows, 229 variation pairs.
- `shader_files.tsv`: 188 of the 530 RomFS files hold shaders (47 in each of the four trees). Full split with `DM_SPLIT_FILES` took 2.68 s; targeted split (`DM_SPLIT_TARGETED=1`) took 2.66 s and matched all four tables byte for byte (PC, Linux).

## Open

- Current-head check: the current stacked head has host checks only; a short Storm 1 check on both drivers is still open. The 30m48s Tier-A runs are historical at `af24add53`; the `4c5f0d7e4b89` short runs and the exact-head `aee66578765c` / PR 1 `90c7a65d0` short runs are smoke-only and historical on those exact heads, and no Tier B claim is made.
- `smoke.tsv` has not been run verbatim on a final head. The short Storm 1 checks used scripted controller navigation to Training Field Free Battle instead.
- The renderer PR's standalone regression on another affected title is still open; these Naruto runs do not replace it.
- No normal-library Storm 2 active battle and no Storm 2 gameplay beyond opening frames sampled after Storm 1. Storm 1 and Storm 3 full story progression beyond the stages listed above was not played.
- The 30m48s Practice windows used an active CPU opponent with no manual player input; no by-hand long session is claimed.
- On the long Turnip run the pipeline `.bin` and keys started fresh but shader parts were warm; no long-run comparison with a fully fresh `.parts` cache was made.
- Frame times and game speed across alternate frame-rate caps were not measured; no alternate cap is offered.
- Not run on macOS or iOS.
- No dual-screen companion.
