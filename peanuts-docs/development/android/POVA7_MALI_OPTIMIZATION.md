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
