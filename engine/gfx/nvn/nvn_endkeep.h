// Command memory added where the last list's END is (nvn_cmdmem.c AddCommandMemory and GetCommandMemoryUsed)
// NVN keeps a list's extent in its control memory, so a list's end takes no command memory: the GetCommandMemoryUsed a game reads just before EndRecording is all
// the list takes. The host ends a list with an 8-byte END record in command memory, after the bytes counted until then. A game that packs its next list right
// behind the last one, at start + that Used, adds the new command memory where the host wrote the END, and the next recording's first record overwrites it: the
// replay of the first list runs on into the next one. Pokémon Mystery Dungeon: Rescue Team DX does this for every list on one command buffer (a 0x48-byte
// list, then the hail overlay's list at start + 0x48) and the hail overlay was drawn 2 to 4 times a frame.
// nvn_end_kept: the bytes at the start of new command memory [mem, mem + n) that the host keeps, given the command buffer's recording state (nvn_obj.h cmd_t:
// 0 none, 1 recording with records, 2 begun, no record yet), its last list's handle begin and its write pointer cur. 8 when the memory starts at the END record
// the command buffer wrote last (cur is right after it, no record since) and that END follows records of its list; 0 otherwise. An empty list's END is its
// handle, at the start of the memory it was recorded in: memory added again at that start is the game recording over its last list (t_nvn 5a adds offset 0
// after an empty recording), and in NVN an empty list takes no command memory either, so nothing is kept. The caller starts its segment that many bytes in and counts them in Used, so start + Used
// is still the write position (Luigi's Mansion 3 patches a record at start + Used, nvn_obj.h p_bind_tex1). Free of NVN and of locks, so
// engine/host/tests/t_nvn_endkeep.c can check it.
#ifndef NVN_ENDKEEP_H
#define NVN_ENDKEEP_H
#include <stddef.h>
#include <stdint.h>
#include <string.h>

#define NVN_ENDKEEP_OP_END 0u   // nvn_obj.h OP_END (nvn_cmdmem.c checks they agree)
#define NVN_ENDKEEP_SIZE 8u     // an END record: its header only

static inline size_t nvn_end_kept(int recording, const uint8_t *begin, const uint8_t *cur, const uint8_t *mem, size_t n) {
    // a list being recorded has records after its start: its END is not written yet. Memory no larger than the END and a JUMP is left as it is
    if (recording == 1 || !cur || !mem || mem == begin || n <= 2 * NVN_ENDKEEP_SIZE || mem + NVN_ENDKEEP_SIZE != cur) return 0;
    uint32_t h[2]; memcpy(h, mem, sizeof h);
    return h[0] == NVN_ENDKEEP_OP_END && h[1] == NVN_ENDKEEP_SIZE ? NVN_ENDKEEP_SIZE : 0;
}
#endif
