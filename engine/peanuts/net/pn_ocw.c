// Course World on Open Course World (OCW, opencourse.world), the community's course server for Super Mario Maker 2. EXPERIMENT, for 3.0.3's main alone.
//
// OCW knows a player by a token in the WebSocket handshake, not by a Nintendo account. Its console mod (github.com/opencourseworld/ocw-mod, whose offsets and
// protocol these are; the code here is our own) changes the game in memory; here:
//   - the host string main+0x22cc307 becomes OCW's server, and the two checks its courses do not pass (the course check, the word filter) are answered,
//     before the code is sealed (pn_ocw_apply, from loader.c map_image);
//   - observation gate OBS_OCW_HEADER (main+0xaf564, after the game's snprintf of the handshake) puts the token and the two versions into the header;
//   - pn_account.c answers the fixed account OCW gives every player and no id_token; pn_net.c resolves OCW's name and nothing else.
// Nothing of it happens without PN_ONLINE=1 and PN_ONLINE_OCW=<ocw-config.json>, which only the launcher writes. The token is never logged.
#include "pn_ocw.h"
#include <stdio.h>
#include <string.h>

// ---------- the config: {"domain": "...", "token": "..."} ----------
static int is_ws(char c) { return c == ' ' || c == '\t' || c == '\r' || c == '\n'; }
static int alnum(char c) { return (c >= '0' && c <= '9') || (c >= 'a' && c <= 'z') || (c >= 'A' && c <= 'Z'); }
// The string value of key: 1 found, 0 not there, -1 not a plain string that fits. Neither value needs an escape, so one is refused
static int json_text(const char *s, const char *end, const char *key, char *out, size_t cap) {
    size_t kl = strlen(key);
    for (const char *p = s; p < end; p++) {
        if (*p != '"') continue;
        const char *a = ++p; while (p < end && *p != '"') { if (*p == '\\') return -1; p++; }
        if (p >= end) return -1;
        size_t l = (size_t)(p - a); const char *q = p + 1; while (q < end && is_ws(*q)) q++;
        if (q >= end || *q != ':' || l != kl || memcmp(a, key, kl)) continue;   // a value, or another key
        for (q++; q < end && is_ws(*q); q++) {}
        if (q >= end || *q != '"') return -1;
        const char *v = ++q; while (q < end && *q != '"') { if (*q == '\\') return -1; q++; }
        if (q >= end || (size_t)(q - v) >= cap) return -1;
        memcpy(out, v, (size_t)(q - v)); out[q - v] = 0;
        return 1;
    }
    return 0;
}
const char *pn_ocw_conf_parse(const char *json, size_t n, struct ocw_conf *out) {
    struct ocw_conf c; memset(&c, 0, sizeof c); memset(out, 0, sizeof *out);
    const char *s = json, *end = json + n;
    while (s < end && is_ws(*s)) s++;
    if (s >= end || *s != '{') return "it is not a JSON object";
    int r = json_text(s, end, "domain", c.host, sizeof c.host);
    if (r <= 0 || !c.host[0]) return r ? "its domain is empty, or longer than the 29 characters the game has room for" : "it has no domain";
    for (const char *p = c.host; *p; p++) if (!alnum(*p) && *p != '.' && *p != '-') return "its domain is not a host name";
    r = json_text(s, end, "token", c.token, sizeof c.token);
    if (!r) return "it has no token";
    if (r < 0 || strlen(c.token) != OCW_TOKEN_LEN) return "its token is not 22 characters long";
    for (const char *p = c.token; *p; p++) if (*p < 0x21 || *p > 0x7e) return "its token has characters no header takes";
    *out = c;
    return NULL;
}

// ---------- the image ----------
#define HOST_OFF 0x22cc307u
static const char g_host_was[] = "g%08x-%%.s.n.srv.nintendo.net";
_Static_assert(sizeof g_host_was == OCW_HOST_MAX + 1, "the game's host string");
static const struct { uint32_t off, was[2], now[2]; } g_words[] = {
    {0xfcab10, {0xd103c3ff, 0xfd003bea}, {0x52800000, 0xd65f03c0}},    // the check for damaged courses → return 0 (not damaged), as OCW's mod 0.3
    {0x17b8020, {0xd10683ff, 0xa9146ffc}, {0x52800020, 0xd65f03c0}},   // the word filter → return 1: OCW moderates its courses itself
};
#define NWORDS (sizeof g_words / sizeof *g_words)
int pn_ocw_image_apply(uint8_t *base, uint64_t size, const char *host) {
    size_t hl = strlen(host);
    if (!hl || hl > OCW_HOST_MAX || size < HOST_OFF + sizeof g_host_was || memcmp(base + HOST_OFF, g_host_was, sizeof g_host_was)) return -1;
    for (unsigned i = 0; i < NWORDS; i++) if (memcmp(base + g_words[i].off, g_words[i].was, 8)) return -1;
    memset(base + HOST_OFF, 0, sizeof g_host_was); memcpy(base + HOST_OFF, host, hl);
    for (unsigned i = 0; i < NWORDS; i++) memcpy(base + g_words[i].off, g_words[i].now, 8);
    return 0;
}

