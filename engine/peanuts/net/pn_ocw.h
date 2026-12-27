// Course World on Open Course World (opencourse.world), Super Mario Maker 2 3.0.3 only: pn_ocw.c
#pragma once
#include <stddef.h>
#include <stdint.h>

#define OCW_HOST_MAX 29    // the game's own host string, which the server's name replaces
#define OCW_TOKEN_LEN 22

struct ocw_conf { char host[OCW_HOST_MAX + 1], token[OCW_TOKEN_LEN + 1]; };

// The parts without the host around them (tests/pn_ocw_test.c)
const char *pn_ocw_conf_parse(const char *json, size_t n, struct ocw_conf *out);   // NULL, or what is wrong with the file (never its contents)
int pn_ocw_image_apply(uint8_t *base, uint64_t size, const char *host);            // 0, or -1 with nothing written: a place does not hold what 3.0.3 has there
int pn_ocw_header_apply(char *b, size_t cap, const char *token);                   // the new length, or -1 with b as it was

int pn_ocw_asked(void);                    // the launcher named an OCW config for this run (PN_ONLINE_OCW)
int pn_ocw_active(void);                   // ... and this game is set up for it
const char *pn_ocw_host(void);             // the one server of such a run
void pn_ocw_seen(uint32_t addr);           // an address its name resolved to (network byte order)
int pn_ocw_allowed(uint32_t addr);         // whether a run on OCW may send to addr: only what its name resolved to
int pn_ocw_ready(void);                    // the pack has the header gate, without which the server would not know the player
