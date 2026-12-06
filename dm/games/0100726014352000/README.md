# Diablo II: Resurrected (`0100726014352000`)

<!-- LOCAL BRING-UP NOTE. The profile beside it is provisional and is not in a pull request yet:
the game's data is Blizzard's CASC build and its shaders were taken out of it by hand (below),
which is not the shape a profile for the repository should have. This note records what the
survey, the files and the first runs say. -->

Update 1.0.33.0 (v2162688) over the base game, SDK 11_4_3, Blizzard's own engine on NVN, FMOD.
Modules `main` (27.4 MB text), `sdk`, and `subsdk0` (NintendoSDK_movie: the cinematics). The update
carries the whole game (8.4 GB of RomFS), so the base NSP adds nothing to the dump.

## Status

**In the game: the Rogue Encampment renders and the character is in the world**, at 29.9 fps
(present interval 2, GPU busy p50 11.6 ms) on the Retroid Pocket 6 with Turnip 27.0.0-R2, with
**no missing shader and no `[RED]` line**. On the way there it runs `>>> nnosInitialize`,
`nninitInitializeSdkModule`, `nninitStartup`, `>>> nnMain`, the title, the first-run gamma and
screen space calibration, and the Act I opening cinematic with its subtitles, then the character
screen and the camp. Picture defects that remain, all texture or pass work rather than shaders.

Three profile keys changed the picture, each measured rather than guessed: `tex_flush_upload on`
and `tex_dirty_upload on` took the magenta off the rocks and the campfire (the signature
`dm/games/README.md` gives for a texture the CPU fills in place is exactly "magenta"), and
`sparse_plain_all on` turned a glowing white banner into its real texture. **Those black meshes and the noise were one cause, and it is fixed in the host**: the game writes
its 710 MiB texture pool with plain CPU stores while declaring that pool `CPU_NO_ACCESS`, and the
replay both uploaded those textures before the stores and, once they were tracked, refused to
follow them because a small-mip buffer copy had marked their images `gpu_owned`. With that
corrected ([rendering](../../../docs/reference/rendering.md), the entry on CPU writes into a
`CPU_NO_ACCESS` pool) the character-select screen and the camp both render correctly: the Druid is
fully textured (face, fur mantle, leather, sword, shield) and the camp shows its cart, tents,
banners, fire, grass and rocks, 30 fps, GPU 16.2 ms, no `[RED]` line of its own.

Two leads were checked and closed. The `buffer -> texture copy ... not mirrored into its
storage` lines (BC4 and BC1, 64x64 to 256x256) are all the same reason, `pool flags 0x21` =
`CPU_NO_ACCESS | GPU_CACHED`: the CPU cannot write those pools, so skipping the mirror is
correct. And the upload counters say `first uploads 4649, re-uploads 0, CPU-written textures
alive 0`, so the black meshes are not a missing upload either.

What the picture suggests is lighting: parts of those black objects are coloured (the character's
weapon, the cart wheel's rim) while the bodies are pure black, which is what a lit surface looks
like with no light reaching it. The library has the game's light-binning and light-grid compute
programs (`cs_light_bin_c`, `cs_light_grid_c`).

`sb_gw on` was tried on that reading and measured: the camp's props and the banner then drew with
their textures, but the cart, the tents, the fences, the stone blocks and the character still
draw black. So the light list read in the same submission was part of it, not the whole of it.
Next: the draw's own descriptor bindings (which resource the object shader reads for light), for
which the frame capture and replayer are the tool.

Battle.net authentication stands in front of all of that: with a fresh save the title returns to
**"FAILED TO AUTHENTICATE. PLEASE TRY AGAIN."** (the game's backend logs
`BackendResponseType: 1 BackendErrorResult: 3`, and its telemetry `HTTP status code 0` is the
host reporting no network, correctly). D2R keeps the answer in its own save, in
`Settings/Settings.json`: the `User Last Online` field is what tells it not to check. A save from
a console that has signed in once carries it. A **fresh** save does not, and setting the field by
hand is the community workaround, not something this project ships: the run described here was
made with it set in the test app's throwaway save, only to find out whether the host gets past
the gate (it does, with nothing else missing).

**Nothing here bypasses that check and nothing should.** The requirement is the game's, the field
is the game's own record of a real one, and a convenience that writes it for the player would be
the offline crack wearing the launcher's clothes. A player whose save has signed in once needs
nothing; a player whose save has not cannot play this title offline, which is the game's rule and
not a host defect to work around.

Not run: the system driver; anything past the camp.

## Offline

Everything this profile was built and measured against is **offline**: single player, from the
Rogue Encampment into Blood Moor and the Den of Evil. **No online path is tested** - no Battle.net
login, no online characters, no ladder or seasonal content, nothing that talks to Blizzard's
services. The game's own menus show them; the runs never entered them.

Two save states, and only one of them is the normal case:

- **A save carried from a Switch works as it is.** A real save carries `User Last Online`, and the
  game's gate is satisfied by it; that is the save most people moving from a Switch already have, and
  it needs nothing from the profile or the host.
- **Starting from scratch needs the game's offline workaround.** With no save, the first start stops
  at the authentication gate: a new save cannot carry `User Last Online`. The community's Diablo II
  offline-play guide is the workaround for that, and the test save used for these measurements was
  prepared by hand to stand in for it (it is scratch, not a save to keep). So: the profile is for
  offline play, a save from a Switch needs nothing, and a fresh install needs that workaround once.

## Tested on

| Device | Driver | Build | Result |
|---|---|---|---|
| Retroid Pocket 6 (QCS8550) | Turnip 27.0.0-R2 (Mesa 27.0.0-devel, driver ID 18) | v2162688 | first run: `nnMain`, 29.9 fps, black (16 shaders missing) |
| Retroid Pocket 6 (QCS8550) | Turnip 27.0.0-R2 | v2162688 | second run: **title screen**, 30.0 fps, no missing shader, no crash |
| Retroid Pocket 6 (QCS8550) | Turnip 27.0.0-R2 | v2162688 | third run: title, opening cinematic, then the authentication dialog (7 more shaders missing) |
| Retroid Pocket 6 (QCS8550) | Turnip 27.0.0-R2 | v2162688 | fourth run, with the save's `User Last Online` set: calibration, cinematic, character screen, **Rogue Encampment at 29.9 fps**, no missing shader |
| Retroid Pocket 6 (QCS8550) | Turnip 27.0.0-R2 | v2162688 | fifth run: **legacy graphics** (ZL + Minus held by hand), played by the reporter: the original 2D picture and gameplay are fine; deeper play pending |
| Retroid Pocket 6 (QCS8550) | Turnip 27.0.0-R2 | v2162688 | diagnostic build (the uncommitted `DM_VK_CPU_FOLLOW_GPU` switch and `[fu]` trace): **Den of Evil**, 60 s with the new follow path on and 60 s off, 4.2 % of frames with the world black on each; no `[RED]` line of its own |

## Builds

| Version | Display | Main build ID | Modules |
|---|---|---|---|
| v2162688 | 1.0.33.0 | `194361731c7b9f30b38425b244429e25` | main `194361731c7b9f30b38425b244429e25`, subsdk0 `507f19d1240d09d00992248e8a0fd77e`, sdk `2d369d9999e3e10e665106f840ffff9b` |

- The title screen's own build string is **"3.2.92736 TEST"**, and the RomFS `.build.config` says
  `build-name 92736`, `build-comments 3.2.0 RC 3`: this dump is a test build, not the retail one.
  That is the strongest reason yet not to take anything in this profile as the game's.
- The dump this came from is a repack: the update NSP is named "incl Offline" and both its package
  and the base's carry a plaintext `cnmt.xml`, which a console dump does not have. The build IDs
  above are the ones in this repack's modules, so **a profile built on it has to be re-checked
  against a dump of the stock 1.0.33.0 update** before it is anyone's profile: every `patches.py`
  address and every `build` gate is keyed on the module a run actually loaded.
- SDK 11_4_3 is what this build reports (`NintendoSDK_NVN-11_4_3`, `movie`, `libcurl`, `libz`).
  The host's NVN object sizes were converted from D2R's SDK 12 to SDK 16, but nothing in this run
  pointed at an object size: the game reached its frame loop on the survey's provisional memory
  keys (`mem_reserve 0x100000000`, `app_pool 0xCD500000`) and stayed at 2.6 GB of a 5 GB block.
- The repack's "offline" patch was not needed and not relied on: the game ran as it is, and the
  host's offline services (ssl Initialize succeeding with no session, `nifm` reporting no network,
  the `ec` accessors inert) were not reached in this run either. Nothing is known yet about a stock
  build's Battle.net sign-in.

