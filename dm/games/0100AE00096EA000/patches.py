"""Use the live 30 fps cap to correct menu transitions in 1.0.1."""
from nso_asm import ADRP, B, BEQ

_MAIN = '815a2c19d176789688ff33ea875c26c5'


def _menu_timing(ctx):
    # This is a UI hook, not an engine frame step. Do not change present pacing.
    ctx.limit_only = 1
    here, emit = ctx.here, ctx.emit

    def patch(off, original, why):
        ctx.site(off, original)
        ctx.put(off, [B(off, here())], why)

    def back(off):
        emit(B(here(), off))

    # [sp+0xc] is unused by the function. Sample the cap once per call so a
    # concurrent cap change cannot split the opening dispatch and its increment.
    patch(0x33e680, 'f30300aa', 'pause menu: initialize the per-update cap flag')
    emit(0xaa0003f3)                              # mov x19,x0 (original)
    emit(0xb9000fff)                              # str wzr,[sp,#0xc]
    back(0x33e684)

    patch(0x33e6a4, '200140bd', 'pause menu: use two animation frames only at a selected 30 fps limit')
    a = here()
    emit(ADRP(16, a, ctx.state))
    emit(0xb9400210)                              # ldr w16,[x16]
    emit(0x71007a1f)                              # cmp w16,#30
    emit(BEQ(here(), a + 24))
    emit(0xbd400120)                              # ldr s0,[x9] (original)
    back(0x33e6a8)
    emit(0x52800030)                              # mov w16,#1
    emit(0xb9000ff0)                              # str w16,[sp,#0xc]
    emit(0x1e201000)                              # fmov s0,#2.0
    back(0x33e6a8)

    # Each element starts at an even counter value. At 30, process the next
    # even value if the cap changed while the counter was odd. Do not write it
    # back yet: the last element can change states and reset the counter.
    patch(0x33e70c, '686a68b8', 'pause menu: dispatch the next element without skipping an event')
    a = here()
    emit(0xb8686a68)                              # ldr w8,[x19,x8] (original)
    emit(0xb9400ff0)                              # ldr w16,[sp,#0xc]
    emit(0x34000090)                              # cbz w16,a+24
    emit(0x37f80068)                              # tbnz w8,#31,a+24
    emit(0x11000508)                              # add w8,w8,#1
    emit(0x121f7908)                              # and w8,w8,#0xfffffffe
    back(0x33e710)

    # If state 1 continues, the next count is two beyond the count just
    # dispatched. Other states, including the reset into state 5, keep +1.
    patch(0x33ed20, '29050011', 'pause menu: advance the opening sequence by two ticks at 30 fps')
    a = here()
    emit(0xb9400ff0)                              # ldr w16,[sp,#0xc]
    emit(0x340000f0)                              # cbz w16,a+32
    emit(0xb968ce70)                              # ldr w16,[x19,#0x28cc]
    emit(0x7100061f)                              # cmp w16,#1
    emit(0x54000081)                              # b.ne a+32
    emit(0x11000d29)                              # add w9,w9,#3
    emit(0x121f7929)                              # and w9,w9,#0xfffffffe
    back(0x33ed24)
    emit(0x11000529)                              # add w9,w9,#1 (original)
    back(0x33ed24)

    # Experiment: hook the shared layout animation group instead of individual
    # menu callers. HUD groups also use it. This is not the game clock.
    # The routine forwards s0 unchanged to child groups. Map exactly 1.0 to
    # 2.0 so a child cannot double an already corrected step. Keep other steps.
    patch(0x5d5b30, 'e80f1dfc', 'experimental shared layout animation: correct the one-frame step at 30 fps')
    layout = here()
    emit(ADRP(16, layout, ctx.state))
    emit(0xb9400210)                              # ldr w16,[x16]
    emit(0x71007a1f)                              # cmp w16,#30
    emit(BEQ(here(), layout + 36) | 1)             # b.ne tail
    emit(0x1e260010)                              # fmov w16,s0
    emit(0x52a7f011)                              # movz w17,#0x3f80,lsl #16 (1.0f bits)
    emit(0x6b11021f)                              # cmp w16,w17
    emit(BEQ(here(), layout + 36) | 1)             # b.ne tail
    emit(0x1e201000)                              # fmov s0,#2.0
    emit(0xfc1d0fe8)                              # str d8,[sp,#-0x30]! (original)
    back(0x5d5b34)

    # Adventure map cursor position interpolates from the previous tile to the
    # target using elapsed ticks (+0x2c4) / duration (+0x2c8). The original
    # update finishes on >= duration and resets both fields before drawing, so
    # advancing by two cannot skip the end of an odd-duration move.
    patch(0x2a0dd8, '08050011', 'Adventure map: advance tile cursor movement by two ticks at 30 fps')
    cursor = here()
    emit(ADRP(16, cursor, ctx.state))
    emit(0xb9400210)                              # ldr w16,[x16]
    emit(0x71007a1f)                              # cmp w16,#30
    emit(0x11000508)                              # add w8,w8,#1 (original)
    emit(BEQ(here(), cursor + 24) | 1)             # b.ne tail
    emit(0x11000508)                              # add w8,w8,#1
    back(0x2a0ddc)


FRAME_STEP = {_MAIN: _menu_timing}
BINDING = [
    {'what': 'Hyrule Warriors: Definitive Edition live 30 fps menu timing', 'now': 'build', 'goal': 'build',
     'purpose': 'frame rate', 'why': 'the menu state machine, stack layout, animation routine and cursor timer are specific to the reviewed 1.0.1 executable'},
]
