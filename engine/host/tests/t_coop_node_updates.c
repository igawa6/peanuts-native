// GetNetworkInfo with NodeLatestUpdate (coop_ldn_network_info_updates): a host and two stations over 127.0.0.1. Builds against the module alone.
#include "coop_int.h"
#include <assert.h>
#include <stdio.h>
#include <unistd.h>
static int checks, failures;
#define CHECK(c, text) do { checks++; if (!(c)) { failures++; fprintf(stderr, "FAIL: %s\n", text); } } while (0)
static uint8_t ni[LDN_NETINFO], up[64];
static int only(int node, int change) {   // this node changed this way, no other did, and the reserved bytes are 0
    for (int i = 0; i < 64; i++) if (up[i] != (i == node * 8 ? change : 0)) return 0;
    return 1;
}
static int none(void) { return only(0, 0); }
static uint32_t ask(coop_node *n) { memset(up, 0xEE, sizeof up); return coop_ldn_network_info_updates(n, ni, up, 8); }
static int nodes(void) { return ni[0x67]; }
static int wait_nodes(coop_node *n, int want) {   // without asking for the changes
    static uint8_t t[LDN_NETINFO];
    for (int i = 0; i < 100; i++) { if (!coop_ldn_network_info(n, t) && t[0x67] == want) return 1; usleep(50000); }
    return 0;
}
static coop_node *node(const char *how, const char *uid) {
    char err[320] = ""; coop_cfg c; assert(coop_cfg_parse(&c, how, uid, err, sizeof err) > 0); c.discovery = 0;
    coop_node *n = coop_create(&c); assert(n && coop_ldn_initialize(n) == 0); return n;
}
static uint8_t cfg[0x20], sec[0x44], user[0x30];
static uint32_t join(coop_node *n) {
    static uint8_t found[LDN_NETINFO * 2]; uint8_t f[0x60] = {0}; int k = 0;
    if (coop_ldn_scan(n, found, &k, 2, f, 0) || k != 1) return ~0u;
    return coop_ldn_connect(n, found, sec, user, 1, 0);
}
int main(void) {
    cfg[0x10] = 1; cfg[0x12] = 3; cfg[0x14] = 1; sec[0] = 1; sec[2] = 3; memcpy(sec + 4, "key", 3); memcpy(user, "P", 1);
    coop_node *H = node("host:47698", "11111111111111112222222222222222");
    coop_node *A = node("join:127.0.0.1:47698", "33333333333333334444444444444444"), *B = node("join:127.0.0.1:47698", "55555555555555556666666666666666");
    CHECK(ask(H) == COOP_LDN_INVALID_STATE, "Initialized: InvalidState");
    assert(!coop_ldn_open_station(A) && !coop_ldn_open_station(B) && !coop_ldn_open_ap(H));
    CHECK(ask(A) == COOP_LDN_INVALID_STATE, "a station that joined nothing (It Takes Two's call): InvalidState");
    CHECK(ask(H) == COOP_LDN_INVALID_STATE, "an access point without a network: InvalidState");
    assert(!coop_ldn_create_network(H, cfg, sec, user));
    CHECK(coop_ldn_network_info_updates(H, ni, up, 7) == COOP_LDN_INVALID_ARGUMENT && coop_ldn_network_info_updates(H, ni, NULL, 8) == COOP_LDN_INVALID_ARGUMENT, "a count other than 8, no array: refused");
    CHECK(!ask(H) && nodes() == 1 && only(0, COOP_NODE_CONNECT), "the host's new network: node 0 joined");
    CHECK(!ask(H) && none(), "told once");
    CHECK(join(A) == 0, "A joins, the host's game asking only with updates or not at all");
    CHECK(!ask(H) && nodes() == 2 && only(1, COOP_NODE_CONNECT), "host: node 1 joined");
    CHECK(!ask(A) && nodes() == 2 && up[0] == COOP_NODE_CONNECT && up[8] == COOP_NODE_CONNECT, "A: the host and itself");
    CHECK(!ask(H) && none() && !ask(A) && none(), "told once, both");
    uint8_t adv[4] = {1, 2, 3, 4}; assert(!coop_ldn_set_advertise(H, adv, 4));
    CHECK(!ask(H) && none(), "new advertise data is no node change");
    CHECK(join(B) == 0 && wait_nodes(A, 3) && !ask(A) && only(2, COOP_NODE_CONNECT), "A hears of B through the host's SYNC");
    CHECK(!ask(H) && only(2, COOP_NODE_CONNECT), "host: node 2 joined");
    assert(!coop_ldn_disconnect(A));
    CHECK(wait_nodes(H, 2) && !ask(H) && only(1, COOP_NODE_DISCONNECT), "host: node 1 left");
    CHECK(ask(A) == COOP_LDN_INVALID_STATE, "A, out of the network: InvalidState");
    CHECK(join(A) == 0 && !ask(H) && only(1, COOP_NODE_CONNECT), "A joins again");
    assert(!coop_ldn_disconnect(A)); CHECK(wait_nodes(H, 2) && join(A) == 0, "A leaves and joins with no question between");
    CHECK(!ask(H) && only(1, COOP_NODE_CONNECT | COOP_NODE_DISCONNECT), "host: both, once");
    assert(!coop_ldn_destroy_network(H) && !coop_ldn_create_network(H, cfg, sec, user));
    CHECK(!ask(H) && nodes() == 1 && only(0, COOP_NODE_CONNECT), "a new network has none of the last one's changes");
    coop_destroy(A); coop_destroy(B); coop_destroy(H);
    printf("co-op node updates: %d checks, %d failed\n", checks, failures);
    return failures != 0;
}
