# Pova 7 5G Mali Optimization

Status: investigation and implementation plan. This document does not claim that a Mali memory backend is implemented.

## Target and compatibility

- Primary validation device: TECNO Pova 7 5G, MediaTek MT6878 / Dimensity 7300 Ultimate, Mali-G615 MC2, Android 16, ARM64.
- Target workload: Nintendo Switch titles broadly, with compatibility and frame-time consistency prioritized over peak FPS.
- Preserve the existing Vulkan paths for Adreno and other ARM64 devices. Select any future Mali path from queried Vulkan capabilities, not from the ABI alone.

## Findings from the current main-branch code

- Device initialization enables `VK_KHR_map_memory2` and `VK_EXT_map_memory_placed` only when advertised, and queries `VkPhysicalDeviceMapMemoryPlacedFeaturesEXT`.
- `V.placed` is only set when the extension/feature path is usable and the required map/unmap entry points are available; there is also a runtime placed-map probe.
- `gpb_pool_add()` marks pools for lazy placement only when `can_place()` succeeds. Otherwise it attempts to resolve the supplied address through the existing segment map.
- `vka_addr()` and `vka_addr_run()` translate guest addresses through that segment map. A fallback must preserve the address-to-buffer translation contract used by buffer and texture consumers.
- The placed-memory path coordinates page replacement, protection changes, dirty tracking, and concurrent CPU writers. A replacement backend must preserve equivalent CPU/GPU visibility and lifetime guarantees.

## Implementation constraints

1. Do not force `can_place()` to return true when the driver lacks the required mapping behavior.
2. Do not assume `VK_KHR_external_memory_fd` is a universal Mali solution. Validate export/import support, compatible memory types, allocation properties, and synchronization on the actual driver before relying on it.
3. Keep the existing placed-memory path intact for devices where it works.
4. Gate any new path on runtime capability checks and retain a safe unsupported path with clear diagnostics.
5. Do not advertise a device as supported until the memory correctness tests and real-game tests pass.

## Work plan

### P0 — memory correctness
- Trace every guest pool consumer and the contracts of `gpb_pool_need()`, `vka_addr()`, `vka_addr_run()`, and virtual-pool translation.
- Define a Mali-compatible backing allocation and guest-address translation strategy.
- Specify CPU-write/GPU-read, GPU-write/CPU-read, aliasing, dirty tracking, queue completion, and resource lifetime rules.
- Add focused tests before enabling the path by default.

### P1 — texture and shader compatibility
- Inventory formats used by NVN games and the Vulkan format features available on the device.
- Add a tested fallback only for formats that are actually unsupported; measure conversion cost and memory overhead.
- Check shader feature requirements and SPIR-V translation paths independently from memory mapping.

### P2 — performance and frame pacing
- Measure allocation frequency, upload costs, queue waits, pipeline compilation stutter, frame-time percentiles, and memory pressure.
- Tune only after correctness is established. Keep device-specific tuning optional and reversible.

### P3 — device and regression validation
- Run on the Pova 7 5G and at least one Adreno device plus a generic Vulkan ARM64 device.
- Test multiple game workloads (2D, light 3D, heavy 3D), not one title only.
- Record average FPS, 1% low, frame-time distribution, peak RAM, temperature, crashes, and visual correctness over sustained sessions.

## Acceptance criteria

- No black screens, corrupted textures, stale reads, GPU hangs, or crashes in memory stress tests.
- Correct CPU-to-GPU and GPU-to-CPU visibility across repeated pool reuse and virtual-pool remapping.
- Existing Adreno and generic Vulkan paths remain unchanged unless capability selection explicitly chooses the new backend.
- Performance claims are based on repeatable on-device measurements; no FPS target is assumed in advance.

## Detailed memory-path trace (branch audit)

The source trace on `pova7-mali-optimization` establishes the following call flow:

