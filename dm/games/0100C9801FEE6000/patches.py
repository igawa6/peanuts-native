# Yakuza Kiwami (0100C9801FEE6000): the rewriter's patches of this game's own builds. dm/tools/patch_nso.py loads every profile's patches.py and applies those of a module's NSO build ID;
# CUTS, OBS and FRAME_STEP as described there ("Registered patches"). Patches of Nintendo SDK module builds are in dm/tools/sdk_patches.py
CUTS = {
  # Yakuza Kiwami 1.01 (v65536) main: play at 60 fps, cutscenes at 30, as the PC version does.
  # Every frame the sequence manager (main+0x2857b0) asks for the automatic present interval (main+0x4d6fc with -1), which its hook main+0x359300 takes from the top of
  # the manager's interval request stack (manager = [main+0x25986f0]; +0xc the top, +0x10 its index, +0x14 the stack; bit 31 marks a request of the sequence system):
  # the interval is the top's value, at least 1. Read on the phone (DM_CTL peek): streets and fights index 1, top 0x80000002; a story cutscene index 2, top 0x80000002;
  # a minigame index 2, top 2 (no bit 31); menus and pause 1. So 2 is asked for in play as well as in cutscenes.
  # The cut keeps the hook's own value only for a sequence request of 2 or more stacked above the base (index 2 or more, bit 31: the cutscenes) and returns 1 otherwise.
  # The logic steps by a frame time in a global (main+0x25a1d60, about 330 readers), so play keeps its speed at 60 (README.md, Frame rate).
  # A null manager (boot) returns 2 as before, through the same two instructions at main+0x350858.
  'ae90fd64e7b2fe1e86ac87f8b3ee4592': [
    (0x359304, '08c11b91', '087943f9', 'interval hook: the manager pointer in one load (ldr x8, [x8, #0x6f0])'),
    (0x359308, '080140f9', '88aafbb4', 'interval hook: a null manager returns 2 through main+0x350858 (mov w0, #2; ret)'),
    (0x35930c, 'c80000b4', '08a54129', 'interval hook: the top and its index (ldp w8, w9, [x8, #0xc])'),
    (0x359310, '080d40b9', '1f751f72', 'interval hook: a value of 2 or more (tst w8, #0x7ffffffe)'),
    (0x359314, '09790012', '2419417a', 'interval hook: stacked above the base (ccmp w9, #1, #4, ne)'),
    (0x359318, '1f751f72', '04c9407a', 'interval hook: asked by the sequence system, bit 31 (ccmp w8, #0, #4, gt)'),
    (0x35931c, '20159f1a', '09790012', 'interval hook: the value (and w9, w8, #0x7fffffff)'),
    (0x359320, 'c0035fd6', '20b59f1a', 'interval hook: the value for a cutscene, else 1 (csinc w0, w9, wzr, lt)'),
    (0x359324, '40008052', 'c0035fd6', 'interval hook: ret'),
  ],
}

# How general each patch is and could be (dm/tools/docs_patches.py "Binding", listed in docs/agents/game-patches.md): what, its binding now, the loosest it could have (goal),
# purpose, why; blocked or kept: why the gap stays open (cannot close yet, or left open on purpose); checked: what was checked on game files (else a judgement)
BINDING = [
    {'what': "Yakuza Kiwami's interval hook: 1 but for the cutscenes' requests", 'now': 'build', 'goal': 'build', 'purpose': 'frame rate',
     'why': "the hook and the sequence manager's stack layout are this build's code; other RGG Studio games of this engine would need their own reading",
     'checked': 'the stack read on the phone in streets, fights, a minigame and a story cutscene (DM_CTL peek)'},
]
