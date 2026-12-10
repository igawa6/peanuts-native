# WWE 2K18 (010009800203E000): the rewriter's patches of this game's own builds. dm/tools/patch_nso.py loads every profile's patches.py and applies those of a module's NSO build ID;
# VARIANT_STUBS as described there ("Registered patches"). The variant's cuts and the bindings are rows in patches.tsv; Nintendo SDK module builds' are in dm/tools/sdk_patches.py
_MAIN_V327680 = 'deee18d307c816345c72621aefb5b15d'

# The 60 fps variant's game speed at a frame rate under 60: the game steps its world by the frame-rate object's multiplier (+0x3c, read in 483 places) and rate (+0x20, 218
# places), both fixed at the 60 case, so 44 fps ran at 44/60 of the game's speed (Odin3, matches). Once a present (main+0xf3d490, the one caller of nvnQueuePresentTexture's
# pointer at GOT main+0x3025128; its epilogue's ldp at +0xf3d540) a stub takes the guest counter's ticks since the last present (kept in the object's +0x30, which the game
# zeroes at its config setter and never reads), as seconds held to 1/60..1/20, halves its distance from the last step (+0x1c) and writes the step, the rate (1/step), the
# multiplier (step * 60) and its inverse, at any rate the game set; the rate's int (+8) is the game's own. Held at 60 by a third cut (main+0xeeb634 → ret) instead of the stub,
# the game ran at 44 to 49 fps and as slowly (Odin3). Open: with the variant the game sometimes never leaves the loading screen before an entrance (4 runs of 9 on an Odin3,
# with and without the stub and that cut); its Bink thread waits for a second movie frame the game never hands it (README.md, Open)
_STEP_BODY = (0xd503201f, 0xd503201f, 0xd503201f, 0xb940314c, 0xb9003149, 0x3400056c, 0x4b0c012c, 0x1e230180, 0x528f800d, 0x72a9724d, 0x1e2701a1, 0x1e211800,
              0x5291112d, 0x72a7910d, 0x1e2701a2, 0x1e224800, 0x529999ad, 0x72a7a98d, 0x1e2701a3, 0x1e235800, 0xbd401d41, 0x1e213802, 0x1e2c1003, 0x1f030440,
              0x5287b96d, 0x72a791ad, 0x1e2701a4, 0x1e242000, 0x5400014c, 0x5291112d, 0x72a7910d, 0xb9001d4d, 0x52a84e0d, 0xb900214d, 0x52a7f00d, 0xb9003d4d,
              0xb900414d, 0x1400000b, 0x52a84e0d, 0x1e2701a4, 0x1e240805, 0x1e2e1006, 0x1e2518c7, 0x1e2018c3, 0xbd001d40, 0xbd002143, 0xbd003d45, 0xbd004147)
# nop x3 (the step follows the frame time at any rate, the 60 case's or not); ldr w12,[x10,#0x30]; str w9,[x10,#0x30]; cbz w12,end; sub w12,w9,w12; ucvtf s0,w12; s1 = 19.2e6; fdiv s0,s0,s1;
# fmax s0,s0,1/60; fmin s0,s0,1/20; ldr s1,[x10,#0x1c]; s0 = s1 + (s0 - s1) * 0.5; a step of 1/58 or less writes the 60 case's own words (step 0x3c888889, rate 60.0,
# multiplier and inverse 1.0: a loading screen waited forever on the near-60 floats, Odin3); else s5 = s0 * 60; s7 = 1 / s5; s3 = 1 / s0; str s0 +0x1c, s3 +0x20,
# s5 +0x3c, s7 +0x40; end:


def _step_by_frame_time(ctx):
    from nso_asm import ADRP, LDRX, B
    site = 0xf3d540
    ctx.site(site, 'fd7b43a9')   # ldp x29,x30,[sp,#0x30]: the present's epilogue (x8-x17 and s0-s7 are dead there)
    start = ctx.here()
    ctx.counter(9, site)   # x9 = the guest counter (19.2 MHz)
    ctx.emit(ADRP(10, ctx.here(), 0x3016000)); ctx.emit(LDRX(10, 10, 0x990 // 8))   # x10 = the frame-rate object (GOT main+0x3016990)
    for w in _STEP_BODY: ctx.emit(w)
    ctx.emit(0xa9437bfd)   # ldp x29,x30,[sp,#0x30]
    ctx.emit(B(ctx.here(), site + 4))
    ctx.put(site, [B(site, start)], 'game speed by the frame time: the present\'s epilogue → the step stub')


VARIANT_STUBS = {'60': {_MAIN_V327680: _step_by_frame_time}}