1. `nvnMemoryPoolInitialize()` in `engine/gfx/nvn/nvn_pool.c` registers each non-virtual pool with `gpb_pool_add()`, then adds dirty tracking. Virtual pools use a separate sparse-pool mapping path.
2. `gpb_pool_add()` in `vka_mem.c` makes a pool lazy only when `can_place()` is true. That predicate requires a live Vulkan device, `DM_VK_PLACED` not disabled, and either `V.placed` or `V.fd_alias`.
3. `gpb_pool_need()` is called when the GPU is handed an address. It finds overlapping lazy pools, places the required range, and waits for an in-progress placement of the same pool. Large pools may be placed in 16 MiB granules; this is important to avoid eagerly committing a game's entire reserved heap.
4. `place()` creates a Vulkan buffer/allocation and replaces the guest range while preserving its bytes. The placed-map route maps Vulkan memory at the guest address. The FD-alias route maps the exported allocation's FD over the guest range with `MAP_SHARED | MAP_FIXED`.
5. `vka_addr()` resolves only a range fully contained in one segment. `vka_addr_run()` returns the available contiguous run in the segment. Both use the segment table; GPU lookups additionally resolve NVN virtual pools and may trigger `gpb_pool_need()`.
6. `gpb_pool_del()` drops pool references and schedules or performs give-back when the final reference disappears. Guest-range release can leave holes in a still-live segment, so a backend must preserve partial-release and pool-lifetime semantics too.

### What this means for the Pova 7 investigation

- The FD-alias implementation is already present in `vka_fd_alias.h`. It requires exportable `OPAQUE_FD` memory, a compatible host-visible/coherent memory type, successful fixed-address shared mapping, and a bidirectional alias probe (including `mprotect`). The source explicitly treats FD aliasing as implementation-dependent; merely advertising `VK_KHR_external_memory_fd` is not sufficient.
- On the FD-alias route, the Vulkan driver's original mapping remains alive while the exported FD is mapped at the guest address. This is not equivalent to the placed-map route and must be tested for CPU/GPU visibility, dirty tracking, page protection, and resource lifetime on the actual Mali driver.
- `vka_addr()` has a strict single-segment contract. A proposed backend cannot simply return a host pointer: it must provide a Vulkan buffer and correct buffer offset (and device address where required), including for requests crossing segment boundaries.
- NVN virtual pools are a distinct path using sparse Vulkan buffers and physical-pool translations. A non-sparse or otherwise limited Mali driver may need a separate tested fallback; silently treating virtual addresses as ordinary guest addresses would be incorrect.
- The existing implementation already contains partial-placement, segment sharing/reference counts, holes, asynchronous give-back, dirty tracking, and queue/fence coordination. Replacing it wholesale before those invariants are covered by tests would be unsafe.

### Next implementation gate

Before changing C/C++ behavior on this branch:

1. Confirm the exact Mali startup diagnostics for `V.placed`, `V.fd_alias`, external-memory exportability, and the bidirectional alias probe.
2. Add or identify tests for alias visibility in both directions, page protection changes, pool reuse/finalization, partial guest release, and GPU completion before memory teardown.
3. Verify virtual-pool sparse capabilities independently.
4. Only then decide whether to enable the existing FD-alias route on Mali, improve its fallback, or implement another backend. Keep all new behavior capability-gated and leave the existing Adreno path unchanged.

No runtime backend or performance improvement is claimed by this audit. The next code change should be the smallest test/diagnostic addition that closes a specific gap, not a speculative memory-path rewrite.

## Sparse residency and texture-format audit (branch audit)

### Sparse image residency

The Android Vulkan path has two separate sparse mechanisms which must not be conflated:

