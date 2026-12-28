// Offline process-local IPv4 UDP loopback unit test (hle_net.c), ported from seedds/nxnative (MIT, commit 72047f1a).
// Verifies RakNet's offline self-test, datagram/peek/connect/fcntl/ioctl semantics, poll/select with eventfds,
// native-wait bracketing, bounded receive queues, close/reuse generation wakeups, SO_REUSEADDR specificity,
// and that remote addresses and TCP/IPv6 stay ENETDOWN without opening any host socket.
#include "../hle_net.c"
#include <assert.h>
#include <stdio.h>
#include <time.h>

static __thread int t_native;
static _Atomic int g_native_in;
void dm_thread_native_wait(int entering) { if (entering) { t_native++; g_native_in++; } else if (t_native > 0) t_native--; else abort(); }
void dm_guest_sleep_ns(int64_t ns) { struct timespec ts = {ns / 1000000000, ns % 1000000000}; nanosleep(&ts, NULL); }
static int g_errno;
static int *errno_loc(void) { return &g_errno; }
void *guest_sym(const char *name) { return !strcmp(name, "__errno_location") ? (void *)errno_loc : NULL; }

static void address(uint8_t out[16], uint32_t ip, unsigned port) {
    uint8_t b[16] = {16, 2, (uint8_t)(port >> 8), (uint8_t)port, (uint8_t)(ip >> 24), (uint8_t)(ip >> 16), (uint8_t)(ip >> 8), (uint8_t)ip};
    memcpy(out, b, sizeof b);
}
static unsigned port_of(const uint8_t a[16]) { return (unsigned)a[2] << 8 | a[3]; }
static int bound(uint32_t ip, uint8_t a[16]) {
    int s = h_nsk_Socket(2, 2, 0); assert(s >= UDP_BASE && s < UDP_BASE + UDP_MAX);
    address(a, ip, 0); assert(h_nsk_Bind(s, a, 16) == 0);
    unsigned n = 16; assert(h_nsk_GetSockName(s, a, &n) == 0 && n == 16 && port_of(a));
    return s;
}
typedef struct { int fd; _Atomic int entered; long result; int error; } wait_arg;
static void *receiver(void *p) {
    wait_arg *a = p; uint32_t value; atomic_store(&a->entered, 1);
    a->result = h_sk_Recv(a->fd, &value, sizeof value, 0); a->error = h_sk_GetLastError();
    return NULL;
}
static void *delayed_sender(void *p) {
    uint8_t *addr = p; dm_guest_sleep_ns(20000000);
    int s = h_nsk_Socket(2, 2, 17); assert(s >= UDP_BASE);
    assert(dm_sk_sendto(s, "ping", 4, 0, addr, 16) == 4);
    assert(h_sk_Close(s) == 0);
    return NULL;
}

