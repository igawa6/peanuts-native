# Atelier Yumia: The Alchemist of Memories & the Envisioned Land

- **Status**: Provisional (pending on-device testing)
- **Tested on**: Poco F7 (Snapdragon 8s Gen 4 / Adreno 825) — pending run
- **Builds**: `v917504` (`1.7.0`)
- **Open**: On-device boot, frame-time verification, and system/Turnip driver runs

## Notes

- Engine: Gust's engine on Koei Tecmo's KTGL, NVN, SDK 18.3.2.
- Shaders: 27,510 extracted (`motor` 27,286, `main` 154, `master` 70; 22,844 pixel, 3,306 vertex, 1,358 compute, 2 geometry).
- Memory: 39-bit address space, 16 MB system resource (`sys_resource 0x1000000`), `mem_reserve 0x140000000`, `mem_alias 0x118000000`.
