// Peanuts Co-op, ldn_mitm transport (DM_COOP=ldnmitm:<IPv4>[:port]): join a Ryujinx host that runs its
// local wireless in "ldn_mitm" mode. The control plane is ldn_mitm (spacemeowx2/ldn_mitm): a UDP Scan to
// the host's :11452 answered by a ScanResponse, then a TCP Connect carrying our NodeInfo answered by a
// SyncNetwork carrying the room's full NetworkInfo (0x480). The data plane is the real LAN: the room's
// NetworkInfo has the peers' real IPv4s, so each of the game's virtual UDP sockets becomes a real host UDP
// socket that sends to, and receives from, those addresses. This is a station only (the host is Ryujinx).
#include "coop_int.h"
#include <string.h>
#include <stdlib.h>
#ifndef _WIN32
#include <sys/socket.h>
#include <netinet/in.h>
#include <arpa/inet.h>
#include <unistd.h>
#include <sys/ioctl.h>
#endif

#define LDNM_MAGIC 0x11451400u
enum { LDNM_SCAN = 0, LDNM_SCANRESP = 1, LDNM_CONNECT = 2, LDNM_SYNC = 3 };
#define LDNM_MSG_DONTWAIT 0x80

static vsock *vget(coop_node *n, int fd) {
    if (fd < COOP_FD_BASE || fd >= COOP_FD_BASE + COOP_FD_MAX) return NULL;
    vsock *s = &n->sk[fd - COOP_FD_BASE];
    return s->used ? s : NULL;
}
static void sa_put_l(void *sa, uint32_t *salen, uint32_t ip, uint16_t port) {
    if (!sa || !salen) return;
    uint8_t b[16] = {16, 2, (uint8_t)(port >> 8), (uint8_t)port, (uint8_t)(ip >> 24), (uint8_t)(ip >> 16), (uint8_t)(ip >> 8), (uint8_t)ip};
    memcpy(sa, b, *salen < 16 ? *salen : 16); *salen = 16;
}
static void autobind_l(coop_node *n, vsock *s) {
    int used;
    do { s->port = n->next_eph++; if (n->next_eph < 49152) n->next_eph = 49152; used = 0;
         for (int i = 0; i < COOP_FD_MAX; i++) if (n->sk[i].used && n->sk[i].bound && n->sk[i].port == s->port) used = 1; } while (used);
    s->bound = 1; s->bind_ip = 0;
}
static void hdr_put(uint8_t *h, int type, uint16_t len) {
    put32(h, LDNM_MAGIC); h[4] = (uint8_t)type; h[5] = 0; put16(h + 6, len); put16(h + 8, 0); h[10] = h[11] = 0;
}
static int hdr_get(const uint8_t *h, int *type, int *comp, uint16_t *len) {
    if (get32(h) != LDNM_MAGIC) return -1;
    *type = h[4]; *comp = h[5]; *len = get16(h + 6); return 0;
}
static int zrle(uint8_t *out, int cap, const uint8_t *in, int n) {   // zero-RLE: 0x00 <count> adds count more zeros
    int o = 0, i = 0;
    while (i < n) {
        uint8_t c = in[i++];
        if (o < cap) out[o++] = c;
        if (c == 0 && i < n) { int k = in[i++]; for (int j = 0; j < k && o < cap; j++) out[o++] = 0; }
    }
    return o;
}
static int tcp_send_all(csock s, const void *b, size_t n) {
    const uint8_t *p = b; size_t o = 0; int64_t until = cplat_now_ms() + 3000;
    while (o < n) {
        int k = (int)send(s, (const char *)p + o, (int)(n - o), 0);
        if (k > 0) { o += (size_t)k; continue; }
        if (cplat_now_ms() > until) return -1;
        cpollfd f = {s, CP_OUT, 0}; cplat_poll(&f, 1, 50);
    }
    return 0;
}
static int tcp_recv_exact(csock s, void *b, size_t n, int timeout_ms) {
    uint8_t *p = b; size_t o = 0; int64_t until = cplat_now_ms() + timeout_ms;
    while (o < n) {
        int k = (int)recv(s, (char *)p + o, (int)(n - o), 0);
        if (k > 0) { o += (size_t)k; continue; }
        if (k == 0) return -1;
        if (cplat_now_ms() > until) return -1;
        cpollfd f = {s, CP_IN, 0}; cplat_poll(&f, 1, 50);
    }
    return 0;
}

