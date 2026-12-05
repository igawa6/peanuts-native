# METAL GEAR SOLID 4: Guns of the Patriots (0100D0B01C4F4002, program 2 of the Master Collection's application 0100D0B01C4F4000): the rewriter's patches of this game's own builds. dm/tools/patch_nso.py loads every profile's patches.py and applies those of a module's NSO build ID;
# CUTS as described there ("Registered patches"). Patches of Nintendo SDK module builds are in dm/tools/sdk_patches.py
CUTS = {
  # 60 fps. The engine's frame limit getter (main+0x114474, cached in main+0x14987d8) reads the config key of its platform: FPSLimiter.FPS_PC / FPS_PS5 / FPS_XSX / FPS_XSS are 60 in config/mgs4.scalability*.ini, and the Switch's
  # FPSLimiter.FPS_NX is 30, which the game returns when it is set (the value) and also when it is empty (the constant 30 at main+0x114554). The engine has a 60 fps mode on the other platforms (the logic steps by time), so the Switch
  # path now always returns 60 (mov w0,#0x3c) instead of reading the ini: the file stays the player's own. The rate the game runs at is then the host's frame limit (profile fps_limit, the launcher's 60 / 30 choice) with
  # present_interval display: the game asks for present interval 2 on the Switch whatever the limiter says. WORKAROUND on a console constant; the logic's speed at 60 in every scene is not verified beyond the opening, the first
  # scenes and the menus (tested on the phone 2026-12-02)
  '3e7443aca182388f98e13069311fb51f': [
    (0x114550, '200b0036', '1f2003d5', 'engine frame limit getter, Switch path: tbz w0,#0 (the ini value is set) → nop (fall through to the constant)'),
    (0x114554, 'c0038052', '80078052', 'engine frame limit getter, Switch path: mov w0,#0x1e (30 fps) → mov w0,#0x3c (60 fps)'),
  ],
}

# How general each patch is and could be (dm/tools/docs_patches.py "Binding", listed in docs/agents/game-patches.md): what, its binding now, the loosest it could have (goal),
# purpose, why; blocked or kept: why the gap stays open (cannot close yet, or left open on purpose); checked: what was checked on game files (else a judgement)
BINDING = [
    {'what': "the engine's frame limit getter returning 60 on the Switch path", 'now': 'build', 'goal': 'build', 'purpose': 'frame rate',
     'checked': 'main 3e7443aca182388f98e13069311fb51f: the getter (platform switch, FPSLimiter.FPS_* keys, the 30 and 60 constants) found by disassembly; config/mgs4.scalability*.ini read',
     'why': "the getter's keys and constants are this game's own; the other platforms' keys already say 60; the logic at 60 is checked on the opening, the menus and the first scenes only"},
]
