"""Tape to Tape 1.0.0 first-object search stubs."""

from nso_asm import ADDI, ADRP, B, BEQ, CMPR, LDUR, LDRX


def first_object_search(ctx):
    # Unity's managed wrappers at 0x9d3a990 and 0x9d3aa90 return array slot
    # zero or null. Keep the native filter, then select the lowest signed
    # InstanceID from the accepted objects. Other callers still get the full
    # sorted array. The extra stack words hold the selection flag and best ID.
    ctx.site(0x15ee56c, 'ff8303d1')  # sub sp, sp, #0xe0
    ctx.put(0x15ee56c, [0xd103c3ff], 'Reserve two local words for first-object selection')

    emit = ctx.emit

    def branch(target):
        emit(B(ctx.here(), target))

    def branch_if(condition, target):
        emit(BEQ(ctx.here(), target) | condition)

    def branch_zero(reg, target):
        displacement = target - ctx.here()
        emit(0x34000000 | ((displacement // 4 & 0x7ffff) << 5) | reg)

    def compare_return_to(target):
        emit(ADRP(10, ctx.here(), target))
        emit(ADDI(10, 10, target & 0xfff))
        emit(CMPR(9, 10))

    stock_sort = ctx.here()
    emit(0x7100067f)  # cmp w19, #1
    branch(0x15ee5cc)

    select_first = ctx.here()
    emit(0x52800029)  # mov w9, #1
    emit(0xb81103a9)  # stur w9, [x29, #-0xf0]
    branch(0x15ee5fc)

    choose_sort = ctx.here()
    emit(0xb81103bf)  # stur wzr, [x29, #-0xf0]
    emit(0x7100067f)  # cmp w19, #1 (sort by InstanceID)
    branch_if(1, stock_sort)  # ne
    emit(0x710006df)  # cmp w22, #1 (exclude hidden objects)
    branch_if(1, stock_sort)  # ne

    # Check the native binding before reading its frame. Then match the
    # managed wrapper's fast and first-call return addresses.
    emit(LDRX(9, 29, 1))  # saved native return address
    compare_return_to(0x20486d8)
    branch_if(0, ctx.here() + 5 * 4)  # eq, past the second compare and branch
    compare_return_to(0x2048784)
    branch_if(1, stock_sort)  # ne
    emit(LDRX(9, 29))  # binding frame
    emit(LDRX(9, 9, 1))  # saved return address in the managed wrapper
    for wrapper_return in (0x9d3a9dc, 0x9d3aa5c, 0x9d3aae0, 0x9d3ab68):
        compare_return_to(wrapper_return)
        branch_if(0, select_first)  # eq
    branch(stock_sort)

    # The normal small-array path rounds an eight-byte request up to 16
    # bytes on the guest stack. Slot 0 holds the winner. When it is occupied,
    # the stock loop and its write barrier append the next candidate in slot 1.
    choose_scratch_size = ctx.here()
    emit(0xd37df101)  # lsl x1, x8, #3 (stock byte count)
    emit(0xb85103a9)  # ldur w9, [x29, #-0xf0]
    branch_zero(9, ctx.here() + 4 * 4)
    emit(0x52800109)  # mov w9, #8
    emit(0xf100011f)  # cmp x8, #0
    emit(0x9a9f1121)  # csel x1, x9, xzr, ne
    branch(0x15ee604)

    keep_winner = ctx.here()
    emit(0x52800033)  # mov w19, #1
    branch(0x15ee9cc)

    new_winner = ctx.here()
    emit(0xb81143a9)  # stur w9, [x29, #-0xec]
    emit(0xf873db6a)  # ldr x10, [x27, w19, sxtw #3]
    emit(0xf900036a)  # str x10, [x27]
    branch(keep_winner)

    stock_count = ctx.here()
    emit(0x2a0803f3)  # mov w19, w8
    branch(0x15ee9cc)

    consider_accepted = ctx.here()
    emit(0xb85103a9)  # ldur w9, [x29, #-0xf0]
    branch_zero(9, stock_count)
    emit(LDUR(9, 29, -0x78))  # native candidate vector
    emit(0xf8747929)  # ldr x9, [x9, x20, lsl #3]
    emit(0xb9400929)  # ldr w9, [x9, #8] (candidate's signed InstanceID)
    branch_zero(19, new_winner)
    emit(0xb85143aa)  # ldur w10, [x29, #-0xec]
    emit(0x6b0a013f)  # cmp w9, w10
    branch_if(10, keep_winner)  # ge, signed
    branch(new_winner)

    for address, original, target, reason in (
        (0x15ee5c8, '7f060071', choose_sort, 'Skip the full sort for first-object wrappers'),
        (0x15ee600, '01f17dd3', choose_scratch_size, 'Allocate two scratch slots for first-object selection'),
        (0x15ee9c8, 'f303082a', consider_accepted, 'Keep the lowest InstanceID accepted by the stock filters'),
    ):
        ctx.site(address, original)
        ctx.put(address, [B(address, target)], reason)


first_object_search.reads_state = False   # no frame clock: the stubs only change guest code
FRAME_STEP = {'4d810482262962001e56c7a2990f24e7': first_object_search}
