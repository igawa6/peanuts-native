# DOOM Eternal (0100B1A00D8CE000): the rewriter's patches of this game's own builds. dm/tools/patch_nso.py loads every profile's patches.py and applies those of a
# module's NSO build ID; CUTS, OBS and FRAME_STEP as described there ("Registered patches"). Patches of Nintendo SDK module builds are in dm/tools/sdk_patches.py
CUTS = {
    # 1.15 (v983040) main: RenderSubmit worker handoff data races (main+0x3299040..+0x3299044 and main+0x32b6c8c..+0x32b6c90).
    # RenderSubmit executes fn(arg) (main+0x3298ff4), which at +0x3299040 calls g_jobSystem->SignalDone([x19+0x5b0]) to wake the producer thread, and only AFTER waking the producer
    # clears both [x19+0x5b0] (str xzr, [x19, #0x5b0] at +0x3299044) and [g_renderSubmitThread+0x60] (stp xzr, xzr, [x20] at +0x32b6c90). On faster Android SoCs at 60 fps, the producer
    # wakes on another core, writes the next job handle ([x19+0x5b0] at +0x32983b4) and (fn, arg) ([x8+0x60] at +0x32983d8), and calls SignalEvent([x8+0x70]) before RenderSubmit runs
    # those two trailing clears: clearing [x20] late zeroes the next callback and crashes on blr x8 (SIGSEGV pc=0, lr=main+0x32b6c90); clearing [x19+0x5b0] late zeroes the next job's
    # completion handle so the next iteration skips SignalDone and deadlocks main thread. Swapping each clear before its blr x8 eliminates both races (all call inputs are already loaded).
    '3aaa4d3e5a1a0f88aebdb473568ed36d': [
        (0x3299040, '00013fd6', '7fda02f9', 'RenderSubmit callback race: clear [x19+0x5b0] before SignalDone (str xzr, [x19, #0x5b0])'),
        (0x3299044, '7fda02f9', '00013fd6', 'RenderSubmit callback race: call SignalDone after clearing [x19+0x5b0] (blr x8)'),
        (0x32b6c8c, '00013fd6', '9f7e00a9', 'RenderSubmit loop race: clear [x20] before calling fn(arg) (stp xzr, xzr, [x20])'),
        (0x32b6c90, '9f7e00a9', '00013fd6', 'RenderSubmit loop race: call fn(arg) after clearing [x20] (blr x8)'),
    ],
}

# How general each patch is and could be (dm/tools/docs_patches.py "Binding", listed in docs/agents/game-patches.md): what, its binding now, the loosest it could have (goal),
# purpose, why; blocked or kept: why the gap stays open (cannot close yet, or left open on purpose); checked: what was checked on game files (else a judgement)
BINDING = [
    {'what': 'RenderSubmit handoff: clear job handle and (fn, arg) before signaling/calling', 'now': 'build', 'goal': 'game', 'purpose': 'race',
     'why': 'id Tech 7 worker handoff race in DOOM Eternal main; a function-matched rule could carry it over the game updates'},
]