// ---------- nn::ldn ----------
uint32_t ldnm_initialize(coop_node *n) {
    cplat_lock(&n->life); cnode_lock(n);
    uint32_t r = 0;
    if (n->ls == COOP_LS_NONE) {
        if (n->ldnm_udp == CSOCK_BAD) { uint16_t b = 0; n->ldnm_udp = cplat_udp_open(0, 0, &b); }
        if (n->ldnm_udp == CSOCK_BAD) { coop_logf(n, "ldnmitm: no UDP socket"); r = COOP_LDN_DEVICE_DISABLED; }
        else {
            int on = 1; setsockopt(n->ldnm_udp, SOL_SOCKET, SO_BROADCAST, (const char *)&on, sizeof on);
            n->reason = COOP_DR_NONE; cldn_set_state(n, COOP_LS_INITIALIZED);
            coop_logf(n, "ldnmitm: station initialized, host %u.%u.%u.%u:%u", n->cfg.addr >> 24, n->cfg.addr >> 16 & 0xFF, n->cfg.addr >> 8 & 0xFF, n->cfg.addr & 0xFF, n->cfg.port);
        }
    }
    cnode_unlock(n); cplat_unlock(&n->life);
    return r;
}
void ldnm_finalize(coop_node *n) {
    cplat_lock(&n->life); cnode_lock(n);
    if (n->ldnm_tcp != CSOCK_BAD) { cplat_close(n->ldnm_tcp); n->ldnm_tcp = CSOCK_BAD; }
    if (n->ldnm_udp != CSOCK_BAD) { cplat_close(n->ldnm_udp); n->ldnm_udp = CSOCK_BAD; }
    for (int i = 0; i < COOP_FD_MAX; i++) { vsock *s = &n->sk[i]; if (s->real_open) { cplat_close(s->real); s->real = CSOCK_BAD; s->real_open = 0; } }
    n->have_info = 0; n->subnet = 0;
    if (n->ls != COOP_LS_NONE) cldn_set_state(n, COOP_LS_NONE);
    cnode_unlock(n); cplat_unlock(&n->life);
}
uint32_t ldnm_open_station(coop_node *n) {
    cnode_lock(n);
    if (n->ls == COOP_LS_INITIALIZED) { n->reason = COOP_DR_NONE; cldn_set_state(n, COOP_LS_STATION); }
    cnode_unlock(n);
    return n->ls == COOP_LS_STATION || n->ls == COOP_LS_STATION_CONNECTED ? 0 : COOP_LDN_INVALID_STATE;
}
uint32_t ldnm_close_station(coop_node *n) {
    cnode_lock(n);
    if (n->ldnm_tcp != CSOCK_BAD) { cplat_close(n->ldnm_tcp); n->ldnm_tcp = CSOCK_BAD; }
    n->have_info = 0;
    if (n->ls == COOP_LS_STATION || n->ls == COOP_LS_STATION_CONNECTED) cldn_set_state(n, COOP_LS_INITIALIZED);
    cnode_unlock(n);
    return 0;
}
uint32_t ldnm_scan(coop_node *n, void *out, int *count, int max) {
    if (count) *count = 0;
    cnode_lock(n);
    int ok = n->ls == COOP_LS_STATION || n->ls == COOP_LS_STATION_CONNECTED || n->ls == COOP_LS_INITIALIZED;
    csock u = n->ldnm_udp; uint32_t pinned = n->cfg.addr; uint16_t port = n->cfg.port;
    cnode_unlock(n);
    if (!ok || u == CSOCK_BAD) return COOP_LDN_INVALID_STATE;
    uint8_t pkt[12]; hdr_put(pkt, LDNM_SCAN, 0);
    if (pinned) {
        cplat_sendto(u, pkt, sizeof pkt, pinned, port);
    } else {
        caddr a[8]; int na = cplat_local_addrs(a, 8, 0);
        for (int i = 0; i < na; i++) {
            if (!a[i].mask || a[i].mask == 0xFFFFFFFFu) continue;
            uint32_t net = a[i].ip & a[i].mask, bcast = a[i].ip | ~a[i].mask;
            // A UDP broadcast Scan provokes AddressNotAvailable/MessageSize in a host that binds the subnet broadcast
            // address (Ryujinx on macOS does), so discover by unicast instead: one Scan to each host on the local
            // subnet (a /23 at most: 510 addresses); ARP resolves the one that answers.
            if ((~a[i].mask) <= 512) for (uint32_t h = net + 1; h != bcast; h++) cplat_sendto(u, pkt, sizeof pkt, h, port);
        }
    }
    int64_t until = cplat_now_ms() + 1500, first = -1;
    uint8_t buf[2048], seen[16][16]; int got_n = 0;   // up to 16 rooms; the caller's buffer holds max
    while (cplat_now_ms() < until) {
        uint32_t ip = 0; uint16_t rport = 0;
        int64_t r = cplat_recvfrom(u, buf, sizeof buf, &ip, &rport);
        if (r >= 12) {
            int ty, cm; uint16_t ln;
            if (!hdr_get(buf, &ty, &cm, &ln) && ty == LDNM_SCANRESP) {
                uint8_t ni[LDN_NETINFO]; int got;
                if (cm == 1) got = zrle(ni, sizeof ni, buf + 12, ln);
                else { got = ln > (int)sizeof ni ? (int)sizeof ni : ln; memcpy(ni, buf + 12, (size_t)got); }
                int dup = 0;
                for (int k = 0; k < got_n; k++) if (!memcmp(seen[k], ni, 16)) dup = 1;
                if (got >= LDN_NETINFO && !dup && out && got_n < max && got_n < 16) {
                    memcpy((uint8_t *)out + (size_t)got_n * LDN_NETINFO, ni, LDN_NETINFO); memcpy(seen[got_n], ni, 16); got_n++;
                    coop_logf(n, "ldnmitm: scan found a host at %u.%u.%u.%u (%u/%u nodes)", ip >> 24, ip >> 16 & 0xFF, ip >> 8 & 0xFF, ip & 0xFF, ni[0x67], ni[0x66]);
                    if (first < 0) first = cplat_now_ms();
                }
            }
        }
        if (got_n >= max) break;
        if (first >= 0 && cplat_now_ms() >= first + 200) break;   // a short window for the other hosts, then stop
        cplat_sleep_ns(1000000);
    }
    if (count) *count = got_n;
    if (!got_n) coop_logf(n, "ldnmitm: no ScanResponse from the %s", pinned ? "host" : "LAN");
    return 0;
}
uint32_t ldnm_connect(coop_node *n, const void *info, const void *sec, const void *user, int version) {
    (void)sec;
    uint32_t host; uint16_t port;
    cnode_lock(n);
    if (n->ls != COOP_LS_STATION) { cnode_unlock(n); return COOP_LDN_INVALID_STATE; }
    host = n->cfg.addr; port = n->cfg.port;
    if (!host && info) host = get32((const uint8_t *)info + 0x68);   // the host node's IPv4 in the scanned NetworkInfo (Ryujinx sets it to its LAN address)
    if (!host || host == 0xFFFFFFFFu) { cnode_unlock(n); coop_logf(n, "ldnmitm: no host to join (none discovered or pinned)"); return COOP_LDN_CONNECT_NOT_FOUND; }
    n->ldnm_tcp = cplat_tcp_connect(host, port);
    cnode_unlock(n);
    if (n->ldnm_tcp == CSOCK_BAD) { coop_logf(n, "ldnmitm: TCP connect failed"); return COOP_LDN_CONNECT_NOT_FOUND; }
    int64_t until = cplat_now_ms() + 3000; int conn = -1;
    while (cplat_now_ms() < until) { cpollfd f = {n->ldnm_tcp, CP_OUT | CP_ERR, 0}; cplat_poll(&f, 1, 100); if (f.got & (CP_OUT | CP_ERR)) { conn = cplat_tcp_connected(n->ldnm_tcp); break; } }
    if (conn != 1) { cplat_close(n->ldnm_tcp); n->ldnm_tcp = CSOCK_BAD; coop_logf(n, "ldnmitm: TCP session did not connect"); return COOP_LDN_CONNECT_TIMEOUT; }
    uint32_t myip = 0; cplat_route_ip(&myip);
    uint8_t nd[0x40]; memset(nd, 0, sizeof nd);
    put32(nd, myip);                                              // NodeInfo.Ipv4: little-endian, as the host writes it
    nd[4] = 0x02; nd[5] = 0x00; nd[6] = (uint8_t)(myip >> 24); nd[7] = (uint8_t)(myip >> 16); nd[8] = (uint8_t)(myip >> 8); nd[9] = (uint8_t)myip;   // fake MAC 02:00:<ip>
    nd[0xA] = 1; nd[0xB] = 1;                                     // NodeId, IsConnected
    if (user) memcpy(nd + 0xC, user, 0x20); nd[0x2C] = 0;          // UserName[33] from UserConfig
    nd[0x2D] = n->cfg.platform ? n->cfg.platform : 1;             // Platform
    put16(nd + 0x2E, (uint16_t)version);                          // LocalCommunicationVersion
    uint8_t pkt[12 + 0x40]; hdr_put(pkt, LDNM_CONNECT, 0x40); memcpy(pkt + 12, nd, 0x40);
    if (tcp_send_all(n->ldnm_tcp, pkt, sizeof pkt)) { cplat_close(n->ldnm_tcp); n->ldnm_tcp = CSOCK_BAD; return COOP_LDN_CONNECT_TIMEOUT; }
    uint8_t hdr[12];
    while (tcp_recv_exact(n->ldnm_tcp, hdr, 12, 3000) == 0) {
        int ty, cm; uint16_t ln;
        if (hdr_get(hdr, &ty, &cm, &ln) || ln > 0x800) break;
        uint8_t body[0x800];
        if (tcp_recv_exact(n->ldnm_tcp, body, ln, 3000)) break;
        if (ty == LDNM_SYNC) {
            uint8_t ni[LDN_NETINFO]; int got;
            if (cm == 1) got = zrle(ni, sizeof ni, body, ln);
            else { got = ln > (int)sizeof ni ? (int)sizeof ni : ln; memcpy(ni, body, (size_t)got); }
            if (got >= LDN_NETINFO) {
                cnode_lock(n);
                memcpy(n->info, ni, LDN_NETINFO); n->have_info = 1; n->info_gen++;
                n->self = 1;
                for (int k = 0; k < (int)ni[0x67] && k < LDN_NODES; k++) if (get32(ni + 0x68 + k * 0x40) == myip) n->self = k;
                cldn_set_state(n, COOP_LS_STATION_CONNECTED);
                cnode_unlock(n);
                coop_logf(n, "ldnmitm: joined, %u node(s), we are node %d", ni[0x67], n->self);
                return 0;
            }
        }
    }
    cplat_close(n->ldnm_tcp); n->ldnm_tcp = CSOCK_BAD;
    coop_logf(n, "ldnmitm: no SyncNetwork from the host");
    return COOP_LDN_CONNECT_TIMEOUT;
}
uint32_t ldnm_disconnect(coop_node *n) {
    cnode_lock(n);
    if (n->ldnm_tcp != CSOCK_BAD) { cplat_close(n->ldnm_tcp); n->ldnm_tcp = CSOCK_BAD; }
    n->have_info = 0;
    if (n->ls == COOP_LS_STATION_CONNECTED) { n->reason = COOP_DR_BY_USER; cldn_set_state(n, COOP_LS_STATION); }
    cnode_unlock(n);
    return 0;
}
uint32_t ldnm_network_info(coop_node *n, void *out) {
    cnode_lock(n);
    uint32_t r = COOP_LDN_INVALID_STATE;
    if (n->ls == COOP_LS_STATION_CONNECTED && n->have_info) { memcpy(out, n->info, LDN_NETINFO); r = 0; }
    cnode_unlock(n);
    return r;
}
uint32_t ldnm_ipv4(coop_node *n, uint32_t *ip, uint32_t *mask) {
    cnode_lock(n);
    int ok = n->ls == COOP_LS_STATION_CONNECTED && n->have_info;
    uint32_t v = ok ? get32(n->info + 0x68 + n->self * 0x40) : 0;
    cnode_unlock(n);
    if (ip) *ip = v;
    if (mask) *mask = 0xFFFFFF00u;
    return ok ? 0 : COOP_LDN_INVALID_STATE;
}
uint32_t ldnm_network_config(coop_node *n, void *out) {
    uint8_t *o = out;
    cnode_lock(n);
    uint32_t r = 0;
    if (n->ls == COOP_LS_STATION_CONNECTED && n->have_info) {
        memset(o, 0, 0x20); memcpy(o, n->info, 0x10);
        put16(o + 0x10, get16(n->info + 0x48)); o[0x12] = n->info[0x66];
        put16(o + 0x14, get16(n->info + 0x68 + n->self * 0x40 + 0x2E));
    } else r = COOP_LDN_INVALID_STATE;
    cnode_unlock(n);
    return r;
}
uint32_t ldnm_security_parameter(coop_node *n, void *out) {
    uint8_t *o = out;
    cnode_lock(n);
    uint32_t r = 0;
    if (n->ls == COOP_LS_STATION_CONNECTED && n->have_info) { memcpy(o, n->info + 0x50, 16); memcpy(o + 16, n->info + 0x10, 16); }
    else r = COOP_LDN_INVALID_STATE;
    cnode_unlock(n);
    return r;
}