- Sparse residency images are handled in `vka_tex.c` and `vka_sparse.c`. Device-level eligibility requires sparse binding, 2D image residency, the standard 2D block shape, strict non-resident reads, and a queue family with sparse binding. The readiness report exposes these checks and per-format sparse-image support.
- Even after device-level eligibility passes, each image is checked for its actual usage, format, dimensions, layers, mip levels, and NVN tile shape. `vks_new()` also refuses metadata aspects, more than four sparse memory requirements, non-standard tile sizes, or failure to create its sparse timeline. Those cases return to the caller, which creates a dense image instead.
- This is a safe image-level fallback, not proof that every sparse virtual memory pool is supported. `nvn_vpool.c` has its own guest virtual-pool/page-table translation. Its comments explicitly describe limitations for inconsistent physical mappings and host-page alignment; that path needs independent tests and must not be treated as equivalent to sparse image residency.
- Sparse tiles are bound through queued `vkQueueBindSparse` batches coordinated with queue submissions and a timeline semaphore. Disabling sparse residency can therefore change memory use substantially; it should remain capability-gated and should not be enabled or disabled globally based only on the GPU name.

### Texture formats

- `vka_tex_fmt.c` maps NVN formats to Vulkan formats, including BC1–BC7 and ASTC formats. A mapping in the table is only a candidate mapping; `fmt_of_slow()` checks the device's optimal-tiling features and rejects a format unless the required sampled-image or transfer-destination capability is present.
- When that check fails, the current code logs that the NVN format has no Vulkan format on the device and returns failure. The audited path does not establish a general BC-to-RGBA software decompression/transcoding fallback. Do not claim that unsupported BC formats are automatically converted.
- The readiness report currently records representative sparse formats (RGBA8, RGBA16F, BC1, BC6H, BC7, ASTC 4x4 and ASTC 8x8), their sampled/transfer-destination format support, and sparse-image properties. This is useful for triage but is not a complete inventory of every NVN texture format or every usage (for example, storage-image use).
- The user's earlier Pova 7 readiness report indicated BC compression was unavailable. That is a device-report observation, not a reason to remap BC formats to an arbitrary uncompressed format: block geometry, bytes per block, sRGB behavior, filtering, and shader-visible values must all be preserved by any conversion.
- Before implementing a conversion fallback, collect the actual NVN formats encountered in representative titles, distinguish sampled textures from render/storage targets, and measure CPU/GPU conversion time plus transient and resident memory. A blanket BC-to-RGBA conversion could increase memory use and upload bandwidth enough to worsen frame pacing on an 8 GB phone.

### Build and validation gate

The repository's current `.github/workflows/android-build.yml` push trigger lists only `main`; this feature branch will not automatically run that workflow on push. It does include `workflow_dispatch`, so a manual run can target the branch once the workflow is selected in GitHub Actions. No build or device test is claimed by this audit.

### Resulting implementation decision

No runtime code change is justified yet. The existing sparse-image fallback is already capability-checked, while sparse virtual-pool translation and unsupported texture-format handling have distinct correctness requirements. The next useful change should be driven by a concrete Pova 7 readiness report plus a reproducible game log identifying the first unsupported format or sparse path. Avoid adding a speculative texture transcoder or globally disabling sparse residency before that evidence exists.

## Device-log findings: TECNO Pova 7 / DreadOut 2

Source: user-provided Android log `010032B01C6F2000-20261226-014834.log`, build `peanuts-native-0.2.3`, runtime commit `60b62eacff3e`, game DreadOut 2 update 0.7. These are observations from this title/session, not a general benchmark for all Switch games.

### Driver and capability facts

- Runtime selected the custom `PanVK_faux123_universal_v2.0.0` driver (Mesa 26.3.0-devel, driver ID 20). The log explicitly warns that PanVK is not a conformant Vulkan implementation and is for testing. Do not treat this as the phone's stock Mali driver or as a validated production configuration.
- Device reports Mali-G615 MC2 and Vulkan 1.4.363.
- Guest placed-memory test passed: `guest placed memory: passed guest-buffer map/remap`. Device summary says `placed maps yes (range no, alignment 4096)`. This validates the ordinary placed map/remap probe, but range-based placed mapping is unavailable. It is not evidence that every guest memory workload is correct or optimal.
- Sparse binding, sparse residency buffers, 2D/3D sparse images and aliased sparse residency all report unavailable; sparse binding on queue family 0 is no. Standard 2D block shape is yes, but that alone does not enable sparse residency.
- Timeline signaling probe passed. Buffer device address, update-after-bind and display timing are reported available.
- ADPF graphics-pipeline session exists, but auto CPU/GPU controls and power-efficiency features report unavailable. GPU clock is not directly readable in this log.

