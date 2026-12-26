// eventfd unit test (hle_net.c): the counter's read / write semantics, the semaphore flag, nonblocking reads and their errno (the socket error code and the C library's),
// poll and select readiness, a poll woken by a write from another thread, fcntl's O_NONBLOCK, close, and that other descriptors are offline sockets (a poll on one reports nothing ready).
// gRPC's poller (The Legend of Zelda: Ocarina of Time) checks for an eventfd, then drains one with EAGAIN and EINTR handled as on Linux. Expected values are written by hand.
#include "../hle_net.c"
// the native waits (hle_thread.c dm_thread_native_wait) a Poll's waits are bracketed with: entries, and the sleeps and eventfd waits made inside one
static __thread int t_native; static _Atomic int g_native_in, g_slept_in, g_slept_out;
void dm_thread_native_wait(int entering) { if (entering) { t_native++; g_native_in++; } else if (t_native > 0) t_native--; else abort(); }
void dm_guest_sleep_ns(int64_t ns) { if (t_native) g_slept_in++; else g_slept_out++; struct timespec t = {ns / 1000000000, ns % 1000000000}; nanosleep(&t, NULL); }

static int g_errno;
static int *errno_loc(void) { return &g_errno; }   // the guest's __errno_location
void *guest_sym(const char *name) { return !strcmp(name, "__errno_location") ? (void *)errno_loc : NULL; }
static int checks, fails;
#define CHECK(c, s) do { checks++; int ok_ = !!(c); fails += !ok_; printf("%s %s\n", ok_ ? "✓" : "✗", s); } while (0)
static uint64_t now_ms(void) { struct timespec t; clock_gettime(CLOCK_MONOTONIC, &t); return (uint64_t)t.tv_sec * 1000 + (uint64_t)t.tv_nsec / 1000000; }
static int g_wfd;
static int g_lfd; static _Atomic int g_accepted; static int g_accept_err;
static void *late_accept(void *p) { (void)p; int r = h_sk_Accept(g_lfd, NULL, NULL); g_accept_err = t_skerr; atomic_store(&g_accepted, r == -1 ? 1 : 2); return NULL; }
static void *late_write(void *p) { (void)p; dm_guest_sleep_ns(50000000); h_sk_EventFdWrite(g_wfd, 3); return NULL; }