## Files

The RomFS is Blizzard's CASC build, not a console package: 46 `data/*.data` parts beside
`archive_manifest.psv` (the parts), `base_manifest.psv` (127,895 named files), `build_key.txt` and
`.build.config`, written by `ngdptool_casc2`. No reader in this repository reads any of it.

What one part is, and what was read out of it by hand:

- Each part is the concatenation of the encoded files of its (KeyLayout, Chunk, Archive), and the
  part's name follows it (`<chunk>-<archive:08>.data`). The update's `archive_manifest.psv` lists
  only the parts it changed ("Slim File" build), so the name cannot come from that file alone.
  Offsets are stored nowhere: a file's position is found by walking the part, each encoded form
  delimiting itself.
- Three encodings: `z`, one zlib stream; `b:64K*=n`, a BLTE container; `n`, stored, with no length
  in the bytes.
- The BLTE container here is `BLTE`, u32be header length, u8 flag, u24be chunk count, then one
  24-byte {u32be stored length, u32be decoded length, MD5 of the stored bytes, mode byte included}
  per chunk, then the chunks, each stored length long and starting with a mode byte (`N` stored,
  `Z` one zlib stream). The header length is 12 + 24 x chunks.
- Walked that way, one part (`00-00000003.data`, 1.03 GB, 13,447 files) accounted for every one of
  its bytes and every file hashed to its manifest `CKey`; one blob of 13,573,394 bytes near its end
  is in no manifest row (an unlisted leftover, which the walk reports and skips).

## Shaders

- The manifest indexes **158 shader files** under `data/hd/shaders/` (22 compute, 91 pixel,
  43 vertex), all in `00-00000003.data`, all `z`. Each is a "SHAD" container (magic twice, version
  3) of sections (`TXT[`, `SYM[`, `SHMD`, `PRM[`, `BTCD`) and then one record per program:
  `[code][control][56 bytes]`, repeated. A record's code area length differs from program to
  program, so the records are walked from the BTCD chunk's end rather than read from its sizes.
  The control section is 0x880 bytes for every program seen, and the code area's own length sits
  at control +0x704, the same field the host reads (`nvn_ctl_lens`).
- So taken out: **6,055 programs** (6,032 graphics, 23 compute). The split took **6,059**
  (3,690 pixel, 2,344 vertex, 23 compute, plus 5 in `main`), built the Vulkan library
  (6,059 shaders, 9,533 modules, 124.2 MB), and all 6,059 translated (`native (libdmsh_spvn)`).
- The first run still wanted 16 programs the files did not give: the host saved them under
  `DM_NVN_SHDUMP` (`.ctl` and `.code`, named by their key), all 16 hashed to the key the host
  named them by, the split took them with the files' pairs (**6,075** shaders: 3,703 pixel,
  2,344 vertex, 26 compute) and the second run had no missing shader at all. They are the
  cinematics' composite (the log placed one between each movie output buffer and its decode), and
  the first run's black picture was exactly that. Some of the 16 are compute, so the game builds
  part of its video path as compute programs.
- Two more capture rounds (7 programs, then 68 more as the character screen and the camp were
  reached) took the library to **6,143** (3,749 pixel, 2,363 vertex, 29 compute), after which the
  camp run reported no missing shader at all.