// ---------- the handshake's header ----------
// The game writes "Sec-WebSocket-Protocol: <protocol>\r\n\r\n" last. OCW wants "<protocol>: <token>" there, then the mod's and the game's version
int pn_ocw_header_apply(char *b, size_t cap, const char *token) {
    static const char key[] = "Sec-WebSocket-Protocol: ";
    size_t n = strnlen(b, cap);
    if (n >= cap) return -1;
    char *line = strstr(b, key), *v = line ? line + sizeof key - 1 : NULL, *e = v ? strstr(v, "\r\n") : NULL;
    if (!e || e == v || e - v > 100 || strcmp(e, "\r\n\r\n")) return -1;
    char tail[256];
    int t = snprintf(tail, sizeof tail, "%.*s: %s\r\nMod-Version: 0.3\r\nGame-Version: 3.0.3\r\n\r\n", (int)(e - v), v, token);
    if (t < 0 || (size_t)t >= sizeof tail || (size_t)(line - b) + (size_t)t >= cap) return -1;
    memcpy(line, tail, (size_t)t + 1);
    return (int)(line - b) + t;
}

#ifndef PN_OCW_TEST
#include "pn_net.h"
#include <pthread.h>
#include <stdatomic.h>
#include <stdlib.h>

#define OCW_MAIN "c2dc405ac414c37c8b1c50219c7a0f0c"   // 3.0.3
static struct ocw_conf g_conf; static _Atomic int g_active;

int pn_ocw_asked(void) { const char *on = getenv("PN_ONLINE"), *f = getenv("PN_ONLINE_OCW"); return on && on[0] == '1' && f && *f; }
int pn_ocw_active(void) { return atomic_load(&g_active); }
const char *pn_ocw_host(void) { return g_conf.host; }

// At main+0xaf564 the game's snprintf has just written the handshake into its 1024-byte buffer at x24 + 0x500
static void header_gate(uint64_t *regs, int param) {
    (void)param;
    if (!pn_ocw_active()) return;
    int n = pn_ocw_header_apply((char *)(uintptr_t)regs[24] + 0x500, 1024, g_conf.token);
    if (n < 0) LOG("[RED] online: OCW: the handshake is not the one 3.0.3 writes: sent without the token, the server will turn it away");
    else LOG("online: OCW: the handshake carries the player's token (not written to the log)");
}

__attribute__((constructor)) static void header_gate_attach(void) { gate_obs_set(OBS_OCW_HEADER, header_gate); }   // always: a gate nobody serves is a red line

// From loader.c map_image, for main before its code is sealed. Whatever is wrong leaves the game as it is and the run offline
void pn_ocw_apply(const char *build, uint8_t *base, uint64_t size) {
    if (!pn_ocw_asked()) return;
    if (strcmp(build, OCW_MAIN)) { LOG("[RED] online: OCW: main build %s is not Super Mario Maker 2 3.0.3: this run stays offline", build); return; }
    char b[2048]; FILE *f = fopen(getenv("PN_ONLINE_OCW"), "rb");
    if (!f) { LOG("[RED] online: OCW: its config cannot be read: this run stays offline"); return; }
    size_t n = fread(b, 1, sizeof b, f); fclose(f);
    const char *bad = n == sizeof b ? "it is larger than 2 KB" : pn_ocw_conf_parse(b, n, &g_conf);
    memset(b, 0, sizeof b);
    if (bad) { LOG("[RED] online: OCW: ocw-config.json: %s: this run stays offline", bad); return; }
    if (pn_ocw_image_apply(base, size, g_conf.host)) { LOG("[RED] online: OCW: main does not hold what 3.0.3 has where OCW changes it: nothing written, this run stays offline"); return; }
    plat_icache_invalidate(base + g_words[0].off, 8); plat_icache_invalidate(base + g_words[1].off, 8);
    atomic_store(&g_active, 1);
    LOG("online: OCW: Course World goes to %s", g_conf.host);
}
int pn_ocw_ready(void) {
    if (gate_obs_present(OBS_OCW_HEADER)) return 1;
    static _Atomic int once; if (!atomic_exchange(&once, 1)) LOG("[RED] online: OCW: this pack was made without the header gate: build the game again");
    return 0;
}

// The addresses the server's name gave, the last 8: OCW's can move, and a session already open keeps its own
static uint32_t g_ip[8]; static unsigned g_nip; static pthread_mutex_t g_ip_mu = PTHREAD_MUTEX_INITIALIZER;
static int ip_known(uint32_t a) { for (unsigned i = 0; i < 8 && i < g_nip; i++) if (g_ip[i] == a) return 1; return 0; }
void pn_ocw_seen(uint32_t a) { pthread_mutex_lock(&g_ip_mu); if (!ip_known(a)) g_ip[g_nip++ % 8] = a; pthread_mutex_unlock(&g_ip_mu); }
int pn_ocw_allowed(uint32_t a) { pthread_mutex_lock(&g_ip_mu); int r = ip_known(a); pthread_mutex_unlock(&g_ip_mu); return r; }
#endif
