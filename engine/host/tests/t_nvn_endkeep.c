// Command memory added where the last list's END is (engine/gfx/nvn/nvn_endkeep.h; nvn_cmdmem.c AddCommandMemory). The command buffer is driven the way
// Pokémon Mystery Dungeon: Rescue Team DX drives it: add memory, record, read Used before EndRecording, add the next memory at start + Used, record again.
// The first list must still end where it did, and start + Used must stay the write position.
#include <stdio.h>
#include <string.h>
#include "../../gfx/nvn/nvn_endkeep.h"

static int fails;
#define CHECK(c, ...) do { if (!(c)) { fails++; printf("FAIL %s:%d: ", __FILE__, __LINE__); printf(__VA_ARGS__); printf("\n"); } } while (0)

enum { OP_END = 0, OP_DRAW = 27 };
typedef struct { uint8_t *start, *begin, *cur, *end; size_t used; int recording; } cmdbuf;   // as nvn_obj.h cmd_t holds them
static int keep = 1;   // DM_NVN_END_KEEP
static void add_mem(cmdbuf *c, uint8_t *mem, size_t n) {   // AddCommandMemory
    size_t k = keep ? nvn_end_kept(c->recording, c->begin, c->cur, mem, n) : 0;
    c->start = mem; c->cur = mem + k; c->end = mem + n; c->used = k;
}
static void put(cmdbuf *c, uint32_t op, uint32_t size) {   // a record (cmd_alloc_keep)
    uint32_t h[2] = {op, size}; memcpy(c->cur, h, sizeof h); memset(c->cur + 8, 0x5A, size - 8);
    if (c->recording == 2) { c->begin = c->cur; c->recording = 1; }
    c->cur += size; c->used += size;
}
static void begin(cmdbuf *c) { c->recording = 2; }
static void end_rec(cmdbuf *c) { if (c->recording == 2) c->begin = c->cur; put(c, OP_END, 8); c->recording = 0; }   // an empty list's handle is its END
static uint32_t op_at(const uint8_t *p) { uint32_t op; memcpy(&op, p, 4); return op; }

int main(void) {
    static uint8_t m[4096] __attribute__((aligned(16)));
    // 1. PMD's pattern: list P (0x48 bytes of records), Used read before its END, the next memory at start + 0x48
    { cmdbuf c = {0}; memset(m, 0xEE, sizeof m);
      add_mem(&c, m, 1024); begin(&c); put(&c, OP_DRAW, 0x30); put(&c, OP_DRAW, 0x18);
      size_t used = c.used; end_rec(&c);
      CHECK(used == 0x48, "Used before EndRecording %#zx", used);
      add_mem(&c, m + used, 1024 - used);
      CHECK(c.used == 8, "the kept END is counted in Used: %zu", c.used);
      CHECK(c.cur == m + used + 8, "the next list starts after the END");
      CHECK(c.start + c.used == c.cur, "start + Used is the write position");
      begin(&c); put(&c, OP_DRAW, 0x30); end_rec(&c);
      CHECK(op_at(m + 0x48) == OP_END, "list P still ends at its END: op %u", op_at(m + 0x48));
      CHECK(op_at(m + 0x50) == OP_DRAW && op_at(m + 0x80) == OP_END, "the next list follows it"); }
    // 2. The same with the switch off (DM_NVN_END_KEEP=0): the next list writes over P's END, as before the fix
    { cmdbuf c = {0}; keep = 0; memset(m, 0xEE, sizeof m);
      add_mem(&c, m, 1024); begin(&c); put(&c, OP_DRAW, 0x48); size_t used = c.used; end_rec(&c);
      add_mem(&c, m + used, 1024 - used); begin(&c); put(&c, OP_DRAW, 0x30); end_rec(&c);
      CHECK(op_at(m + 0x48) == OP_DRAW && c.used == 0x38, "switch off: P's END overwritten, Used %#zx", c.used); keep = 1; }
    // 3. Memory added after the END (the game counted it: start + Used after EndRecording) and memory elsewhere are left alone
    { cmdbuf c = {0}; memset(m, 0xEE, sizeof m);
      add_mem(&c, m, 1024); begin(&c); put(&c, OP_DRAW, 0x48); end_rec(&c);
      add_mem(&c, m + c.used, 1024 - 0x50); CHECK(c.used == 0, "memory after the END: nothing kept (%zu)", c.used);
      add_mem(&c, m, 1024); begin(&c); put(&c, OP_DRAW, 0x48); end_rec(&c);
      add_mem(&c, m + 2048, 1024); CHECK(c.used == 0, "memory elsewhere: nothing kept (%zu)", c.used); }
    // 4. An empty list's END is its handle, at the start of its memory: the same memory added again from there (the game records over it, t_nvn 5a) keeps nothing.
    //    An empty list packed behind a list is kept the same way (its END is at its own start, which is not the earlier list's END)
    { cmdbuf c = {0}; memset(m, 0xEE, sizeof m);
      add_mem(&c, m, 1024); begin(&c); end_rec(&c);   // an empty list: its END at m
      CHECK(c.begin == m && c.used == 8, "an empty list: handle at its END, Used 8");
      add_mem(&c, m, 1024); CHECK(c.used == 0 && c.cur == m, "memory added again at an empty list's start: nothing kept (%zu)", c.used);
      begin(&c); put(&c, OP_DRAW, 0x30); end_rec(&c);
      CHECK(op_at(m) == OP_DRAW, "the next list starts at the memory's start, as t_nvn 5a reads it"); }
    // 5. During a recording (records written, END not yet) nothing is kept; just begun (no record) the last list's END is kept
    { cmdbuf c = {0}; memset(m, 0xEE, sizeof m);
      add_mem(&c, m, 1024); begin(&c); put(&c, OP_DRAW, 0x48); size_t used = c.used; end_rec(&c);
      begin(&c); add_mem(&c, m + used, 512); CHECK(c.used == 8, "begun, no record: END kept (%zu)", c.used);
      put(&c, OP_DRAW, 0x18); add_mem(&c, m + 1024, 512); CHECK(c.used == 0, "recording with records: nothing kept (%zu)", c.used); c.recording = 0; }
    // 6. Not an END at that place (the game wrote there since), or memory too small to hold more than the END and a JUMP: nothing kept
    { cmdbuf c = {0}; memset(m, 0xEE, sizeof m);
      add_mem(&c, m, 1024); begin(&c); put(&c, OP_DRAW, 0x48); size_t used = c.used; end_rec(&c);
      uint32_t junk[2] = {OP_DRAW, 8}; memcpy(m + used, junk, 8);
      add_mem(&c, m + used, 512); CHECK(c.used == 0, "not an END: nothing kept (%zu)", c.used);
      add_mem(&c, m, 1024); begin(&c); put(&c, OP_DRAW, 0x48); end_rec(&c);
      add_mem(&c, m + used, 16); CHECK(c.used == 0, "16 bytes: nothing kept (%zu)", c.used);
      CHECK(nvn_end_kept(0, NULL, NULL, m, 1024) == 0, "no write pointer yet: nothing kept"); }
    printf("%s (t_nvn_endkeep)\n", fails ? "FAILED" : "all passed");
    return fails != 0;
}
