# PEANUTS: OCTOPATH TRAVELER (010057D006492000) 1.0.5 (v327680), main 67dacc049ceee8585b1583336c565b43.
# Fixes party-follower 2-frame jitter/ghosting above 30 fps (40/45/60/90/120 fps):
# 1. AKSPartyManager::Tick (main+0x1bb64, +0x1bbf8) previously gated player history recording to
#    LocationTimeMax (1/30 s) and FollowDistance (5.0 units). Removing the 30 Hz gate and setting
#    the distance threshold to 0.0 records every moving frame (still skips when idle: dist <= 0.0).
# 2. AKSPartyManager history lookups (main+0x1c184 GetLocationHistory, +0x1c1ec GetLocationHistoryIndex,
#    +0x1c214 GetLocationHistoryOffset) scale the offset by max(1.0, t.MaxFPS / 30.0) clamped to 127
#    (Capacity - 1) so follower spacing matches 30 fps at any cap without wrapping the 128-entry ring.
# 3. KSPartyCharacter::UpdateFollow (Blueprint bytecode, 3417 bytes in RAM) has its own hardcoded
#    UpdateTime = 1.0f / 30.0f throttle. Hooking UObject::CallFunction's Blueprint dispatch (main+0x44d160)
#    patches that single 1.0f -> 0.0f once on first call so followers update every frame.

_BUILD_105 = '67dacc049ceee8585b1583336c565b43'

CUTS = {
    _BUILD_105: [
        (0x1bb64, '45070054', '1f2003d5', 'AKSPartyManager::Tick: remove 1/30 s LocationTimeMax gate (b.pl -> nop)'),
        (0x1bbf8, '2108221e', 'e103271e', 'AKSPartyManager::Tick: FollowDistance threshold -> 0.0f so every moving frame records (fmul -> fmov wzr)'),
    ],
}


