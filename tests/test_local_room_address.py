"""Peanuts Local: a room whose host gets another Wi-Fi address while a visitor's game looks for rooms is dialled at the new address and comes back
into the game's list, whatever the visitor's link to it was doing when the app learned the address. The co-op module (engine/peanuts/coop) and
the app's way in (engine/peanuts/peanuts_local.c) are compiled as they are, with a host and a visitor in one process; only the platform layer
(coop_plat.c) is this test's own: two devices on one network, whose clock moves only while the game waits."""
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
COOP = ROOT / 'engine/peanuts/coop'
REAL = [COOP / f'coop_{n}.c' for n in ('ldn', 'vnet', 'mpnet', 'auth')] + [ROOT / 'engine/peanuts/peanuts_local.c']

# coop_disc.c as Android builds it: without Apple's DNS-SD on a Mac
DISC = r'''
#include "coop_int.h"
#include <stdio.h>
#undef __APPLE__
#include "coop_disc.c"
'''

HARNESS = r'''
#include "coop_int.h"
#include "peanuts_local.h"
#include <stdio.h>

// ---------- coop_plat.c's place: devices, sockets and time ----------
enum { HOST, VISITOR, DEVICES, SOCKS = 64, TICK_MS = 10 };
typedef struct { int used, dev, listening, up, accepted, peer, eof; uint32_t lip, rip; uint16_t lport, rport; uint8_t *rx; size_t n; } sock;
static pthread_mutex_t g_m = PTHREAD_MUTEX_INITIALIZER;
static pthread_cond_t g_c = PTHREAD_COND_INITIALIZER;
static sock g_s[SOCKS];
static uint32_t g_ip[DEVICES];         // each device's address now, 0 while it has none
static int64_t g_now = 1000;
static int g_threads, g_parked; static unsigned g_round;
static int g_dials[2]; static uint32_t g_room[2];   // the visitor's dials to the room's old and new address
static _Thread_local int t_dev;        // the device this thread runs on

#define LOCKED(...) do { pthread_mutex_lock(&g_m); __VA_ARGS__; pthread_mutex_unlock(&g_m); } while (0)
static int reaches(const sock *s) {    // both ends still have the addresses the link was made with; else what is sent is lost, and nobody is told
    return s->up && s->peer >= 0 && g_ip[s->dev] == s->lip && g_ip[g_s[s->peer].dev] == g_s[s->peer].lip;
}
static int sock_new(int dev) {
    for (int i = 0; i < SOCKS; i++) if (!g_s[i].used) { g_s[i] = (sock){.used = 1, .dev = dev, .peer = -1, .lip = g_ip[dev], .lport = (uint16_t)(40000 + i)}; return i; }
    fprintf(stderr, "out of sockets\n"); exit(2);
}
static void connects(void) {           // a dial is answered once its address is a device's with a listener on the port, and never otherwise
    for (int i = 0; i < SOCKS; i++) {
        sock *s = &g_s[i];
        if (!s->used || s->listening || s->up || !s->rip || g_ip[s->dev] != s->lip) continue;
        for (int j = 0; j < SOCKS; j++) if (g_s[j].used && g_s[j].listening && g_ip[g_s[j].dev] == s->rip && g_s[j].lport == s->rport) {
            int k = sock_new(g_s[j].dev);
            g_s[k].up = s->up = 1; g_s[k].peer = i; s->peer = k; g_s[k].lport = s->rport; g_s[k].rip = s->lip; g_s[k].rport = s->lport;
            break;
        }
    }
}
static void step(void) {               // TICK_MS pass: every I/O thread returns from its poll, does its round and waits in the next one
    pthread_mutex_lock(&g_m);
    while (g_parked < g_threads) pthread_cond_wait(&g_c, &g_m);
    g_now += TICK_MS; connects(); g_parked = 0; g_round++;
    pthread_cond_broadcast(&g_c);
    while (g_parked < g_threads) pthread_cond_wait(&g_c, &g_m);
    pthread_mutex_unlock(&g_m);
}
int cplat_init(void) { return 0; }
void cplat_fini(void) {}
void cplat_mutex_init(cmutex *m) { pthread_mutex_init(m, NULL); }
void cplat_mutex_destroy(cmutex *m) { pthread_mutex_destroy(m); }
void cplat_lock(cmutex *m) { pthread_mutex_lock(m); }
void cplat_unlock(cmutex *m) { pthread_mutex_unlock(m); }
typedef struct { void (*fn)(void *); void *arg; int dev; } start;
static void *thread_main(void *p) {
    start s = *(start *)p; free(p);
    t_dev = s.dev; s.fn(s.arg);
    LOCKED(g_threads--; pthread_cond_broadcast(&g_c));
    return NULL;
}
int cplat_thread_start(cthread *t, void (*fn)(void *), void *arg) {
    start *s = malloc(sizeof *s); *s = (start){fn, arg, t_dev};
    LOCKED(g_threads++);
    return pthread_create(t, NULL, thread_main, s);
}
void cplat_thread_join(cthread t) {
    int before, left; LOCKED(before = g_threads);
    do { step(); LOCKED(left = g_threads); } while (left == before);
    pthread_join(t, NULL);
}
int64_t cplat_now_ms(void) { int64_t t; LOCKED(t = g_now); return t; }
void cplat_sleep_ns(int64_t ns) { for (int64_t t = 0; t < ns; t += TICK_MS * 1000000LL) step(); }
void cplat_random(void *p, size_t n) { static uint32_t x = 1; uint8_t *b = p; LOCKED(while (n--) { x = x * 1103515245u + 12345u; *b++ = (uint8_t)(x >> 16); }); }
csock cplat_udp_open(uint32_t ip, uint16_t port, uint16_t *bound) { (void)ip; int i; LOCKED(i = sock_new(t_dev)); if (bound) *bound = port; return i; }
csock cplat_tcp_listen(uint32_t ip, uint16_t port, uint16_t *bound) {
    (void)ip; int i;
    LOCKED(i = sock_new(t_dev); g_s[i].listening = 1; g_s[i].lport = port);
    *bound = port; return i;
}
csock cplat_tcp_accept(csock l, uint32_t *ip, uint16_t *port) {
    int got = CSOCK_BAD;
    LOCKED(for (int i = 0; i < SOCKS && got < 0; i++) if (g_s[i].used && g_s[i].up && !g_s[i].accepted && g_s[i].dev == g_s[l].dev && g_s[i].lport == g_s[l].lport) {
        g_s[i].accepted = 1; got = i; *ip = g_s[i].rip; *port = g_s[i].rport; });
    return got;
}
csock cplat_tcp_connect(uint32_t ip, uint16_t port) {
    int i;
    LOCKED(i = sock_new(t_dev); g_s[i].rip = ip; g_s[i].rport = port; g_s[i].accepted = 1; g_dials[0] += ip == g_room[0]; g_dials[1] += ip == g_room[1]);
    return i;
}
int cplat_tcp_connected(csock s) { int up; LOCKED(up = g_s[s].up); return up ? 1 : -1; }
int64_t cplat_send(csock s, const void *p, size_t n) {
    LOCKED(if (reaches(&g_s[s])) { sock *o = &g_s[g_s[s].peer]; o->rx = realloc(o->rx, o->n + n); memcpy(o->rx + o->n, p, n); o->n += n; });
    return (int64_t)n;
}
int64_t cplat_recv(csock s, void *p, size_t n) {
    int64_t k;
    LOCKED(sock *o = &g_s[s]; k = o->n ? (int64_t)(o->n < n ? o->n : n) : o->eof ? 0 : -1;
           if (k > 0) { memcpy(p, o->rx, (size_t)k); o->n -= (size_t)k; memmove(o->rx, o->rx + k, o->n); });
    return k;
}
int cplat_sendto(csock s, const void *p, size_t n, uint32_t ip, uint16_t port) { (void)s; (void)p; (void)n; (void)ip; (void)port; return 0; }
int64_t cplat_recvfrom(csock s, void *p, size_t n, uint32_t *ip, uint16_t *port) { (void)s; (void)p; (void)n; (void)ip; (void)port; return -1; }
void cplat_close(csock s) {
    if (s == CSOCK_BAD) return;
    LOCKED(if (g_s[s].peer >= 0) { if (reaches(&g_s[s])) g_s[g_s[s].peer].eof = 1; g_s[g_s[s].peer].peer = -1; } free(g_s[s].rx); g_s[s] = (sock){0});
}
int cplat_poll(cpollfd *f, int n, int ms) {
    (void)ms;
    pthread_mutex_lock(&g_m);
    unsigned r = g_round;
    g_parked++; pthread_cond_broadcast(&g_c);
    while (g_round == r) pthread_cond_wait(&g_c, &g_m);
    for (int i = 0; i < n; i++) {
        sock *s = &g_s[f[i].s]; int in = s->n || s->eof;
        for (int j = 0; s->listening && j < SOCKS; j++) in |= g_s[j].used && g_s[j].up && !g_s[j].accepted && g_s[j].dev == s->dev && g_s[j].lport == s->lport;
        f[i].got = f[i].want & ((in ? CP_IN : 0) | (s->up ? CP_OUT : 0));
    }
    pthread_mutex_unlock(&g_m);
    return n;
}
int cplat_route_ip(uint32_t *ip) { LOCKED(*ip = g_ip[t_dev]); return *ip ? 0 : -1; }
int cplat_local_addrs(caddr *out, int max, int profiles) { (void)max; (void)profiles; LOCKED(out[0] = (caddr){g_ip[t_dev], 0xFFFFFF00u, 0}); return 1; }

// ---------- the host's game, and the visitor's app and game ----------
static coop_node *g_visitor;
static char g_list[512];                // what the visitor's app found: a room a line, as LocalGame.spec writes them
coop_node *dm_coop_node_made(void) { return g_visitor; }
static void c_log(void *who, const char *l) { if (getenv("COOP_LOG")) fprintf(stderr, "%8lld %s: %s\n", (long long)cplat_now_ms(), (const char *)who, l); }
static void ok(uint32_t r, const char *what) { if (r) { fprintf(stderr, "%s: %x\n", what, r); exit(2); } }
static coop_node *node(int dev, char *who) {   // a ready start's node: DM_COOP=auto, DM_COOP_DISCOVERY=0
    coop_cfg c; char err[320] = "";
    if (coop_cfg_parse(&c, "auto", dev == HOST ? "11111111111111112222222222222222" : "33333333333333334444444444444444", err, sizeof err) != 1) ok(1, err);
    c.discovery = 0; c.hooks.log = c_log; c.hooks.user = who;
    t_dev = dev;
    coop_node *n = coop_create(&c);
    ok(coop_ldn_initialize(n), "Initialize");
    return n;
}
static void add(const char *name, uint32_t ip) {
    size_t k = strlen(g_list);
    snprintf(g_list + k, sizeof g_list - k, "%s\t%u.%u.%u.%u\t%u\n", name, ip >> 24, ip >> 16 & 0xFF, ip >> 8 & 0xFF, ip & 0xFF, COOP_PORT_DEFAULT);
}
static int look(void) {                 // a second of a game that looks for rooms: the app hands its list over, the game scans; the rooms the scan gave
    static uint8_t nets[8 * LDN_NETINFO]; int count = 0;
    int64_t end = cplat_now_ms() + 1000;
    nxhost_peanuts_local_hosts(g_list);
    ok(coop_ldn_scan(g_visitor, nets, &count, 8, NULL, 0), "Scan");
    while (cplat_now_ms() < end) step();
    return count;
}
enum { NONE, DIALLING, UP };
static int link_now(void) {             // the visitor's one link: none, being dialled, or up
    int r = NONE;
    LOCKED(for (int i = 0; i < SOCKS; i++) if (g_s[i].used && g_s[i].dev == VISITOR && g_s[i].rip) r = g_s[i].up ? UP : DIALLING);
    return r;
}

int main(int argc, char **argv) {
    const char *what = argc > 1 ? argv[1] : "";
    const uint32_t was = 0xC0A80114u, now = 0xC0A80137u;
    g_ip[HOST] = g_room[0] = was; g_ip[VISITOR] = 0xC0A80115u; g_room[1] = now;
    coop_node *host = node(HOST, "host");
    uint8_t netcfg[0x20] = {0}, sec[0x44] = {0}, user[0x30] = "host";
    netcfg[0x12] = 8;
    ok(coop_ldn_open_ap(host), "OpenAccessPoint"); ok(coop_ldn_create_network(host, netcfg, sec, user), "CreateNetwork");
    g_visitor = node(VISITOR, "visitor");
    ok(coop_ldn_open_station(g_visitor), "OpenStation");
    int typed = !strcmp(what, "typed");
    if (typed) add("code", was);
    add("Peanuts-a", was);
    for (int i = 0, k = 0; i < 5; i++) if ((k = look()) != 1 && i == 4) ok(1, "the room is not in the list");

    int want = !strcmp(what, "free") ? NONE : !strcmp(what, "dialled") ? DIALLING : UP;
    if (want != UP) {                   // the host's Wi-Fi goes, and the visitor's app has not noticed: its link ends and the old address is dialled in vain
        LOCKED(g_ip[HOST] = 0);
        while (link_now() == UP) step();
        while (link_now() != DIALLING) step();
        while (link_now() != want) step();
    }
    LOCKED(if (strcmp(what, "second")) g_ip[HOST] = now);   // "second": the host has both addresses, and the link's own stays good
    g_list[0] = 0;
    if (typed) add("code", was);
    add("Peanuts-a", now);
    LOCKED(g_dials[0] = g_dials[1] = 0);
    int64_t t0 = cplat_now_ms(), back = -1; int seen = 0;
    for (int i = 0; i < 60; i++) {
        int k = look();
        seen += k > 0;
        if (k && back < 0 && g_dials[1]) back = cplat_now_ms() - t0;
    }
    printf("old=%d new=%d back=%lld seen=%d\n", g_dials[0], g_dials[1], (long long)back, seen);
    coop_destroy(g_visitor); t_dev = HOST; coop_destroy(host);
    return 0;
}
'''


