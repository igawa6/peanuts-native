# DAEMON X MACHINA (0100B6400CA56000): the rewriter's patches of this game's own builds. dm/tools/patch_nso.py loads every profile's patches.py and applies those of a module's NSO build ID;
# CUTS as described there ("Registered patches"). Patches of Nintendo SDK module builds are in dm/tools/sdk_patches.py
CUTS = {
  # DAEMON X MACHINA 1.4.2 (v786432) main: the game's own start-up console commands cap it at 30 fps. The function at main+0xf1d730 (called as the game's level and logo flow begins) runs three
  # commands through the world's Exec (vtable +0xc00): "t.MaxFPS 30" (the UTF-16 literal at main+0x61038ec), "TTL SetAudioDeviceOutputVolume 1" and "r.RenderTargetPoolMin 200".
  # This build is Unreal Engine 4.16 (pak version 5): the rewriter's console-variable finder (dm/tools/ue_cvar.py) does not find t.MaxFPS in it, so the host cannot write the limit; the literal's
  # "30" (UTF-16 at +0x12, 0x33 0x00 0x30 0x00, a whole word pair) becomes "60": the same command with 60. The game presents with interval 1 already (nvn.SyncInterval 1), so nothing else changes.
  '937209e79e2e0e5ddcaf0bb2505e90c8': [
    (0x61038fe, '33003000', '36003000', 'the start-up command "t.MaxFPS 30" (UTF-16 literal at main+0x61038ec) → "t.MaxFPS 60"'),
  ],
}

# How general each patch is and could be (dm/tools/docs_patches.py "Binding", listed in docs/agents/game-patches.md): what, its binding now, the loosest it could have (goal),
# purpose, why; blocked or kept: why the gap stays open (cannot close yet, or left open on purpose); checked: what was checked on game files (else a judgement)
BINDING = [
    {'what': 'the start-up command "t.MaxFPS 30" read as 60', 'now': 'build', 'goal': 'engine', 'purpose': 'frame rate',
     'checked': 'main 937209e79e2e0e5ddcaf0bb2505e90c8 (1.4.2): the literal and its one reference (main+0xf1d794) in the start-up function, found by disassembly',
     'why': "an Unreal Engine 4 game that runs a console command string at start-up can be found by its literal in any build; the value is this game's choice (its start-up command, which the rewriter's console-variable finder does not see in UE 4.16)",
     'blocked': 'the console-variable finder (ue_cvar.py) would need this build\'s registration pattern; one build on hand'},
]