// ---------- nn::socket on the real LAN ----------
void ldnm_attach_socket(coop_node *n, vsock *s) {
    (void)n;
    if (s->real_open) return;
    uint16_t b = 0; s->real = cplat_udp_open(0, 0, &b); s->real_open = s->real != CSOCK_BAD;
    if (s->real_open) { int on = 1; setsockopt(s->real, SOL_SOCKET, SO_BROADCAST, (const char *)&on, sizeof on); }
    s->real_port = b;
}
// The host sends the game's data to our NodeInfo.Ipv4 at the game's own port (both run the same game, so the
// port matches), so the real socket must listen on that port, not the ephemeral one it opened with.
void ldnm_bind_socket(coop_node *n, vsock *s) {
    if (!s->real_open || !s->bound || !s->port || s->real_port == s->port) return;
    uint16_t b = 0; csock r = cplat_udp_open(0, s->port, &b);
    if (r == CSOCK_BAD) { coop_logf(n, "ldnmitm: cannot listen on UDP %u for the game, keeping %u", s->port, s->real_port); return; }
    int on = 1; setsockopt(r, SOL_SOCKET, SO_BROADCAST, (const char *)&on, sizeof on);
    cplat_close(s->real); s->real = r; s->real_open = 1; s->real_port = b;
    coop_logf(n, "ldnmitm: real UDP listens on %u for the game's %u", b, s->port);
}
void ldnm_close_socket(coop_node *n, vsock *s) {
    (void)n;
    if (s->real_open) { cplat_close(s->real); s->real = CSOCK_BAD; s->real_open = 0; }
}
int ldnm_ioctl_read(coop_node *n, vsock *s, uint32_t request, void *data) {
    (void)n;
    if (request != 0x4004667Fu) return -25;   // V_FIONREAD
    if (!s->real_open) { if (data) { int32_t z = 0; memcpy(data, &z, 4); } return 0; }
#ifdef _WIN32
    u_long v = 0; ioctlsocket(s->real, FIONREAD, &v);
#else
    int v = 0; ioctl(s->real, FIONREAD, &v);
#endif
    if (data) memcpy(data, &v, 4);
    return 0;
}
int64_t ldnm_vnet_sendto(coop_node *n, int fd, const void *buf, uint64_t len, int flags, const void *sa, uint32_t salen) {
    (void)flags;
    const uint8_t *a = sa;
    uint16_t dport = 0; uint32_t dst = 0;
    if (a && salen >= 8) { dport = (uint16_t)(a[2] << 8 | a[3]); dst = (uint32_t)a[4] << 24 | (uint32_t)a[5] << 16 | (uint32_t)a[6] << 8 | a[7]; }
    if (len > COOP_DGRAM_MAX) return -COOP_EMSGSIZE;
    cnode_lock(n);
    vsock *s = vget(n, fd);
    if (!s || !s->real_open) { cnode_unlock(n); return -COOP_EBADF; }
    if (!(a && salen >= 8)) { if (!s->connected) { cnode_unlock(n); return -39; } dport = s->peer_port; dst = s->peer_ip; }
    if (!s->bound) autobind_l(n, s);
    ldnm_bind_socket(n, s);
    int r = cplat_sendto(s->real, buf, (size_t)len, dst, dport);
    cnode_unlock(n);
    return r == 0 ? (int64_t)len : -COOP_ENETUNREACH;
}
int64_t ldnm_vnet_recvfrom(coop_node *n, int fd, void *buf, uint64_t len, int flags, void *sa, uint32_t *salen) {
    int64_t until = -1;
    cnode_lock(n);
    for (;;) {
        vsock *s = vget(n, fd);
        if (!s || !s->real_open) { cnode_unlock(n); return -COOP_EBADF; }
        ldnm_bind_socket(n, s);
        uint32_t ip = 0; uint16_t port = 0;
        int64_t r = cplat_recvfrom(s->real, buf, (size_t)len, &ip, &port);
        if (r >= 0) { sa_put_l(sa, salen, ip, port); cnode_unlock(n); return r; }
        if (r == -3) { cnode_unlock(n); return -COOP_EMSGSIZE; }
        if (s->nonblock || (flags & LDNM_MSG_DONTWAIT)) { cnode_unlock(n); return -COOP_EAGAIN; }
        if (s->rcvtimeo_ms && until < 0) until = cplat_now_ms() + s->rcvtimeo_ms;
        if (until >= 0 && cplat_now_ms() >= until) { cnode_unlock(n); return -COOP_EAGAIN; }
        cldn_wait(n, 1000000);
    }
}
int ldnm_vnet_poll(coop_node *n, coop_pollfd *fds, uint64_t nfds, int timeout_ms) {
    cpollfd pf[COOP_FD_MAX]; int map[COOP_FD_MAX]; int nf = 0;
    cnode_lock(n);
    for (uint64_t i = 0; i < nfds; i++) {
        fds[i].revents = 0;
        vsock *s = vget(n, (int)fds[i].fd);
        if (nf < COOP_FD_MAX && s && s->real_open) { pf[nf].s = s->real; pf[nf].want = (fds[i].events & COOP_POLLIN ? CP_IN : 0) | CP_OUT; pf[nf].got = 0; map[nf] = (int)i; nf++; }
    }
    cnode_unlock(n);
    if (nf == 0) { if (timeout_ms > 0) cplat_sleep_ns((int64_t)timeout_ms * 1000000); return 0; }
    cplat_poll(pf, nf, timeout_ms < 0 ? 100 : timeout_ms);
    int ready = 0;
    cnode_lock(n);
    for (int j = 0; j < nf; j++) {
        int rv = 0;
        if (pf[j].got & CP_IN) rv |= COOP_POLLIN | COOP_POLLRDNORM;
        if (pf[j].got & CP_OUT) rv |= COOP_POLLOUT;
        fds[map[j]].revents = rv; if (rv) ready++;
    }
    cnode_unlock(n);
    return ready;
}
static int bit(const uint64_t *set, int i) { return (int)(set[i >> 6] >> (i & 63) & 1); }
static void clr(uint64_t *set, int i) { set[i >> 6] &= ~(1ull << (i & 63)); }
int ldnm_vnet_select(coop_node *n, int nfds, uint64_t *rd, uint64_t *wr, uint64_t *ex, int timeout_ms) {
    cpollfd pf[COOP_FD_MAX]; int kind[COOP_FD_MAX], idx[COOP_FD_MAX], nf = 0;
    cnode_lock(n);
    int hi = nfds < COOP_FD_BASE + COOP_FD_MAX ? nfds : COOP_FD_BASE + COOP_FD_MAX;
    for (int fd = COOP_FD_BASE; fd < hi; fd++) {
        int r = rd && bit(rd, fd), w = wr && bit(wr, fd), e = ex && bit(ex, fd);
        if (!r && !w && !e) continue;
        vsock *s = vget(n, fd);
        if (!s || !s->real_open) { if (nf < COOP_FD_MAX) { pf[nf].s = CSOCK_BAD; pf[nf].want = 0; pf[nf].got = 0; kind[nf] = (r?1:0)|(w?2:0)|(e?4:0); idx[nf] = fd; nf++; } continue; }
        if (nf < COOP_FD_MAX) { pf[nf].s = s->real; pf[nf].want = (r ? CP_IN : 0) | (w ? CP_OUT : 0) | (e ? CP_ERR : 0); pf[nf].got = 0; kind[nf] = (r?1:0)|(w?2:0)|(e?4:0); idx[nf] = fd; nf++; }
    }
    cnode_unlock(n);
    if (nf) cplat_poll(pf, nf, timeout_ms < 0 ? 100 : timeout_ms); else if (timeout_ms > 0) cplat_sleep_ns((int64_t)timeout_ms * 1000000);
    int ready = 0;
    cnode_lock(n);
    if (rd) for (int i = COOP_FD_BASE; i < hi; i++) clr(rd, i);
    if (wr) for (int i = COOP_FD_BASE; i < hi; i++) clr(wr, i);
    if (ex) for (int i = COOP_FD_BASE; i < hi; i++) clr(ex, i);
    for (int j = 0; j < nf; j++) {
        int fd = idx[j]; if (pf[j].s == CSOCK_BAD) continue;
        if ((kind[j] & 1) && (pf[j].got & CP_IN)) { rd[fd >> 6] |= 1ull << (fd & 63); ready++; }
        if ((kind[j] & 2) && (pf[j].got & CP_OUT)) { wr[fd >> 6] |= 1ull << (fd & 63); ready++; }
        if ((kind[j] & 4) && (pf[j].got & CP_ERR)) { ex[fd >> 6] |= 1ull << (fd & 63); ready++; }
    }
    cnode_unlock(n);
    return ready;
}
