# Horizon Chase 2 (0100001019F6E000): the rewriter's patches of this game's own builds, keyed by the NSO build ID (dm/tools/patch_nso.py, "Registered patches").
# Patches of Nintendo SDK module builds are in dm/tools/sdk_patches.py.
CUTS = {
  # 1.6.9 (v524288) main. The host never loads the Epic Online Services SDK (nro_collect.py ONLINE_SDKS; hle_ro.c refuses rom:/nro/EOSSDK-Switch-Shipping.nro), so
  # Unreal's default online subsystem (EOSPlus) is not made, and the online subsystem module's LoadDefaultSubsystem (main+0x1195798) falls back to the subsystem
  # named L"NULL" (main+0x6c3c9f2), which this game does not link either: GetOnlineSubsystem gives null and its caller loads through it, ldr x8, [x0] at
  # main+0x14f71dc (a load from address 0 about 2.7 s after start, seen in an earlier port of this game). The fallback name becomes L"Switch" (Unreal's
  # FOnlineSubsystemSwitch, which the game links), taken from the literal L"Switch.OnScreenMessages" at main+0x6c2d862 with a length of 6.
  # Words checked against the original main NSO (disassembly, 2026-12-02).
  'e13f632fc2a66eebf39cb8e1a57fa417': [
    (0x1195798, '20d502f0', 'c0d40290', 'adrp x0, #0x6c3c000 (L"NULL") -> adrp x0, #0x6c2d000 (L"Switch.OnScreenMessages")'),
    (0x119579c, '00c82791', '00882191', 'add x0, x0, #0x9f2 -> add x0, x0, #0x862: the online subsystem fallback name L"Switch"'),
    (0x11957a0, '81008052', 'c1008052', 'mov w1, #4 -> mov w1, #6: the name\'s length'),
    # The game sizes its window and views only by nn::oe::GetDefaultDisplayResolution(int *w, int *h), through its import stub at main+0x55010f0 (adrp x16 /
    # ldr x17, [x16, #0x820] / add x16, x16, #0x820 / br x17; GOT slot main+0x7ce9820, loaded nowhere else). The stub moves up one word: its first word becomes
    # movz x8, #1920 (x8 is a scratch register; the call clobbers it anyway), then the same adrp (same page) and ldr, then br x17, so the host still answers as
    # shipped (hle_oe.c: 1920x1080 docked, 1280x720 handheld) without the add, which only a lazy binder reads. game.tsv's Full screen option (DM_HC2_WIDESCREEN)
    # writes movk x8, #1080, lsl #32 / str x8, [x0] / ret over the last three words: a constant 1920x1080 in both modes. The MOVZ is there either way, so the
    # aspect_plan width_movz row (Display > Fill) always finds its word. Callers: 13 bl, at main+0x1ac6cc0, 0x233372c, 0x2333ccc, 0x2333fc8, 0x2334324,
    # 0x2335938, 0x2337294, 0x2456abc, 0x4357d40, 0x4359f6c, 0x43ad788, 0x44dbd64 and 0x4ac4b0c; no other branch into the stub and no address-taken reference.
    # Each passes x0 = x8 | 8 and x1 = x8 | 0xc of a 16-byte-aligned stack rect (x8 = sp, sp + 0x590, or x29 - 0x10 / 0x20 / 0x30), so x1 = x0 + 4 at all 13 and
    # the option's single 64-bit store writes both. 12 of them zero the rect first; 11 read the pair back with one ldpsw, 0x2337294 with ldursw and 0x4359f6c
    # with ldrsw. Words checked against the original main NSO (disassembly, 2026-12-02 and 2026-12-03).
    (0x55010f0, '503f0190', '08f080d2', 'adrp x16, #0x7ce9000 -> movz x8, #0x780: the width 1920, read only with Full screen on (aspect_plan width_movz)'),
    (0x55010f4, '111244f9', '503f0190', 'ldr x17, [x16, #0x820] -> adrp x16, #0x7ce9000 (the same page)'),
    (0x55010f8, '10822091', '111244f9', 'add x16, x16, #0x820 -> ldr x17, [x16, #0x820]: the GOT slot of nn::oe::GetDefaultDisplayResolution'),
  ],
}
BINDING = [
    {'what': 'Online subsystem fallback without EOS: the default subsystem name NULL becomes Switch', 'now': 'build', 'goal': 'engine', 'purpose': 'runtime',
     'why': "Unreal 4's OnlineSubsystem module falls back to the Null subsystem by the name L\"NULL\"; a game that links no Null subsystem and whose EOS platform the host refuses gets none: the fallback's adrp/add/mov could be found by that literal"},
    {'what': "Default display resolution as one MOVZ: the OE import stub moves up one word for a MOVZ of 1920, which the Full screen option's words make the answer, so Display > Fill can give the screen's shape", 'now': 'build', 'goal': 'host', 'purpose': 'rendering',
     'why': "the game's window and views take their size only from nn::oe::GetDefaultDisplayResolution, which the host answers with a fixed 16:9 size; an aspect_plan row needs a 16:9 width in the game's own code, there with the option on or off",
     'kept': 'a host answer of 1080 times the picture shape (hle_oe.c) would serve any game sized by this call, but is a host change of its own; this profile-only cut needs no host or launcher change',
     'checked': 'original main 1.6.9: 13 callers, all with x1 = x0 + 4, no other reference to the stub or its GOT slot (2026-12-02)'},
]