def _b(pc, tgt):
    return 0x14000000 | (((tgt - pc) // 4) & 0x03ffffff)


def _bcond(pc, tgt, cond):
    return 0x54000000 | ((((tgt - pc) // 4) & 0x7ffff) << 5) | cond


def _cbz64(pc, tgt, rt):
    return 0xb4000000 | ((((tgt - pc) // 4) & 0x7ffff) << 5) | rt


def _adrp(pc, tgt_page, rd):
    imm = (tgt_page - (pc & ~0xfff)) >> 12
    return 0x90000000 | ((imm & 3) << 29) | (((imm >> 2) & 0x7ffff) << 5) | rd


def party_follow_stubs(ctx):
    # Shared helper: scale w1 by max(1.0f, t.MaxFPS / 30.0f), clamped to 127 (ring Capacity - 1).
    # Preserves LR/stack; caller passes return address in x11; uses x9, s0, s1.
    scale_fn = ctx.here()
    ctx.emit(_adrp(ctx.here(), 0x50b5000, 9))
    ctx.emit(0xbd400000 | ((0x698 // 4) << 10) | (9 << 5) | 0)   # ldr s0, [x9, #0x698] (t.MaxFPS)
    ctx.emit(0x52a00000 | (0x41f0 << 5) | 9)                     # movz w9, #0x41f0, lsl #16 (30.0f)
    ctx.emit(0x1e270121)                                         # fmov s1, w9
    ctx.emit(0x1e211800)                                         # fdiv s0, s0, s1
    ctx.emit(0x1e2e1001)                                         # fmov s1, #1.0
    ctx.emit(0x1e214800)                                         # fmaxnm s0, s0, s1
    ctx.emit(0x1e220021)                                         # scvtf s1, w1
    ctx.emit(0x1e200821)                                         # fmul s1, s1, s0
    ctx.emit(0x1e240021)                                         # fcvtas w1, s1
    ctx.emit(0x7101fc3f)                                         # cmp w1, #127
    ctx.emit(0x52800fe9)                                         # movz w9, #127
    ctx.emit(0x1a81c121)                                         # csel w1, w9, w1, gt
    ctx.emit(0xd61f0160)                                         # br x11

    for off, orig_hex, orig_word, why in (
        (0x1c184, '085c44b9', 0xb9445c08, 'AKSPartyManager::GetLocationHistory: scale offset by t.MaxFPS/30 (clamped <=127)'),
        (0x1c1ec, '085c44b9', 0xb9445c08, 'AKSPartyManager::GetLocationHistoryIndex: scale offset by t.MaxFPS/30 (clamped <=127)'),
        (0x1c214, '0a5844b9', 0xb944580a, 'AKSPartyManager::GetLocationHistoryOffset: scale offset by t.MaxFPS/30 (clamped <=127)'),
    ):
        ctx.site(off, orig_hex)
        st = ctx.here()
        ctx.emit(0x1000004b)                                     # adr x11, +8
        ctx.emit(_b(ctx.here(), scale_fn))
        ctx.emit(orig_word)
        ctx.emit(_b(ctx.here(), off + 4))
        ctx.put(off, [_b(off, st)], why)

    # UObject::CallFunction Blueprint dispatch (main+0x44d160): x19 = UFunction*.
    # When Script.Num == 3417 (KSPartyCharacter::UpdateFollow), patch Divide_FloatFloat(1.0f, 30.0f) -> 0.0f once.
    ctx.site(0x44d160, '685240b9')
    st_bp = ctx.here()
    words = []
    def emit_bp(w): words.append(w)
    def here_bp(): return st_bp + len(words) * 4

    emit_bp(0xb9405268)                                          # ldr w8, [x19, #80] (Script.Num)
    emit_bp(0x52800000 | (0x0d59 << 5) | 10)                     # movz w10, #3417
    emit_bp(0x6b0a011f)                                          # cmp w8, w10
    i_ne_done = len(words); emit_bp(0)
    emit_bp(0xf940266a)                                          # ldr x10, [x19, #72] (Script.Data)
    i_cbz_done = len(words); emit_bp(0)
    emit_bp(0x5280000b)                                          # movz w11, #0
    emit_bp(0x52a00000 | (0x3f80 << 5) | 13)                     # movz w13, #0x3f80, lsl #16 (1.0f)
    emit_bp(0x52a00000 | (0x41f0 << 5) | 14)                     # movz w14, #0x41f0, lsl #16 (30.0f)
    loop_pc = here_bp()
    emit_bp(0x386b694c)                                          # ldrb w12, [x10, x11]
    emit_bp(0x7100799f)                                          # cmp w12, #0x1e
    i_ne1 = len(words); emit_bp(0)
    emit_bp(0x8b0b0149)                                          # add x9, x10, x11
    emit_bp(0xb840112c)                                          # ldur w12, [x9, #1]
    emit_bp(0x6b0d019f)                                          # cmp w12, w13
    i_ne2 = len(words); emit_bp(0)
    emit_bp(0x3940152c)                                          # ldrb w12, [x9, #5]
    emit_bp(0x7100799f)                                          # cmp w12, #0x1e
    i_ne3 = len(words); emit_bp(0)
    emit_bp(0xb840612c)                                          # ldur w12, [x9, #6]
    emit_bp(0x6b0e019f)                                          # cmp w12, w14
    i_ne4 = len(words); emit_bp(0)
    emit_bp(0xb800113f)                                          # stur wzr, [x9, #1] (1.0f -> 0.0f)
    i_done = len(words); emit_bp(0)
    next_pc = here_bp()
    emit_bp(0x1100056b)                                          # add w11, w11, #1
    emit_bp(0x7108017f)                                          # cmp w11, #512
    emit_bp(_bcond(here_bp(), loop_pc, 3))                       # b.lo loop
    done_pc = here_bp()
    emit_bp(_b(here_bp(), 0x44d164))

    words[i_ne_done]  = _bcond(st_bp + i_ne_done * 4, done_pc, 1)
    words[i_cbz_done] = _cbz64(st_bp + i_cbz_done * 4, done_pc, 10)
    for idx in (i_ne1, i_ne2, i_ne3, i_ne4):
        words[idx] = _bcond(st_bp + idx * 4, next_pc, 1)
    words[i_done] = _b(st_bp + i_done * 4, done_pc)

    for w in words:
        ctx.emit(w)
    ctx.put(0x44d160, [_b(0x44d160, st_bp)], 'UObject::CallFunction: remove KSPartyCharacter::UpdateFollow 1/30 s Blueprint gate')


STUBS = {
    _BUILD_105: party_follow_stubs,
}

BINDING = [
    {'what': 'party-follower 30 Hz history/Blueprint throttle fix (2 cuts + 4 stubs)', 'now': 'build', 'goal': 'game', 'purpose': 'frame rate',
     'why': 'AKSPartyManager::Tick, history lookup offsets, and KSPartyCharacter::UpdateFollow Blueprint throttle are hardcoded to 30 Hz',
     'blocked': 'helper stubs have no function-matched form yet'},
]
