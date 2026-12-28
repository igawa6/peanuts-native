// The two CharInfo applets call the editor, not the database. Exercise the real registrations without arm64 stack switches.
#include "../hle.h"
#include <assert.h>
#undef HLE_FORCE_BIG
#define HLE_FORCE_BIG HLE_FORCE
#include "../hle_mii.c"

static int active, entered, calls, answer;
static mii_charinfo reply;
static const mii_charinfo *expected;
uint64_t dm_entropy64(void) { abort(); }   // only the random Mii generator needs this
void dm_applet_enter(const char *name) { assert(!active && !strcmp(name, "Mii editor")); active = 1; entered++; }
void dm_applet_leave(void) { assert(active); active = 0; }
int front_mii_edit(const uint8_t *initial, uint8_t *out) {
    assert(active && out);
    if (expected) assert(initial && !memcmp(initial, expected, sizeof *expected));
    else assert(!initial);
    calls++;
    memcpy(out, &reply, sizeof reply);   // even a cancelled edit dirties the scratch buffer
    return answer;
}

int main(void) {
    assert(!strcmp(hle_force_h_mii_CreateMii.name, "_ZN2nn3mii9CreateMiiEPNS0_8CharInfoE"));
    assert(!strcmp(hle_force_h_mii_EditMii.name, "_ZN2nn3mii7EditMiiEPNS0_8CharInfoERKS1_"));
    mii_charinfo out, before;
    memset(&out, 0xA5, sizeof out);
    before = out;
    mii_default(&reply, 0, 0);
    assert(h_mii_CreateMii(&out) == 0xE7E && !memcmp(&out, &before, sizeof out) && !active);
    answer = 1;
    assert(h_mii_CreateMii(&out) == RES_OK && !memcmp(&out, &reply, sizeof out) && !active);

    before = out;
    expected = &before;
    reply.hair_type = 132;   // one past the last valid value
    assert(h_mii_EditMii(&out, &out) == 0xE7E && !memcmp(&out, &before, sizeof out) && !active);
    reply.hair_type = 131;
    reply.create_id[0] ^= 1;
    assert(h_mii_EditMii(&out, &out) == 0xE7E && !memcmp(&out, &before, sizeof out) && !active);
    reply.create_id[0] ^= 1;
    answer = 0;
    assert(h_mii_EditMii(&out, &out) == 0xE7E && !memcmp(&out, &before, sizeof out) && !active);
    answer = 1;
    assert(h_mii_EditMii(&out, &out) == RES_OK && !memcmp(&out, &reply, sizeof out) && !active);

    // The SDK rejects invalid and special Miis before starting the applet.
    before.type = 1;
    assert(h_mii_EditMii(&out, &before) == 0x19A7E);
    before.height = 128;
    assert(h_mii_EditMii(&out, &before) == 0xD67E);
    assert(!memcmp(&out, &reply, sizeof out) && !active && entered == 6 && calls == 6);
    puts("Mii editor: create, edit, cancel and validation passed");
    return 0;
}