@unittest.skipUnless(shutil.which('clang') or shutil.which('cc'), 'no C compiler')
class RoomAddress(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.dir = tempfile.TemporaryDirectory(prefix='room_address_')
        d = Path(cls.dir.name)
        (d / 'disc.c').write_text(DISC, encoding='utf-8')
        (d / 'h.c').write_text(HARNESS, encoding='utf-8')
        cls.exe = d / 'h'
        r = subprocess.run([shutil.which('clang') or shutil.which('cc'), '-std=gnu11', '-O1', '-g', '-D_GNU_SOURCE', '-DNX_COOP_VENDOR=1', f'-I{COOP}',
                            f'-I{ROOT / "engine/peanuts"}', f'-I{ROOT / "engine/host"}', '-o', str(cls.exe), str(d / 'h.c'), str(d / 'disc.c'), *map(str, REAL),
                            '-lpthread'], capture_output=True, text=True)
        if r.returncode:
            cls.dir.cleanup()
            raise AssertionError(r.stderr)

    @classmethod
    def tearDownClass(cls):
        cls.dir.cleanup()

    def after(self, what):
        """The 60 seconds after the app learned the new address: dials to the old and the new one, ms until the room was back, seconds it was listed"""
        r = subprocess.run([str(self.exe), what], capture_output=True, text=True, timeout=120)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        return {k: int(v) for k, v in (f.split('=') for f in r.stdout.split())}

    def comes_back(self, what, within):
        got = self.after(what)
        self.assertEqual((got['old'], got['new']), (0, 1), f'dials after the address changed: {got}')
        self.assertTrue(0 < got['back'] <= within, f'the room is not back in the list within {within} ms: {got}')

    def test_no_link_when_it_changes(self):
        self.comes_back('free', 7000)

    def test_old_address_being_dialled(self):
        self.comes_back('dialled', 10000)

    def test_link_still_open(self):
        self.comes_back('open', 13000)   # the old link counts as lost after 10 s of silence

    def test_good_link_stays(self):
        # the host's other address: the link that works is not left for it
        self.assertEqual(self.after('second'), {'old': 0, 'new': 0, 'back': -1, 'seen': 60})

    def test_typed_address_stays(self):
        # the same room typed as a code: that address is the player's, and the room found nearby gets a link of its own
        got = self.after('typed')
        self.assertGreater(got['old'], 0, got)
        self.assertEqual(got['new'], 1, got)
        self.assertGreater(got['back'], 0, got)


if __name__ == '__main__':
    unittest.main()