- **The classic (original) renderer is a second path that needs its own programs.** The package
  carries both asset sets (68,579 `data/hd` files and 21,739 `.dcc` + 1,554 `.dc6` + 2,276 `.ds1`
  originals), but one shader directory. Holding **ZL + Minus** (the Switch binding for the legacy
  view) in the camp asked for **7 programs the files do not give** (5 pixel, 2 vertex), and the
  host saved them. Merged, that is **6,150** (3,754 pixel, 2,365 vertex, 29 compute) and the next
  run asked for nothing. The picture itself is **seen and correct**: held by hand, the legacy view
  draws the original 2D game and plays without an issue (the reporter's own session); a deeper play
  in that mode is still pending.
- The camp's textures are **not the same from run to run**, confirmed by two runs with identical
  scripts and no input between them: one drew the cart, tents and rocks with their textures and the
  other drew them black or grey, with the same `first uploads` count within a percent, `re-uploads
  0`, `write-protection faults 0` and no `[RED]` line.
- **Its texture pool is `flags=0x21` (`CPU_NO_ACCESS | GPU_CACHED`), 712 MB** (`DM_NVN_VLOG=1`
  lists every pool: `0x21` textures, `0x22` (`CPU_UNCACHED`) 400 MB and 40 MB data pools, `0xa1`
  compressible). The CPU never writes that pool, so the game fills those textures with **GPU
  copies** from the uncached pools, not with flushes of CPU-written ranges: `nvn_flushed` never
  covers them, and the state machine's `ST_TRACK`/`ST_FILL` dirty-page reasoning does not apply to
  them at all. The same pool is what the earlier `buffer -> texture copy ... not mirrored into its
  storage: pool flags 0x21` lines named.
- A fix was built and measured on that wrong premise (a texture filled before the game flushes its
  range is uploaded again, `fill_follow`): it never fired, because no watched texture existed, and
  it was withdrawn rather than kept. The copy path is where the picture differs.
- **Magenta and black in the same frame are two different failures.** Magenta is Vulkan's
  uninitialized image memory, so those images were never written at all; black is an image written
  with zeros, which is what a clear or an upload of a `CPU_NO_ACCESS` pool's storage gives. One
  camp frame shows both, so at least two paths lose content: an image made and sampled without its
  first-use write, and an image whose filling copy did not land (or landed on another serial). The
  state is permanent for the run - the same frame compared 25 s later differs by 0.6 %, which is
  torch flicker - so it is decided when the texture is first used, not by a later stream.
- Nothing to see in the log for any of it: no `[RED]` line, no device-lost or hang event, 0
  write-protection faults, 0 re-uploads.
- A diagnostic build (temporary, not kept) logged every large image's first use and every
  buffer-to-texture copy into it, with the guest storage and image pointers. Two runs of the camp
  differed on screen (38.8 % of the cart's area) while their copy histories were the same: 2,294
  first uses and 13,890 copies in each, 41 images with no copy in both (all of them `ST_ZERO`
  render targets and depth targets, legitimately cleared), the rest filled by 5 to 9 copies. 89
  guest storages hold two images, and those are BC3 and BC3-sRGB twins of the same storage, each
  filled with its own 5 copies - benign, the same texture read as linear and as sRGB. The premise
  was re-checked by cropping both runs: the same cart in the same pose, black in one and textured
  in the other.
- So the content is lost **after** the copies: either the image the draw samples is not the image
  the copies filled (a texture object re-initialized to a new serial between the two, or an image
  evicted and remade without the content the copies had put there), or something re-uploads the
  image afterwards over its correct content.
- Checked and ruled out since: 57 guest storages hold two images of the *same* format (e.g. serials
  590 and 4685 over one 256x256 BC3 storage), which is what a re-init without sharing, or an
  eviction and remake, would leave behind - but the pair count alone cannot tell which, so it is a
  suspect, not a cause. And the learned view formats (which make images of two formats share one
  image, `vka_tex.c` "Learned view formats") do **not** persist here: they live in
  `$DM_TEMP/vk_view_formats.txt` and `DM_TEMP` is `<files>/temp/<title ID>`, wiped before every run
  of this test, so a run always starts unlearned. Cross-run state is therefore not the difference.
- **The frame capture and its replay work for this title** (`DM_NVN_CAPTURE=@85:1:<path>` captured
  the camp: 1.83 GB, 24 segments, 2,868 textures read back, 312 MB, `[RED]` lines none, and the
  capture's `.live.png` holds the frame as presented). `nxreplay` (`dm/tools/android_replay.py`'s
  CMake command built by hand against the local NDK, pushed to `/data/local/tmp/nxreplay`) replays
  it deterministically: replays 2 and 3 are byte-identical to each other, 40 ms of GPU time and
  68 draws for the frame after 3.9 s of applying the captured state. That is a half-minute loop
  instead of a three-minute one, and it is how the rest of this should be chased.
- The replay is close to, not equal to, the live frame, and it is **not yet a tool to bisect with**:
  a second capture's replay differs from its live frame by 339,355 pixels, runs 68 draws and skips
  1,011, and prints `[RED]` lines the live run never prints - a vertex stream "not in placed guest
  RAM: it reads zeros", four index buffers "has no aligned, fully placed index range: skipped", and
  six buffer copies whose source is not placed. The replayer places only part of the captured guest
  RAM, so its own picture is missing pieces (the repository records "the first replay of a capture
  differs from the live frame" as open). Its value here is a fast, deterministic *look* at a
  captured frame, not a faithful reconstruction to reason from.
- Four camp captures were taken and classified by eye: `camp-a` draws the cart and tents black,
  `camp-b` draws them with their textures, `camp-c` draws the cart, the campfire and the ground
  decals with theirs (the best frame seen), `camp-d` was not looked at. They are on the device
  beside the game, about 1.8 GB each.
- **The defects split in two, and that is the most useful thing this run of captures produced.**
  The player character is a black silhouette in *every* frame, and the sign by the cart is a white
  glowing rectangle in every frame - those two do not vary and are therefore a deterministic bug,
  chaseable without the race. What varies between runs is the cart, the tents and the props, which
  are drawn with their textures in `camp-c` and black in `camp-a`.
- **The character is untextured, and that is settled**: on the character-select screen the mesh is
  visible with no texture (seen by the player), and in the camp it stays uniformly black even walked
  into a lit part beside coloured flowers and the glowing sign. So it is a deterministic defect of
  the player model, not night shading, and it needs no luck to reproduce. The pause menu, by
  contrast, renders correctly (tabs, inventory grid and the paper-doll's gear), so the 2D UI and
  the character's own art are fine while the 3D model is not.
- Reaching the character-select screen again needs an exit through the pause menu: a restart runs
  the cinematic and re-enters the last character directly, so relaunching does not show it.
- **The character-select screen is the repro to work from.** Reached through the pause menu's SAVE
  AND EXIT, it shows the Druid (CORDAN, level 1) as a black mesh and, on a screen that should be a
  scenic background, **an animated field of coloured noise over the whole picture** - the look of
  texture memory that holds somebody else's bytes. It does not settle: two captures 15 s apart
  differ over 30 % of the background. That screen needs no luck and no camp, and its UI (menus,
  tabs, the skill tree) renders correctly beside it.
- The mechanism that fits both the noise and the black meshes: these textures live in the
  `CPU_NO_ACCESS` pool, so the CPU never writes them and their content arrives through GPU copies
  into the image. Vulkan cannot clear a block-compressed image, so `img_first_use`'s `ST_ZERO`
  branch uploads the *guest storage* for those formats (`upload_fill`) - and that storage does not
  hold the texture: it holds whatever the pool held before, which is what the noise is. The 89
  BC3/BC3-sRGB twin storages make this worse rather than better: compressed formats do not share an
  image across formats (`same_shape`), so each twin does its own first-use upload of the same
  foreign bytes, and whichever happens after the game's copy is the one on screen.
- The character's black is the same class: a compressed texture whose image either uploaded foreign
  bytes or was never filled, sampled by an opaque material so the result is black rather than
  invisible.
- **The noise is not a rare path: it is how this title's textures arrive.** A run's first-use
  census over textures of 256x256 or more: 1,521 of 256x256 `0x48` (BC3 sRGB), 1,492 of 256x256
  `0x44` (BC3), 90 `0x49` (BC4), 9 `0x4b` (BC5), and only a handful of anything larger (four
  2048x2048 `0x1`, three 640x360, three 1280x720). So D2R draws its whole world from about three
  thousand 256x256 BC3 images, and most of them reach the screen as noise on the select-screen
  capture. Whatever is wrong is in the ordinary path for BC3 in this build, not in an exotic case.
- That points at the **buffer-to-texture copy** rather than at an uninitialised image: `copy_bt`
  (vka_exec.c) resolves the source with `vka_gpu_addr`, optionally bounces it through scratch to
  satisfy Vulkan's alignment, and copies with `vkCmdCopyBufferToImage` and a row length derived
  from the game's copy row stride. It does no block-linear deswizzle, so a source that holds the
  level already swizzled (which is what a Switch texture's storage looks like when a layout is
  declared) would be copied as linear rows and come out as noise; and the same is true of a row
  stride the game set for a swizzled layout. `storage_mode` reports these textures as `ST_FILL`
  (`mode=1`) with no packaged layout, so the host believes the source is plain linear texels.
- A live `DM_VK_IMG_DUMP=256x256` at the select screen (a ctl `shot` triggers it) dumped 24 images:
  **14 of them are entirely zero** - 256x256 BC6H (`vk137`), never written - and the rest carry
  data (BC7 `vk139` entropy 7.8, BC4 `vk133` 4.6 to 6.3, `vk97` and `vk37` around 5.8 to 6.2). The
  all-zero BC6H set is one black class of its own; the visible noise is not it.
- **That filter finding was my own error, corrected by the one-line log.** In the Vulkan header
  this build compiles against, `VK_FORMAT_BC3_UNORM_BLOCK` is **137** and `BC3_SRGB` is 138 (the
  numbering shifted in a later Vulkan revision; 131 is no longer BC3). So a texture of NVN format
  `0x44` logging `vk=137` is *correct*: it is BC3 UNORM, its image belongs to it (`img_ser` equals
  `tex_ser`), and the "all-zero BC6H" reading of the earlier dump was wrong too - those were BC3.
- What the one-line log did establish, which is real: every one of these textures has
  **`layout=1`** (a declared packaged layout), lives in the `CPU_NO_ACCESS` pool (`pf=0x21`), and is
  therefore demoted to **`ST_FILL`** by the pool-flag clause of the state machine - so it is
  uploaded once, from storage, through `upload()`/`upload_mt()`, both of which **do** deswizzle
  with `nvn_deswizzle` and would print `[RED] ... no CPU deswizzle` if they could not. No such line
  appears, so the deswizzle ran and produced something: either a wrong result for this layout
  (silently), a per-level problem, or the storage really does hold zeros for some of them (the
  dump did show all-zero images of exactly this size and format).
- **The storage-versus-deswizzle dump answered it, and the upload path is innocent.** For four of
  these 256x256 BC3 textures, the storage's level 0 was dumped next to what the deswizzle made of
  it: **both are entirely zeros** (entropy 0.00, every byte 0, and store == deswizzled). The host
  is not corrupting anything; it is uploading emptiness, faithfully, once (ST_FILL).
- The "copy went to a sibling object" reading was **refuted from the earlier pointer log**: of the
  89 guest storages that hold more than one image, **none** has one object filled by copies while
  another was first-used with none; and **2,253 of 2,294** serials have both their first use and
  copies into their own image. So the copies reach the right image, and if the image still ends up
  wrong the copies must be carrying the wrong bytes - the source buffer holding zeros (or another
  object's data) at the moment the replay executes the copy.
- Logging **every** copy's destination for 300 copies settled that question and closed it: each
  `b2t` copy's texture format equals its image's (`tex_fmt == img_fmt`), and the view it carries
  sets no format (`set_fmt=0`, `view_fmt=0`). So the copies do target the right textures in the
  right formats; the earlier empty probe was a filtering artifact (the matching copies return
  early from `copy_bt` before that point).
- The stride question was answered and it does not matter: for a 256x256 BC3 copy the game sets
  `copy_stride=256` bytes and `img_stride=0` (`layout=1`), and the copies themselves are **only mip
  levels 4 to 8**, each a single row (16x1, 8x1, 4x1, 2x1, 1x1). Their stride is irrelevant with a
  height of one row, and it is consistent with a 16-texel-wide level.
- **That is the finding worth carrying: levels 0 to 3 - all the visible data - never arrive through
  a buffer copy at all.** The 1,042 to 1,088 buffer copies per format are the decoration at the
  tail of the chain. So the noise cannot come from the buffer copy path; it must come from how the
  big levels are delivered - a texture-to-texture copy from a staging texture, packaged data at
  Initialize, or a CPU write - and the staging texture is then the thing whose content is in
  question.
- **The full trace of writers is now in, and none of them fills levels 0 to 3:**
  - `nvnTextureWriteTexels`: **no call** for any of these textures (a probe on `write_texels` logged
    nothing in a full run to the select screen);
  - `OP_COPY_T2T` into them: **no copy** (a probe logged nothing);
  - buffer -> texture copies: only mips 4 to 8, one row each (the table above);
  - packaged data at Initialize: excluded, because the storage was dumped at the first use and was
    all zeros;
  - a sibling object: excluded (2,253 of 2,294 serials got their own copies, none landed on
    another object).

  So the host currently has **no observed operation that puts the visible levels of these textures
  anywhere**, yet the game draws the world from them and expects content. The two explanations left
  are both about *where* the game writes rather than *what* it calls: (a) the game fills the same
  physical memory through **another memory pool that aliases** the texture pool (the host places
  each pool separately in Vulkan memory, but guest addresses are what uploads read, so aliasing
  should work - unless one of the two pools is a *virtual* pool whose mapping the host cannot see
  through), or (b) a write path the host does not implement or log (a copy into a pool whose
  addresses the host resolves to a different placed buffer than the one the texture's storage maps).
- **Pool aliasing is refuted too**: `DM_NVN_VLOG=1` lists seven pools that tile the guest heap
  with no overlap at all (260 MiB `0xa1`, 10 MiB `0x64`, 400 MiB `0x22`, 1 MiB `0x14`, **710 MiB
  `0x21`** - the texture pool - 2 MiB `0x12`, 40 MiB `0x22`), so no second pool covers the
  texture pool's range and no write could be invisible through it.
- One caveat on the level table above, for whoever picks this up: it came from a **camp** capture's
  log, while the last probes (WriteTexels, T2T, strides) ran at the **select screen**. The select
  screen may copy different levels, so the next probe is the copy's own level and region *there* -
  one line in `copy_bt` (`[cs]` already logs the strides; add `lv` and the region) - before
  concluding that levels 0 to 3 are never copied.
- **That probe gave the split.** Copies into levels 0 to 3 do happen - 200 in the first moments -
  but for textures with `layout=0` (e.g. serial 13, BC1 `0x42`, level 0, region 256x256, stride
  512). The textures with **`layout=1`** receive copies only for levels 4 to 8 (16x16 down to 1x1),
  never for 0 to 3. So the packaged textures' visible levels are still unwritten by every path the
  host implements: no packaged data at Initialize, no `WriteTexels`, no copy, no sibling, no
  aliasing pool.
- The builder was logged instead of a breakpoint, and the host's arithmetic is right: a texture
  like serial 203 is at `mem = 0x405ac00000 + 0x382d400` inside the 710 MiB pool, with
  `has_layout=1`, `pkg=0`, 9 levels and layout bytes `0300000007000100`, and the pool's flags read
  **`0x21`** (`CPU_NO_ACCESS | GPU_CACHED`). So nothing is mislocated: the game placed the texture
  in that pool at that offset and the host reads exactly that range, which holds zeros.
- The flag misparse theory is **refuted too**: the raw builder words for the 710 MiB pool are
  `+0=dev +8=0x405ac00000 +16=0x2c600000 +24=0x21 +32=dev`, exactly what the host parsed. The game
  really declares a `CPU_NO_ACCESS | GPU_CACHED` pool.
- **The one explanation left, and it fits every observation: the game writes that pool with plain
  CPU stores anyway.** On hardware a `CPU_NO_ACCESS` pool is enforced by the memory system, so a
  game cannot do that; in this host the guest's pages are ordinary read-write memory, so the stores
  simply land. The host then does exactly the wrong thing for that case, by design:
  - `storage_mode` sees `CPU_NO_ACCESS` and picks `ST_FILL` - upload once, at the first use, which
    is *before* those stores - so the image starts as zeros and is never re-uploaded;
  - the same flag removes it from the dirty tracker (`track`), so the later stores are never
    followed;
  - and no NVN write API appears in the log, because the game never uses one.
  That is why the storage was zeros at first use, why nothing writes levels 0 to 3 through an API,
  why the picture varies between runs (the order of the stores against the first use), and why the
  character, the cart and the noise all belong to one cause.
- **The fix exists and is measured**: on branch `fix/follow-writes-into-no-access-pools`, with the
  profile key `tex_dirty_upload` on, a `CPU_NO_ACCESS` pool no longer stops a texture from being
  tracked (the key's own purpose). On the select screen the counters move from `re-uploads 0` to
  **53 re-uploads, 89,554 write-protection faults, 0 missed, 0 mprotect failures**, and the picture
  improves visibly: the sky is a correct orange sunset and much of the ground and vegetation is
  textured where it was noise.
- **It is not complete**: most of the screen is still noise and the character is still black, and
  the ratio says why - 89,554 faults led to only 53 re-uploads, and the same counter reports only
  **86 CPU-written textures alive** where the title has about three thousand. So most of the faults
  are not reaching a tracked texture's re-upload. The next question is that gap: either the textures
  are not tracked at all (`nvn_dirty_span` null for their range, or a clause still forcing
  `ST_FILL`) or the re-upload's stamp/span bookkeeping does not see their writes.
- That count is in, and it clears the decision completely: **5,981 textures tracked, 0 filled for
  any reason** (0 tracking-off, 0 nowrite, 0 no-span), 118 zeros. So every texture takes `ST_TRACK`
  and gets protected; the fix does what it says at the point where the choice is made.
- **The gap is one step later, in the re-upload loop** (`vka_tex_prepare`, the `im->track` branch):
  89,554 faults produced 53 re-uploads, so the loop's own conditions reject the rest. Its `continue`
  points are `wbf_follows`, `!nvn_dirty_since_span`, `img_edges_clean`, `nvn_dirty_bounds_since`
  and the two row/band uploaders; `img_edges_clean` is the one that looks like it could skip a
  texture whose interior changed, and it is the first to instrument.
- **The loop count found the last gate, and it is `gpu_owned`.** Every texture is declined at the
  first condition (`wbf_follows`), 294,912 times, with every other counter at zero - and reading the
  predicate shows why: `wbf_follows` returns 1 only for a *non*-GPU-owned image, and these images
  are `gpu_owned` because the buffer copies of their small mips (levels 4 to 8) marked them so.
  One GPU write to a tail mip therefore disables following the CPU's writes to levels 0 to 3, for
  the whole run. That closes the chain:
  1. the game writes its texture pool with CPU stores (pool flagged `CPU_NO_ACCESS`, host pages
     writable), so the data exists only in guest memory;
  2. the first upload happens before those stores - zeros;
  3. without the fix, the pool flag stopped tracking entirely;
  4. with the fix, tracking works and the faults are seen - but `gpu_owned`, set by the small-mip
     copies, stops the re-upload for every one of these textures;
  5. so the image keeps zeros for the levels that matter and the game draws noise, a black
     character and a black cart.
- That change is in (`013b0c0a`, on top of the pool fix): when `wbf_follows` declines but the image is
  tracked and its storage was written since its last upload, the writes are followed with the
  partial uploads (rows, then bands) and a whole-image upload is never used for such an image.
  Measured at the select screen: re-uploads **53 -> 99**, faults 238,860, and the picture improves
  further (the sky and much of the ground and vegetation are right). **Still not correct**: most of
  the screen is noise and the character is black, and 99 re-uploads against ~6,400 first uploads
  says the loop declines the rest at a gate further down.
- **Fixed, and the screen is correct**: with the counters in place the next run showed what was
  left - 310,451 of these writes reached the partial uploaders and were declined there, because the
  textures' storage is block-linear and the row and band uploaders take a plain layout. A texture
  the game rewrites *in full* owes nothing to the copy any more, so the last change lets a
  whole-image upload through when the dirty bounds span the whole storage (and keeps every partly
  written GPU-written image on the partial path). Measured at the select screen: re-uploads
  **99 -> 16,022** (`013b0c0a` plus this change, `84a1a916`), and the screen renders correctly - the
  Druid is fully textured (face, fur mantle, leather, sword, shield) and the camp behind him is a
  proper night scene with ruins, trees, a tent, the fire, grass and rocks. No noise anywhere, 30 fps.
- The three parts of the fix, now measured in order: track a texture in a pool the game declared
  `CPU_NO_ACCESS` (re-uploads 0 -> 53), follow the CPU's writes into a `gpu_owned` image partially
  (53 -> 99), and upload the whole image when the write covers all of it (99 -> 16,022 and a correct
  picture). The profile's `tex_dirty_upload on` is what enables the first part.
- The same comparison stands for the racy cart: the capture holds
  each texture object and its image content (`vka_capture.c`, `cap_tex_read`), so the comparison is
  a parse of the two files rather than another device run, and the chunked format is small enough
  to read (`cap_put`, `cap_put_region`, `cap_tex_read`). Then the racy defect has a name, and the
  question of whether the character is a defect at all can be settled against a working title's
  rendering of the same shader family.
- **That race confounds every picture claim above.** The cart drew correctly in one of the two
  runs, so the "black mesh objects" are this race and not a separate lighting defect, and the four
  keys' effects are single-run observations that have to be re-measured once it is fixed (the
  `sb_gw` change in particular may be luck). Do not read the keys' comments as causality yet.
- No PC shader pairing was supplied: only the compute answers come from the control sections, and
  two vertex covers were paired. The translator used its defaults for everything else, and the
  game made pipelines from the library (a vertex and a pixel pair linked on the frame path), so
  the missing pairs did not stop the draws that did happen.

## Open

- **Resolved (was: the texture-content race and the nondeterministic camp textures)**: one cause, the
  CPU's writes into a pool the game declares `CPU_NO_ACCESS` and the `gpu_owned` gate that stopped
  following them. Fixed in the host on `fix/follow-writes-into-no-access-pools`; the three
  measurements that walked it down (re-uploads 0 -> 53 -> 99 -> 16,022) and the counter traces are
  in "Defects" above.
- **Resolved: the dungeon flicker** (a buffer texture's rows read from storage the GPU wrote in the
  same submission; the host fix is `vka_tex_gw_rows` in `vka_tex.c`, called from `rp_begin`).
  In short: the game's light grid (serial 25, 65536x1, format `0x2e`, 1 MiB) is cleared by a GPU copy
  and filled later in the same submission, and the lit shader sampled the row image the host had
  filled from the *cleared* storage - 0.3 % of the grid's texels non-zero on the black frame against
  10.3 % on normal ones, the light pool at 0.0 against a rolling median of 42.3. After the fix the
  same 100 s walk in Blood Moor has **no** dips (before: 52) and the Den of Evil is clean. What
  follows is the record of how it was walked down, including the suspects it cleared.
- **The flicker as it showed, and the new follow path cleared of it**: in the Den of Evil the
  world loses its lighting now and then - the ground and walls go black for 1 to 13 frames (30 to
  430 ms at 30 fps), the character, the monsters, the HUD and the automap stay drawn, and very
  rarely a whole frame is black. It is not an area transition and not the 3D renderer's absence (the
  game's Legacy graphics look fine, which only says the 2D path is untouched). It comes in
  **episodes**: on for minutes while the character runs into ground the game is still streaming
  (4.2 % of frames over the two 60 s measured), then gone by itself once the area settles (0 of
  1,198 frames in each of two 40 s recordings, ten minutes later at the same spot with every switch
  back on). Measured on the device with `screenrecord` (1280x720, 30 fps) and a per-frame band
  luminance offline: a frame is called dark when the band around the character falls below 35 % of
  its local median; the HUD and automap are unchanged in those frames, so no frame is lost.
  **The new follow path is not the cause.** A diagnostic build (uncommitted, not for a pull
  request) carries a live `DM_VK_CPU_FOLLOW_GPU` switch (`VKA_ENV`, an `env` line through `DM_CTL`)
  and a `[fu]` trace of every upload that path makes. In the den it gave **75 dark frames of 1,793
  (4.2 %) with the path on and 76 (4.2 %) with it off**, in two 60 s recordings a minute apart. The
  trace says why: settled, the path uploads 4 to 12 images per 300 frames, all whole-image uploads
  of small BC textures (serials 204-207, 64x64 `0x44` and 256x256 `0x48`/`0x44`; 5183-5196, 128x128
  BC3, while the den loaded), which cannot black out the terrain.
- **Why the den and not the camp or the field**: measured as the light pool around the character (a
  box over 38-62 % of the width and 32-58 % of the height of the presented frame), the artifact is
  that pool falling to **3 to 5 % of its normal brightness** for 1 to 13 frames, with the HUD, the
  automap and the character sprite unchanged. The camp (60 s of walking, 1,798 frames) never falls
  below **78 %** and Blood Moor (90 s, 2,697 frames) never below **81 %**, with no frame under half;
  what those two show is the game's own light flicker - single-frame dips to about 80 %, clustered
  some 0.3 s apart, beside a torch. So the artifact needs ground the player's own light is what
  lights, which is a dungeon.
- **Next suspect: the write-back follow** (`DM_VK_WB_FOLLOW`, live), the path that uploads the CPU's
  writes into an image the GPU wrote once its copy-back has run. In this run it re-uploaded three
  256x256 BC3 images tens of thousands of times (serial 9953 32,768 uploads, 5720 16,384, 1331,
  `0x48`, 8,192, about 1.7 a frame), and it keeps doing that with `DM_VK_CPU_FOLLOW_GPU=0`, which
  is why the A/B above could not see it. Two other paths re-upload as well: 16,384 images
  "re-uploaded after a GPU write into their storage" (`gw_late`) and the pool-content re-uploads
  (35,690 in the run, about 3 to 4 a second once the den had settled). Its own A/B has not been
  measured: `DM_VK_WB_FOLLOW=0` was tried in this run only after the episode had stopped (0 dark
  frames on both sides). Next: log those uploads by serial with the frame number (`fu_note`, the
  `[fu]` trace's shape), run the character into new ground until the episode starts, and alternate
  `DM_VK_WB_FOLLOW=1/0` **inside** the episode with the same recording.
  **Measured the next day and cleared**: an episode in the den, 45 s with the write-back follow on
  gave 9 blackouts (11 dark frames) and 45 s with it off gave 8 (9 frames), the same single-frame
  losses to 3 % of the pool - so this path is not the cause either. What that run did show is the
  artifact's **shape**: it is *periodic*, one frame every **~5.3 s** (159 frames at 30 fps): 5.84,
  11.18, 16.25-16.48, 21.89, 27.19, 32.27 s and so on, the same period with both paths off. A
  per-frame `capture` (112 frames a window, the command's cap: `NREC - 16`) over 7 windows shows the
  frames' counters are otherwise flat (about 930 draws, 51 passes, 42 clears / copies, 83 barriers),
  with rare **burst frames** - 1035 and 198 clears / copies, 1094 and 337 barriers, 43 dispatches in
  one frame - about every 8 to 16 s: a streaming/upload burst the artifact does not line up with yet.
  The two live A/Bs the switches allow (CPU follow, write-back follow) are both done and both negative.
- **The cause, measured**: a per-frame luminance tap (`DM_VK_LUMA`: the light pool around the
  character out of each presented frame, sampled one frame later, logged when it falls under half a
  slow average) next to a by-serial trace of every re-upload with its frame number (`[ru]`, all four
  paths, with the share of zero bytes in the uploaded range; `DM_VK_RU_ALL=1` logs every upload). In
  the den, every near-total blackout (frames 7538, 7567, 7682, 7689, 7730, 7841, 7848, 7888, 8000,
  8007, 8158, 8165; pool to 3-5 %) has a **`gw-late` re-upload of serial 25** on that frame, and the
  two darkest ones have nothing else on them at all. Serial 25 is **16384x4, NVN format `0x2e` (16
  bytes a texel: 1 MiB, the size of the GPU copy the log names, `copy …+0x100000`)** - the game's
  light data, the texture the terrain's lighting is read from. The share of zero bytes in its
  storage at that moment is **88-97 %**, and the upload happens on 942 frames of the run while only
  12 of those frames are dark: what matters is the *content*, not the upload - the game's GPU copy
  writes a cleared, mostly-zero 1 MiB into the guest storage, the host re-uploads the image from
  exactly that storage, and the frame drawn next samples the cleared grid (3-5 % light). On the
  Switch the draws read that memory itself, and the game's following write fills it before anything
  samples it.
- **The field does reproduce it, in a milder form, and the uploads are a symptom** (Blood Moor, the
  player's own spot, 2026-12-05): 52 dips in one walk, each 1 or 2 frames with the light pool at
  **49-66 % of its average** (the den's were 3-5 %), and each sits on a frame carrying a batch of
  **11 whole-image uploads of 256x256 / 128x128 BC3 world tiles** on the CPU-follow path (serials
  6782, 6784, 6785, 6787, 11776, 11778, 11786, 11791, 11913, 11935, 11938). But with
  `DM_VK_CPU_FOLLOW_GPU=0` the dips continue (19-22 per 1,200 frames, and those dip frames have
  **no uploads at all**), so the batch is the host reacting to the game rewriting those tiles, not
  the cause; and `DM_VK_GW_LATE_DEFER=1` changed nothing (18-28 per 1,200 either way). So the
  artifact is a per-frame loss of the ground's **light**, and neither follow path nor the
  write-back sync accounts for it. The standing question for the next session: on a dip frame, what
  does the host do with the light - the per-frame `capture` shows the dim frames carry ~35-77 more
  clears / copies and ~40-80 more barriers than their neighbours, which is a per-frame burst of
  work inside the frame, and the pass-level dump (`DM_NVN_PASSDUMP`, or a dip-triggered dump) is
  the tool that has not been pointed at it yet.
- **The shader-level probe is identified but does not resolve this game's inputs yet** (same day):
  `DM_VK_SHADER_STATS=1` names the shader sets (46-47 in Blood Moor, ~23k draws/s); the world's is
  **vs `90f80bfd53691ff1` / fs `49b520993f6a943d`**, ~220 draws a frame at ~1,140 vertices each, and
  the per-frame `capture` shows those draws are still issued on dip frames (1,012-1,040 against
  985-1,033), so the terrain is drawn and comes out black - its lighting input is zero, not its
  geometry. `DM_VK_TEX_STATS=<fragment key>` is the tool for exactly that (it scans a fragment
  shader's inputs before its first draw of each frame and logs `tex stats: frame N … above 1/1024
  x …%; max x …`), but it produced **no lines** for `49b520993f6a943d`, with the fast-path encoder
  on or off (`DM_VK_ENC=0` changes nothing): this game binds its textures through a **handle table
  in a storage buffer**, so the direct-descriptor walk finds no texture IDs. `DM_VK_TEX_STATS_TABLE`
  is the variant that resolves the table (vka_nanscan.c has the format: base word, bias word and
  per-index offsets) and needs that table's layout for this game's shader before it can run.
  **Armed at launch** (the launch-time form is `files/env-<title ID>.txt`, which the host lists as
  `[nxlaunch] env …`; it is the only way, because `DM_VK_ENC=0` mid-run does not stop the encoder -
  its switch is read when the encoder starts, and the encoder lines kept coming after it was set) the
  probe still logged **nothing** (`tex stats: from frame 0, the inputs of 1 fragment shader(s) …`
  then no value lines, in the camp with the world drawing), so the encoder was not the gate either:
  the recorded descriptor set of this shader holds no texture IDs, i.e. the game's textures come
  through the handle table. Its shader is known - `49b520993f6a943d` is **ps_other.bin index 1107**
  (`shader_map.tsv`), its vertex pair `90f80bfd53691ff1` is vs_other.bin index 1346 - and the spec's
  shape is documented in `vka_nanscan.c` (`<sb>,<base ub>:<word>,<bias ub>:<word>,<index ub>:<word>,
  <offset…>`); the missing piece is that fragment shader's constant-buffer layout, which its raw SHAD
  (in the dump folder's `/nvn_shdump`) can give offline. That is the next step, and it is the one
  that would name the light texture that goes to zero.
- **Measured, frame for frame: the light grid is empty on the black frame** (2026-12-05).
  `DM_VK_TEX_STATS=0de8529e13ee3bcd` armed at launch names it: the world's *lit* fragment shader
  samples **serial 25 - texture ID 701, binding 258, a 65536x1 texture in format `0x2e`** (the most
  drawn shader, fs `49b520993f6a943d`, is trivial - no textures, no constant or storage buffers, 208
  bytes - so probing it could never show anything). One `tex stats:` line a frame gives the grid's
  non-zero share: **10.3 % on normal frames, 0.3 % on the black frame** the probe caught (frame 1423,
  the light pool 0.0 against a rolling median of 42.3). So the frame is black exactly when that
  texture is empty: the game's GPU copy writes a cleared 1 MiB into guest storage, the host uploads
  that state at the next prepare, and the frame's draws sample it, while the game's fill of the same
  range lands in the same submission *after* those draws - on the Switch the draws read the memory
  itself and see the filled grid. That accounts for every negative above: skipping the upload leaves
  the grid stale (sustained darkness), a one-frame deferral changes nothing (the fill and the sample
  stay in the same submission), and none of the follow paths touch this texture.
  **Fixed, and measured.** A buffer texture whose storage the GPU wrote in the submission being
  recorded has its rows refilled **from guest memory by the GPU** (`vkCmdCopyBufferToImage`) when the
  draw pass that may sample them opens: `vka_tex_gw_rows` in vka_tex.c, called from `rp_begin` in
  vka_draw.c (branch `fix/buffer-texture-gpu-write`). A transfer cannot be recorded inside a pass, and
  the pass opens after the game's own copies, so the rows copied are the ones the draws are about to
  read; the rows taken are those a `gw_t` whose fence has not signalled covers, and the buffer-texture
  images are kept in a small list under the texture lock. Before: **52 dips** in a 100 s walk in Blood
  Moor, the light pool down to 20-66 % of a rolling median, the sampled grid 0.3 % non-zero against
  10.3 % on normal frames. After: **none** in the same walk (the only dips in the recording are the
  loading screen into the den), and clean in the Den of Evil as well.
- **The first fix attempt is measured and it is not "stop the upload"** (same day, live switches,
  40 s of walking each, `DM_VK_LUMA` counting dark frames): baseline **30 dark frames**, and with
  `DM_VK_GW_LATE_SKIP=25` **121**, in runs of 3 % frames at 2-4 % of the pool instead of single
  frames - skipping the sync leaves the image with the previous area's light grid, so the world is
  dark for as long as the grid is never refreshed. The sync has to happen; only its **timing** is
  wrong. So the next experiment is `DM_VK_GW_LATE_DEFER=1`: on a done write, mark the image and sync
  it at the *next* prepare instead - the game's clear and its fill of that 1 MiB land one after the
  other, so a one-frame deferral should hand the image the filled grid rather than the clear.
- **The range-aware guard is still not written**, and it belongs to the streaming race rather than to
  the flicker: the follow must be range-aware, not image-wide. The host already records each GPU
  write into guest memory with a sequence (`gw_seen` / the write watch, `vka_tex.c` near the nanscan
  scan), so a CPU dirty range that overlaps a range the GPU wrote since should leave those bytes to
  the GPU and upload only the rest. That keeps streamed textures correct and stops a per-frame
  GPU-written image from being overwritten - the shape the write-back path's per-frame uploads have.
- **Driver coverage**: every run so far is on **Turnip 27.0.0-R2, a driver package installed in the
  launcher and picked there** - the log's `[nxlaunch] GPU driver: Turnip 27.0.0-R2 (Vulkan 1.4.367)
  (/data/user/0/<app>/files/gpu_drivers/Turnip_27.0.0-R2) (picked in the launcher)` - which is what
  the overlay's `DRV` line shows too. The device's **system** driver is Qualcomm's (`getprop
  ro.hardware.vulkan` says `adreno`), and it **does not run this title yet**: a run on it (an empty
  `DM_VK_DRIVER=` line in the game's env file overrides the launcher's choice - the log's `[vk]
  driver: Qualcomm Technologies Inc. Adreno Vulkan Driver` says which ran) reaches the title screen
  and the character select and then **hangs the GPU**: `[RED] vk: GPU hang: no progress; fence 1388
  not reached in 6.1 s`, submission 1388 (frame 1384, 1,014 draws, 97 clears / copies, 0 skipped,
  recorded in 23.28 ms), then `present submission -4`. The log is `driver-adreno-gpu-hang.log` in the
  work folder; the cause is not investigated. Every working run is Turnip. The vendor driver
  (`/vendor/lib64/hw/vulkan.adreno.so`) cannot be passed as `DM_VK_DRIVER`: that path needs a driver
  package with a `meta.json`, and the bare `.so` returns to the launcher; the system driver needs a
  run without a driver choice (no `DM_VK_DRIVER`, no package in the app's `gpu_drivers`).
- **12 % of draws skipped, and the launcher blames the driver (2026-12-06)**: after an hour of
  play the log has `[RED] vk: 12 % of draws skipped over the last 300 frames (causes: shaders refused
  61663): the GPU driver may not suit this game`, and the launcher then shows its notice ("skipped
  work: notice shown ... Turnip 27.0.0-R2"). The notice is a misdiagnosis: the same window reports
  **0 failed pipelines** - the skips are draws whose *program* is not in the shader library (the
  `shader … is not in the shader library` lines), so a different driver changes nothing.
  **30 distinct keys** were asked for and **none of them is in the profile's `shader_map.tsv`**: they
  are capture gaps, not a build gap. The library and the map agree (6,150 programs, and the built
  library's `index.json` holds every map key), so the fix is a `DM_NVN_SHDUMP` run through the scenes
  that ask for them, then a re-split (the split reads `/nvn_shdump` or `DM_NVN_SHDUMP_DIR`) and a
  library rebuild.
- **The town portal draws with no texture (2026-12-06)**: cast in the Rogue Encampment, the portal's
  oval is drawn (with its "A" prompt and the area banner) but samples black - no swirl at all - and
  the same session showed a small black non-interactive object in the Den of Evil and a barrel whose
  explosion popped the launcher's notice. The portal draws, so this one is **not** a missing shader:
  it is a texture-side defect (the swirl's texture is black when sampled). A live attempt with
  `DM_VK_BISECT=1:0:0` (stage 1) dropped over 400,000 draws and the picture did not change, so that
  lever is not useful here; the follow-up is a controlled run with `DM_VK_ENC=0` and
  `DM_VK_TEX_STATS` on the shader that draws the portal.
- **34 shaders the game asks for during play are not in the library** (26 `[RED] vk: shader <key>
  (program stage 0/1) is not in the shader library` lines in one play session; their draws are
  skipped). The camp and the first areas never ask for them - they appear on deeper play, e.g. in the
  Den of Evil - so the extraction from CASC and the `DM_NVN_SHDUMP` captures are incomplete for that
  content. That is the next thing to fix for this title.
- **The four profile keys, measured** (camp spawn, relaunch per run, screenshots compared against
  two identical runs as the noise floor): `tex_dirty_upload` off gives **0** re-uploads on pool
  content change where the run has 11,960, and **9.6 %** of the frame's pixels are wrong (the
  character, the cart and the rocks broken) - proven, and it is the key the follow needs.
  `tex_flush_upload` cannot be turned off alone: `gen_runtime_profile.py` refuses
  `tex_dirty_upload on` without it, so the pair stands together. `sparse_plain_all` off and `sb_gw`
  off are **at or below the noise floor** (two identical runs differ by 2.35 % of their pixels;
  2.31 % and 1.54 % with the keys off), and with both off a walk into the Den of Evil and back has
  **no flicker** (its only dips are the loading screen, the same four frames as the fix's own
  verification). `sb_gw` was measured *before* the follow fixes, on the same class of bug (a
  GPU-written light list read in the same submission) that the buffer-texture rows fix now handles
  properly. **Both keys are removed**: the profile keeps `tex_flush_upload` and `tex_dirty_upload`,
  the two this title needs.
- **The legacy graphics work, on a hand-held check**: the reporter held ZL + Minus and played in
  them - the original 2D picture is right and the game plays without an issue. What is still pending
  is a longer play in that mode (it was a short session, and the 34 shaders above were not seen
  asking in it).
- **Input around the name entry**: with the software keyboard up, the on-screen "press the D-pad
  to accept" did nothing, and the pause button was the one thing that answered. Whether the
  prompt wants a different Npad button or the keyboard path swallows input is unmeasured.
- **The authentication gate** for a fresh save: a real save carries `User Last Online`; a new one
  cannot. The test save used here has the field set by hand and must be treated as scratch.
- The system driver has not been run, and nothing past the camp has been played.
- Nothing past the title screen. The 16 captured programs came from the boot and the intro
  movies only, so whatever the menus and the game itself ask for is still unknown.
- Input: the guest's Npad was not exercised (adb key events do not reach it). Whether the
  controller maps, and what the first menus need, is unmeasured.
- The CPU sits at 100 % with the GPU at 2.1 to 2.6 ms. Not measured: whether that is the movie
  decoder, the game waiting on something, or the host.
- The system driver has not been run.
- `present_interval` and the frame cap: the game asks for interval 2 and gets 29.9 fps, which
  matches its own clock, but no cap was chosen and no measurement was made of play.
- A pack made with `--no-shaders` cannot be started on this app build (0.1.11-dev): tapping the
  card stops at "Shaders missing / this app needs shaders/v-<chain>/dmsh_vk.lib in it" with
  Prepare, and `Pack.libraryProblem` is checked again in `GameActivity` at start, so
  [NEW-GAME.md](../../../peanuts/docs/NEW-GAME.md) step 3's "provisional pack of the code alone"
  no longer gets a game to a frame loop on the phone.
- The online gate: `main` imports `nn::friends` (35), `nn::socket` (33), `nn::ssl` (26),
  `nn::account` (21) and `nn::ec`. Nothing is known about what a stock build does without a
  Battle.net sign-in, and whether the host's offline stand-ins are enough for it to fall back to
  its offline mode. The repack's own patch is not something this project can depend on or carry.
- The CASC reader above is a scratch script in the work folder, not a tool of this repository.
  A profile that ships needs either a reader in `shader_split.py` or the `/nvn_shdump/` rows the
  split writes, as Fire Emblem: Three Houses' profile does with `/glslc_capture/`.
