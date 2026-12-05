# Avatar Legends: The Fighting Game (0100CBB027BA4000): the rewriter's patches of this game's own builds, keyed by the NSO build ID (dm/tools/patch_nso.py, "Registered patches").
# Patches of Nintendo SDK module builds are in dm/tools/sdk_patches.py.
CUTS = {
  # 1.0.5 (v327680) main. At startup the game lists rom:/nro/, registers .nrr/Main.nrr with nn::ro::RegisterModuleInfo (main+0x1e5894) and aborts with
  # Result 0x216 (return address main+0x1e5ac0) when that fails. Main.nrr registers only the Epic Online Services SDK (nro/EOSSDK-Switch-Shipping.nro), which
  # the host never loads (nro_collect.py ONLINE_SDKS; hle_ro.c refuses an NRR that registers only online SDKs), and the load loop already skips the four KITT
  # NROs. The cut takes the game's own empty-list branch (b.eq main+0x1e59fc, after cmp of the list's begin and end) unconditionally, so it registers and loads
  # nothing; EOS_Initialize then fails as on any offline start and the game plays offline. Taken from nxnative's first profile of this build (the same cut);
  # words checked against the original main NSO (disassembly, 2026-12-04).
  '111d0adc8f904c29add1110587c9a0d6': [
    (0x1e5780, 'e0130054', '9f000014', 'b.eq #0x1e59fc -> b #0x1e59fc: take the empty NRO list branch, so the EOS-only Main.nrr is never registered'),
  ],
}

BINDING = [
  {'what': 'skip NRO registration and loading at startup (EOS only)',
   'now': 'build', 'goal': 'build', 'purpose': 'runtime',
   'why': 'the cut relies on the startup code of this main and on the NRO and NRR contents of this update',
   'checked': '1.0.5: Main.nrr registers only EOS; the startup load loop excludes all four KITT modules'},
]