int main(void) {
    uint8_t a[16], b[16], from[16]; char data[64] = {0}; unsigned n;
    int event = h_sk_EventFd(0, 6); assert(event >= EFD_BASE && event < UDP_BASE);
    int self = bound(0, a); unsigned port = port_of(a); address(a, 0x7f000001, port);
    // RakNet's offline startup: two UDP descriptors, ANY/loopback bind, four bytes sent to the sender itself.
    int other = bound(0x7f000001, b);
    assert(dm_sk_sendto(self, "test", 4, 0, a, 16) == 4);
    uint32_t avail = 0; assert(dm_sk_ioctl(self, SK_FIONREAD, &avail, sizeof avail) == 0 && avail == 4);
    n = sizeof from; assert(h_sk_RecvFrom(self, data, sizeof data, SK_MSG_DONTWAIT, from, &n) == 4 && !memcmp(data, "test", 4));
    assert(n == 16 && from[4] == 127 && port_of(from) == port);
    assert(h_sk_Recv(self, data, sizeof data, SK_MSG_DONTWAIT) == -1 && h_sk_GetLastError() == SK_EAGAIN_OFF && g_errno == LIBC_EAGAIN);

    // Both local endpoints can exchange datagrams. Peek leaves the entire packet queued; a short receive consumes the remainder.
    assert(dm_sk_sendto(self, "abcdef", 6, 0, b, 16) == 6);
    assert(h_sk_Recv(other, data, 2, SK_MSG_PEEK) == 2 && !memcmp(data, "ab", 2));
    assert(h_sk_Recv(other, data, 3, 0) == 3 && !memcmp(data, "abc", 3));
    assert(h_sk_Recv(other, data, sizeof data, SK_MSG_DONTWAIT) == -1 && h_sk_GetLastError() == SK_EAGAIN_OFF);
    assert(dm_sk_sendto(self, NULL, 0, 0, b, 16) == 0);
    sk_pollfd poll = {other, SK_POLLIN, 0}; assert(h_sk_Poll(&poll, 1, 0) == 1); assert(h_sk_Recv(other, data, sizeof data, 0) == 0);

    // Connect filters the incoming peer, and Send/Recv use the same queue. Fcntl and FIONBIO toggle nonblocking mode.
    assert(h_nsk_Connect(self, b, 16) == 0 && h_nsk_Connect(other, a, 16) == 0);
    assert(h_nsk_Send(self, "peer", 4, 0) == 4 && h_nsk_Recv(other, data, sizeof data, 0) == 4);
    assert(h_nsk_Fcntl(other, SK_F_SETFL, SK_NONBLOCK) == 0 && h_nsk_Fcntl(other, SK_F_GETFL, 0) == SK_NONBLOCK);
    assert(h_nsk_Recv(other, data, sizeof data, 0) == -1 && h_sk_GetLastError() == SK_EAGAIN_OFF);
    int nbio = 0; assert(dm_sk_ioctl(other, SK_FIONBIO, &nbio, sizeof nbio) == 0 && h_nsk_Fcntl(other, SK_F_GETFL, 0) == 0);
    nbio = 1; assert(dm_sk_ioctl(other, SK_FIONBIO, &nbio, sizeof nbio) == 0 && (h_nsk_Fcntl(other, SK_F_GETFL, 0) & SK_NONBLOCK));
    n = 16; assert(h_nsk_GetPeerName(other, from, &n) == 0 && !memcmp(from, a, 16));
    int stranger = h_nsk_Socket(2, 2, 0); assert(stranger >= UDP_BASE && dm_sk_sendto(stranger, "drop", 4, 0, b, 16) == 4);
    assert(h_nsk_Recv(other, data, sizeof data, 0) == -1 && h_sk_GetLastError() == SK_EAGAIN_OFF);
    assert(h_sk_Close(stranger) == 0);

    // Remote traffic and TCP/IPv6 never become host network activity.
    uint8_t remote[16]; address(remote, 0x08080808, 53);
    assert(dm_sk_sendto(self, "dns", 3, 0, remote, 16) == -1 && h_sk_GetLastError() == SK_ENETDOWN_OFF);
    assert(h_nsk_Connect(other, remote, 16) == -1 && h_sk_GetLastError() == SK_ENETDOWN_OFF);
    assert(h_nsk_Socket(2, 1, 0) == -1 && h_nsk_Socket(10, 2, 0) == -1);
    assert(dm_sk_sendto(self, data, SK_UDP_MAX + 1, 0, a, 16) == -1 && h_sk_GetLastError() == SK_EMSGSIZE_OFF);

    // Poll and Select observe UDP and EventFd together, including an arrival after the wait starts.
    assert(h_nsk_Fcntl(other, SK_F_SETFL, 0) == 0); pthread_t thread;
    assert(pthread_create(&thread, NULL, delayed_sender, b) == 0);
    uint8_t unspec[16] = {0}; assert(h_nsk_Connect(other, unspec, 16) == 0);
    int in0 = atomic_load(&g_native_in);
    assert(h_sk_Poll(&poll, 1, 1000) == 1 && poll.revents == SK_POLLIN && atomic_load(&g_native_in) > in0 && t_native == 0);
    pthread_join(thread, NULL);
    assert(h_sk_EventFdWrite(event, 1) == 0);
    uint64_t rs[16] = {0}; rs[event >> 6] |= 1ull << (event & 63); rs[other >> 6] |= 1ull << (other & 63);
    int64_t zero[2] = {0, 0};
    assert(h_sk_Select(other + 1, rs, NULL, NULL, zero) == 2 && (rs[event >> 6] >> (event & 63) & 1) && (rs[other >> 6] >> (other & 63) & 1));
    assert(h_sk_Recv(other, data, sizeof data, 0) == 4 && !memcmp(data, "ping", 4));
    uint64_t count = 0; assert(h_sk_EventFdRead(event, &count) == 0 && count == 1);
    count = 7; assert(h_nsk_Write(event, &count, sizeof count) == (long)sizeof count);
    count = 0; assert(h_nsk_Read(event, &count, sizeof count) == (long)sizeof count && count == 7);

    // Excess datagrams are dropped at the receiver; bounded queue pressure never blocks a sender.
    for (unsigned i = 0; i < SK_PACKET_MAX + 10; i++) assert(h_nsk_Send(self, "q", 1, 0) == 1);
    unsigned received = 0;
    while (h_sk_Recv(other, data, sizeof data, SK_MSG_DONTWAIT) >= 0) received++;
    assert(received == SK_PACKET_MAX && h_sk_GetLastError() == SK_EAGAIN_OFF);

    // A closed receiver wakes with EBADF even when its descriptor number is immediately reused.
    wait_arg arg = {.fd = other}; assert(pthread_create(&thread, NULL, receiver, &arg) == 0);
    while (!atomic_load(&arg.entered)) dm_guest_sleep_ns(1000000);
    dm_guest_sleep_ns(20000000); assert(h_sk_Close(other) == 0);
    int reused = h_nsk_Socket(2, 2, 0); assert(reused == other);
    pthread_join(thread, NULL); assert(arg.result == -1 && arg.error == SK_EBADF);

    // Receive timeouts terminate a blocked wait; unsupported options are errors.
    int64_t timeout[2] = {0, 20000}; assert(h_nsk_SetSockOpt(reused, 0xffff, 0x1006, timeout, sizeof timeout) == 0);
    uint64_t start = sk_mono_ns();
    assert(h_nsk_Recv(reused, data, sizeof data, 0) == -1 && h_sk_GetLastError() == SK_EAGAIN_OFF && sk_mono_ns() - start >= 15000000);
    int v = 1; assert(h_nsk_SetSockOpt(reused, 0xffff, 0x12345, &v, sizeof v) == -1);
    assert(h_sk_Close(reused) == 0 && h_sk_Close(self) == 0 && h_sk_Close(event) == 0);

    // SO_REUSEADDR permits a wildcard/specific-address overlap; delivery chooses the more specific local binding.
    int wildcard = bound(0, a), specific = h_nsk_Socket(2, 2, 0); assert(specific >= UDP_BASE);
    v = 1; assert(h_nsk_SetSockOpt(wildcard, 0xffff, 4, &v, sizeof v) == 0 && h_nsk_SetSockOpt(specific, 0xffff, 4, &v, sizeof v) == 0);
    address(b, 0x7f000001, port_of(a)); assert(h_nsk_Bind(specific, b, 16) == 0);
    assert(dm_sk_sendto(wildcard, "specific", 8, 0, b, 16) == 8);
    assert(h_sk_Recv(specific, data, sizeof data, SK_MSG_DONTWAIT) == 8 && !memcmp(data, "specific", 8));
    assert(h_sk_Recv(wildcard, data, sizeof data, SK_MSG_DONTWAIT) == -1 && h_sk_GetLastError() == SK_EAGAIN_OFF);
    int clash = h_nsk_Socket(2, 2, 0); assert(clash >= UDP_BASE && h_nsk_Bind(clash, b, 16) == -1 && h_sk_GetLastError() == SK_EADDRINUSE_OFF);
    assert(h_sk_Close(clash) == 0 && h_sk_Close(specific) == 0 && h_sk_Close(wildcard) == 0);
    puts("ok t_net_loopback");
    return 0;
}