int main(void) {
    CHECK(h_ssl_FinCpp() == 0xca7b, "SSL cleanup before initialization reports not initialized");
    CHECK(h_ssl_InitCpp() == 0 && h_ssl_Initialize() == 0x1927b, "SSL C and C++ share the initialization count");
    CHECK(h_ssl_Finalize() == 0 && h_ssl_FinCpp() == 0 && h_ssl_FinCpp() == 0xca7b, "SSL cleanup drains the count, then terminates");
    CHECK(h_ssl_Initialize() == 0 && h_ssl_Finalize() == 0, "offline SSL can be initialized again after finalization");

    uint64_t v = 0;
    // gRPC's availability check: EventFd(0, 0), then close
    int a = h_sk_EventFd(0, 0);
    CHECK(a >= 512 && a < 1024, "EventFd(0, 0) gives a descriptor below select's 1024");
    CHECK(h_nsk_Close(a) == 0, "nnsocketClose closes it");
    CHECK(h_sk_EventFdWrite(a, 1) == -1 && t_skerr == SK_EBADF && g_errno == LIBC_EBADF, "a closed eventfd: EBADF");

    // counter semantics, nonblocking (gRPC's flags 6)
    int fd = h_sk_EventFd(5, 6);
    CHECK(h_sk_EventFdRead(fd, &v) == 0 && v == 5, "read takes the initial value");
    g_errno = 0;
    CHECK(h_sk_EventFdRead(fd, &v) == -1 && t_skerr == SK_EAGAIN_OFF && g_errno == LIBC_EAGAIN, "an empty nonblocking read: EAGAIN (socket code 35, errno 11)");   // no co-op node, FreeBSD's 35 (hle_net.c SK_EAGAIN_OFF)
    CHECK(h_sk_EventFdWrite(fd, 2) == 0 && h_sk_EventFdWrite(fd, 3) == 0, "writes add");
    CHECK(h_sk_EventFdRead(fd, &v) == 0 && v == 5, "read takes their sum and resets");
    CHECK(h_sk_EventFdWrite(fd, UINT64_MAX) == -1 && g_errno == LIBC_EINVAL, "writing 2^64-1: EINVAL");

    // semaphore flag: one at a time
    int sem = h_sk_EventFd(2, EFD_SEMAPHORE | EFD_NONBLOCK);
    CHECK(h_sk_EventFdRead(sem, &v) == 0 && v == 1 && h_sk_EventFdRead(sem, &v) == 0 && v == 1 && h_sk_EventFdRead(sem, &v) == -1, "semaphore: 1 per read, then EAGAIN");

    // poll: readable only while the counter is not zero; writable always
    sk_pollfd p[2] = {{fd, SK_POLLIN, 0}, {sem, SK_POLLIN | SK_POLLOUT, 0}};
    uint64_t t0 = now_ms();
    CHECK(dm_sk_poll(p, 2, 0) == 1 && p[0].revents == 0 && p[1].revents == SK_POLLOUT, "poll with timeout 0: nothing readable, one writable");
    CHECK(now_ms() - t0 < 50, "a zero timeout does not wait");
    p[1].events = SK_POLLIN;
    t0 = now_ms();
    CHECK(dm_sk_poll(p, 2, 30) == 0 && now_ms() - t0 >= 25, "nothing ready: the timeout passes, 0");
    g_wfd = fd; pthread_t th; pthread_create(&th, NULL, late_write, NULL);
    t0 = now_ms();
    int got = dm_sk_poll(p, 2, 2000);
    CHECK(got == 1 && p[0].revents == SK_POLLIN && now_ms() - t0 < 1000, "a write from another thread wakes the poll");
    pthread_join(th, NULL);
    CHECK(h_sk_EventFdRead(fd, &v) == 0 && v == 3, "and its value is read");
    // a Poll's waits are native waits, so a stop of all threads need not catch the poller in game code (FINAL FANTASY RESONANCE's
    // HttpManagerThread, a Poll of its eventfd every 100 ms, kept a companion's load plan from being installed)
    int in0 = g_native_in;
    CHECK(dm_sk_poll(p, 2, 30) == 0 && g_native_in > in0 && t_native == 0, "an eventfd poll that waits: inside a native wait, and out of it again");
    in0 = g_native_in; int slept0 = g_slept_in, out0 = g_slept_out;
    sk_pollfd none = {-1, SK_POLLIN, 0};
    CHECK(dm_sk_poll(&none, 1, 20) == 0 && g_native_in > in0 && g_slept_in > slept0 && g_slept_out == out0 && t_native == 0,
          "a poll with nothing to wait on: its sleep is a native wait too");


    // select on the same descriptors
    uint64_t rset[16] = {0}, wset[16] = {0}; int64_t tv[2] = {0, 0};
    rset[fd >> 6] |= 1ull << (fd & 63); wset[sem >> 6] |= 1ull << (sem & 63);
    h_sk_EventFdWrite(fd, 1);
    CHECK(dm_sk_select(1024, rset, wset, NULL, tv) == 2 && (rset[fd >> 6] >> (fd & 63) & 1) && (wset[sem >> 6] >> (sem & 63) & 1), "select: readable and writable set");
    h_sk_EventFdRead(fd, &v);
    memset(rset, 0, sizeof rset); rset[fd >> 6] |= 1ull << (fd & 63);
    CHECK(dm_sk_select(1024, rset, NULL, NULL, tv) == 0 && !(rset[fd >> 6] >> (fd & 63) & 1), "select: an empty eventfd is cleared from the read set");

    // fcntl: O_NONBLOCK on a blocking eventfd
    int b = h_sk_EventFd(0, 0);
    CHECK(h_nsk_Fcntl(b, SK_F_GETFL, 0) == 0, "F_GETFL of a blocking eventfd: 0");
    CHECK(h_nsk_Fcntl(b, SK_F_SETFL, SK_O_NONBLOCK) == 0 && h_nsk_Fcntl(b, SK_F_GETFL, 0) == SK_O_NONBLOCK, "F_SETFL O_NONBLOCK sticks");
    CHECK(h_sk_EventFdRead(b, &v) == -1 && g_errno == LIBC_EAGAIN, "and its empty read no longer blocks");

    // everything else stays offline
    CHECK(h_nsk_Socket(2, 2, 0) == -1 && t_skerr == SK_ENETDOWN_OFF, "a datagram socket: still ENETDOWN (50, no co-op node)");   // SK_ENETDOWN_OFF
    CHECK(h_nsk_Socket(28, 1, 0) == -1 && h_nsk_Socket(2, 3, 0) == -1 && h_nsk_Socket(2, 1, 17) == -1, "nor an IPv6 one, a raw one, or a stream with UDP's number");

    // a listening socket: what Rust's TcpListener::bind("0.0.0.0:6969") and its accept do (Cobalt)
    int32_t on = 1; uint8_t any[16] = {0, 2, 6969 >> 8, 6969 & 255}, got_a[16] = {0}; unsigned an = sizeof got_a;
    int l = h_nsk_Socket(2, 1, 0);
    CHECK(l > 0 && l < 1024 && efd_slot(l) < 0, "a stream socket gets a descriptor below select's 1024, and no eventfd's");
    CHECK(h_nsk_SetSockOpt(l, 0xffff, 4, &on, 4) == 0 && h_nsk_Bind(l, any, 16) == 0 && h_sk_Listen(l, 128) == 0, "SO_REUSEADDR, bind and listen succeed");
    CHECK(h_nsk_GetSockName(l, got_a, &an) == 0 && an == 16 && got_a[1] == 2 && got_a[2] == 6969 >> 8 && got_a[3] == (6969 & 255), "getsockname: the address it was bound to");
    int32_t so = -1; unsigned sn = 4;
    CHECK(h_nsk_GetSockOpt(l, 0xffff, 0x1007, &so, &sn) == 0 && so == 0, "SO_ERROR: none");
    CHECK(h_nsk_Connect(l, any, 16) == -1 && t_skerr == SK_ENETDOWN_OFF && h_nsk_Send(l, any, 1, 0) == -1 && h_nsk_Recv(l, got_a, 1, 0) == -1, "connect, send and recv on it: ENETDOWN");
    sk_pollfd lp[2] = {{l, SK_POLLIN | SK_POLLOUT, -1}, {fd, SK_POLLIN, 0}};
    t0 = now_ms(); CHECK(dm_sk_poll(lp, 1, 30) == 0 && lp[0].revents == 0 && now_ms() - t0 >= 25, "poll: no connection, the timeout passes");
    h_sk_EventFdWrite(fd, 1);
    CHECK(dm_sk_poll(lp, 2, 1000) == 1 && lp[0].revents == 0 && lp[1].revents == SK_POLLIN, "beside an eventfd: only that one is ready");
    memset(rset, 0, sizeof rset); rset[l >> 6] |= 1ull << (l & 63);
    CHECK(dm_sk_select(1024, rset, NULL, NULL, tv) == 0 && !(rset[l >> 6] >> (l & 63) & 1), "select: cleared from the read set");
    rset[l >> 6] |= 1ull << (l & 63); rset[fd >> 6] |= 1ull << (fd & 63);
    CHECK(dm_sk_select(1024, rset, NULL, NULL, tv) == 1 && !(rset[l >> 6] >> (l & 63) & 1) && (rset[fd >> 6] >> (fd & 63) & 1), "select beside an eventfd: only that one stays set");
    h_sk_EventFdRead(fd, &v);
    g_lfd = l; pthread_t at; pthread_create(&at, NULL, late_accept, NULL); dm_guest_sleep_ns(150000000);
    CHECK(atomic_load(&g_accepted) == 0, "accept waits for a connection");
    CHECK(h_nsk_Close(l) == 0, "close"); pthread_join(at, NULL);
    CHECK(atomic_load(&g_accepted) == 1 && g_accept_err == SK_EBADF && t_native == 0, "and a close ends the wait: EBADF");
    CHECK(h_sk_Listen(l, 1) == -1 && h_nsk_Close(l) == -1, "the closed descriptor is none");
    l = h_nsk_Socket(2, 1 | 0x20000000, 6); memset(any + 2, 0, 2); an = sizeof got_a;
    CHECK(h_sk_Accept(l, NULL, NULL) == -1 && t_skerr == SK_EINVAL, "accept without listen: EINVAL");
    CHECK(h_nsk_Bind(l, any, 16) == 0 && h_sk_Listen(l, 1) == 0 && h_nsk_GetSockName(l, got_a, &an) == 0 && got_a[2] * 256 + got_a[3] >= 49152, "port 0: a dynamic port");
    CHECK(h_sk_Accept(l, NULL, NULL) == -1 && t_skerr == SK_EAGAIN_OFF && g_errno == LIBC_EAGAIN, "accept on a nonblocking one: EAGAIN");
    CHECK(h_nsk_Fcntl(l, SK_F_SETFL, 0) == 0 && h_nsk_Fcntl(l, SK_F_GETFL, 0) == 0 && sk_lsn_ioctl(l, 0x8004667e, &on) == 0 && h_nsk_Fcntl(l, SK_F_GETFL, 0) == SK_O_NONBLOCK, "O_NONBLOCK through fcntl and FIONBIO");
    int many[LSN_MAX], made = 0; for (int i = 0; i < LSN_MAX; i++) made += (many[i] = h_nsk_Socket(2, 1, 0)) >= 0;
    CHECK(made == LSN_MAX - 1 && t_skerr == SK_ENETDOWN_OFF, "with none free: ENETDOWN, as before");
    for (int i = 0; i < LSN_MAX; i++) if (many[i] >= 0) h_nsk_Close(many[i]);
    h_nsk_Close(l);
    sk_pollfd other = {7, SK_POLLIN, 0};
    other.revents = -1;
    CHECK(dm_sk_poll(&other, 1, 0) == 0 && other.revents == 0, "poll on a descriptor the host never made: nothing ready at the timeout (Star Fox)");
    h_sk_EventFdWrite(fd, 1);
    sk_pollfd mixed[2] = {{7, SK_POLLIN, -1}, {fd, SK_POLLIN, 0}};
    CHECK(dm_sk_poll(mixed, 2, 0) == 1 && mixed[0].revents == 0 && mixed[1].revents == SK_POLLIN, "with an eventfd beside it: only the eventfd is ready");
    h_sk_EventFdRead(fd, &v);
    CHECK(h_sk_Close(7) == -1, "close of one: fails");
    h_sk_Close(fd); h_sk_Close(sem); h_sk_Close(b);
    printf("eventfd: %d checks, %d failed\n", checks, fails);
    return fails != 0;
}