### Observed performance and changing workload

- At frame 900: 60.4 game FPS / 60.4 presented; rolling 300-frame frame-time p50 16.64 ms, p95 20.55 ms, max 28.86 ms; GPU p50 11.69 ms and p95 13.65 ms. 148/300 frame intervals exceeded 16.7 ms, while the on-screen counter reported 300 frames and zero dropped.
- At frame 1200: frame-time p50 16.64 ms, p95 20.16 ms, max 29.70 ms; GPU p50 11.51 ms, p95 13.33 ms, max 15.32 ms. On-screen counter reported 296 frames and 2 dropped in that window.
- At frame 1500: 5.2 FPS / 5.2 presented; rolling frame-time p50 145.56 ms, p95 235.20 ms, max 1496.85 ms; GPU p50 138.11 ms and p95 204.15 ms, max 357.69 ms. This interval is GPU-bound in the recorded sample, not explained by guest pool placement (the cited frame windows report little or no placement work).
- Individual long frames later in the session include GPU times above 200 ms and hundreds of hybrid-pipeline draws. This suggests a major change in rendering workload/scene complexity or effects. The log alone does not identify the exact game feature or prove a driver defect.
- Pipeline creation is also a separate first-use stutter source: at frame 900, 14 graphics + 4 compute pipelines had been created; by frame 1500 the shader-parts report lists 131 newly encountered programs and background compilation activity. The pipeline cache was written at session end. A warm-cache repeat is needed to separate compilation stutter from sustained GPU load.

### Memory observations

- The log reports about 428 MiB combined placed pools, images and scratch in an early snapshot, and later 0.51 GiB of placed guest pools. This confirms that placed memory is being used.
- File-backed pool statistics report zero failures in the shown snapshot. The pool-placement timings in the later steady windows are near zero; therefore there is no evidence here that the placed-memory backend is the cause of the severe late-session GPU slowdown.
- Sparse tile blocks remain 0 MiB, consistent with sparse residency being unavailable. Do not try to force sparse features on this driver.
- The log shows 1080x2460 swapchain and 120.57 Hz display refresh, but panel pacing is measured around 60.18 Hz. Game target is 60 FPS. Upscaler is SGSR1 by default; frame generation is off.

### Next tuning and test order

1. Keep placed memory enabled; do not replace the backend based on this log. Range placement is unavailable, so preserve the existing alignment/capability guards.
2. Keep sparse paths capability-gated and use dense fallback. No sparse optimization should be enabled for this device/driver combination.
3. Do not add a blanket BC-to-RGBA transcoder or alter texture formats from this log alone. Capture the readiness format table and actual unsupported-format messages if texture support is suspected.
4. Repeat the same gameplay segment once with a warmed pipeline cache and once with the default cache. Compare frame-time and GPU p50/p95 around the heavy scene.
5. Test a lower internal render resolution/upscaler setting as a diagnostic. If GPU p50/p95 falls materially while CPU/replay timings remain similar, that supports a fill-rate/shader workload bottleneck. This is a test, not a guaranteed permanent setting.
6. Capture a short log around the first transition to the 5 FPS region, including the game scene/action and longframe lines. Compare GPU time, draw count, hybrid-pipeline draw count, render-target dimensions/formats, and shader/pipeline misses.

No runtime code change or performance gain is claimed from this log alone. The current priority is a reproducible GPU-bound scene test, not memory-backend replacement.

