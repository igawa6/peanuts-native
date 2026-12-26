// guest_layout.h: the alias region's size and the block's (hle_svc.c mem_init_once) for the profile's mem_reserve / mem_alias, its address_space, the platform and DM_ALIAS_SIZE.
// The heap region must stay as the profile has it whatever the alias and stack regions become: block - 256 MB - alias - stack is the same before and after
#include "../guest_layout.h"
#include <stdio.h>

static int checks, failed;
#define CHECK(c) do { checks++; if (!(c)) { failed++; fprintf(stderr, "failed line %d: %s\n", __LINE__, #c); } } while (0)

#define GB(x) ((uint64_t)(x) << 30)
#define STACK UINT64_C(0x10000000)
static uint64_t heap_of(uint64_t reserve, uint64_t alias) { return reserve - 0x10000000 - alias - STACK; }

int main(void) {
    const uint64_t pg = 0x4000;
    // Xenoblade Chronicles X's 5 GB block (mem_reserve 0x140000000, mem_alias 0x118000000) with address_space 39: the Switch's 64 GB, and the block the 64 GB profiles state
    // by hand (mem_reserve 0x1028000000, RAIN CODE and 13 more), the heap region unchanged at 128 MB
    guest_alias_t r = guest_alias(0x140000000, 0x118000000, 39, 0, NULL, pg);
    CHECK(r.from == GL_SWITCH && r.alias == GL_SWITCH_ALIAS_39 && r.alias == GB(64));
    CHECK(r.reserve == UINT64_C(0x1028000000));
    CHECK(heap_of(r.reserve, r.alias) == heap_of(0x140000000, 0x118000000) && heap_of(r.reserve, r.alias) == 0x8000000);
    // without the key, with a 36-bit address space and on iOS: the profile's sizes, as before
    r = guest_alias(0x140000000, 0x118000000, 0, 0, NULL, pg);
    CHECK(r.from == GL_PROFILE && r.alias == 0x118000000 && r.reserve == 0x140000000);
    r = guest_alias(0x100000000, 0x10000000, 36, 0, "", pg);   // Breath of the Wild's layout; an empty DM_ALIAS_SIZE is not set
    CHECK(r.from == GL_PROFILE && r.alias == 0x10000000 && r.reserve == 0x100000000);
    r = guest_alias(0x140000000, 0x118000000, 39, 1, NULL, pg);
    CHECK(r.from == GL_PROFILE && r.alias == 0x118000000 && r.reserve == 0x140000000);
    // a profile that already has 64 GB or more keeps it
    r = guest_alias(0x1028000000, 0x1000000000, 39, 0, NULL, pg);
    CHECK(r.from == GL_PROFILE && r.alias == GB(64) && r.reserve == 0x1028000000);
    r = guest_alias(0x1030000000, 0x1008000000, 39, 0, NULL, pg);
    CHECK(r.from == GL_PROFILE && r.alias == 0x1008000000 && r.reserve == 0x1030000000);
    // DM_ALIAS_SIZE wins over both: the Switch's size for a game without the key, and the profile's size again for a game with it (an A/B run on one build)
    r = guest_alias(0x140000000, 0x118000000, 0, 0, "0x1000000000", pg);
    CHECK(r.from == GL_ENV && r.alias == GB(64) && r.reserve == 0x1028000000);
    r = guest_alias(0x140000000, 0x118000000, 39, 0, "0x118000000", pg);
    CHECK(r.from == GL_ENV && r.alias == 0x118000000 && r.reserve == 0x140000000);
    r = guest_alias(0x140000000, 0x118000000, 39, 1, "0x1000000000", pg);   // on iOS too (a run that has the room)
    CHECK(r.from == GL_ENV && r.alias == GB(64));
    CHECK(heap_of(r.reserve, r.alias) == 0x8000000);
    // below 256 MB, or not whole host pages: refused (the host stops)
    CHECK(guest_alias(0x140000000, 0x118000000, 39, 0, "0x8000000", pg).from == GL_BAD_ENV);
    CHECK(guest_alias(0x140000000, 0x118000000, 39, 0, "0x10001000", pg).from == GL_BAD_ENV);
    CHECK(guest_alias(0x140000000, 0x118000000, 39, 0, "0x10001000", 0x1000).from == GL_ENV);

    // the stack region: the Switch's 2 GB over the profile's 256 MB or 640 MB, a larger one kept, and DM_STACK_SIZE for one run (the old size again for an A/B run)
    CHECK(guest_stack(STACK, NULL, pg) == GB(2) && guest_stack(0x28000000, "", pg) == GB(2) && guest_stack(GB(2), NULL, pg) == GB(2) && guest_stack(GB(3), NULL, pg) == GB(3));
    CHECK(guest_stack(STACK, "0x10000000", pg) == STACK && guest_stack(GB(3), "0x80000000", pg) == GB(2));
    CHECK(!guest_stack(STACK, "0x8000000", pg) && !guest_stack(STACK, "0x10001000", pg) && guest_stack(STACK, "0x10001000", 0x1000) == 0x10001000 && !guest_stack(STACK, "x", pg));
    // and the heap region stays the profile's with both widened, as mem_init_once adds them
    r = guest_alias(0x140000000, 0x118000000, 39, 0, NULL, pg);
    CHECK(r.reserve - STACK + guest_stack(STACK, NULL, pg) - 0x10000000 - r.alias - guest_stack(STACK, NULL, pg) == heap_of(0x140000000, 0x118000000));

    // The guard is the last writable word before the key page. A different guard or either bound excludes this layout.
    uint64_t image[14] = { [11] = 0x8000, [12] = 0x80004, [13] = 4 };
    uint8_t *base = (uint8_t *)image;
    const size_t data = 0x10, key = sizeof image;
    CHECK(guest_legacy_stack(base, data, key, base + data) == image + 10);
    CHECK(!guest_legacy_stack(base, data, key - 8, base + data));
    CHECK(!guest_legacy_stack(base, data, key, NULL));
    CHECK(!guest_legacy_stack(base, data, key, base + data - 8));
    CHECK(!guest_legacy_stack(base, data, key, base + data + 1));
    for (int i = 11; i <= 13; i++) {
        image[i]++;
        CHECK(!guest_legacy_stack(base, data, key, base + data));
        image[i]--;
    }
    printf("guest layout: %d checks, %d failed\n", checks, failed);
    return failed != 0;
}
