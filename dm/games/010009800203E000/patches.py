# WWE 2K18 (010009800203E000): the rewriter's patches of this game's own builds. dm/tools/patch_nso.py loads every profile's patches.py and applies those of a module's NSO build ID;
# VARIANT_CUTS as described there ("Registered patches"). Patches of Nintendo SDK module builds are in dm/tools/sdk_patches.py
_MAIN_V327680 = 'deee18d307c816345c72621aefb5b15d'

VARIANT_CUTS = {
  # The 60 fps variant (game.tsv `variant 60 main 60fps`: the frame limit list's 60 starts it, with one frame a display tick). The game counts frames: with presents on every
  # tick and nothing else changed it ran twice as fast (the first cutscene on an AYN Odin3). Its engine has a 60 fps mode of its own: main+0xeeb688(fps) raises fps below 30 to 30
  # (cmp w0,#30; mov w8,#30; csel w8,w8,w0,lo) and picks 25, 30, 50 or 60 through a jump table (main+0x2240178), each case filling the frame-rate object at GOT main+0x3016990:
  # +8 the rate (int), +0x1c the step (1/30 or 1/60), +0x20 the rate (float), +0x3c / +0x40 the frame multiplier and its inverse (2.0 / 0.5 at 30, 1.0 / 1.0 at 60). Its four
  # callers (main+0x13d7a8, +0x15c338, +0xd0152c, +0xd04adc) pass 0 or 30, so the Switch always runs the 30 case. The csel becomes mov w8,#60: every call takes the 60 case.
  # The game's own present interval (2, a constant at main+0xf3b1f4, nvnWindowBuilderSetPresentInterval) is left alone: the variant presents every tick instead.
  # That cut alone still ran twice as fast (Odin3, the variant at 59 fps): the game moves between rates itself. main+0xeeb634 drops a rate of 50 or 60 back to 30 (step 1/30,
  # multiplier 2.0; 16 callers), main+0xeeb7d4 raises 30 to 60 (29 callers), and main+0xeeb90c (one caller, main+0x9a575c, a config of rate 30) sets the object from a config
  # with the same raise to 30 (its csel at +0xeeb960). The drop returns at once and the config's rate is held at 60 too, so the object stays at its 60 case
  '60': {_MAIN_V327680: [
    (0xeeb690, '0831801a', '88078052', 'frame rate: csel w8,w8,w0,lo (30 or the rate asked) → mov w8,#60 (the engine\'s 60 fps case: step 1/60, frame multiplier 1.0)'),
    (0xeeb960, '4a31891a', '8a078052', 'frame rate from a config: csel w10,w10,w9,lo (30 or the config\'s rate) → mov w10,#60 (the same 60 case)'),
    (0xeeb634, '480901f0', 'c0035fd6', 'frame rate drop to 30 (a rate of 50 or 60 back to 30, step 1/30): adrp → ret, the rate stays at 60'),
  ]},
}

# How general each patch is and could be (dm/tools/docs_patches.py "Binding", listed in docs/agents/game-patches.md): what, its binding now, the loosest it could have (goal),
# purpose, why; blocked or kept: why the gap stays open (cannot close yet, or left open on purpose); checked: what was checked on game files (else a judgement)
BINDING = [
    {'what': "WWE 2K18's 60 fps variant: the engine's frame rate held at its 60 case (both setters, and its drop to 30 returns at once)", 'now': 'build', 'goal': 'game', 'purpose': 'frame rate',
     'why': "the game's own frame-rate object and setter; one build on hand"},
]
