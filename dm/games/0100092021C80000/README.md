<!-- PEANUTS: new profile (not in Banana Native) -->
# Tomb Raider: Definitive Edition (`0100092021C80000`)

Update `v65536`, SDK 19. Crystal Dynamics' Foundation engine on **NVN**, with TAFS v3 / DRM v22 / CDRM `.tiger` archives (`Priority0.000.tiger`–`Priority0.004.tiger`) and NROs (`nro/kitt-Switch-shipping.nro`, `nro/kitt_support-Switch-shipping.nro`). The ExeFS loads `main` and `subsdk1` (without a separate `sdk` module).

## Profile notes

- `depth_mode	zero`: depth convention for this title.
- `push_desc_qcom_old	off`: disables push descriptors for draw and compute layouts on Qualcomm drivers before `512.800` (Turnip and newer Qualcomm drivers keep push descriptors).
- `shader_files.tsv`: targets `Priority0.000.tiger`–`Priority0.004.tiger` and the two NROs in `nro/` for targeted shader splitting (requires the TAFS v3 `.tiger` reader in `shader_split.py` / `tiger_reader.py`).
