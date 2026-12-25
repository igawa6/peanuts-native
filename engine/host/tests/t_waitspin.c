// unit test of a guest wait's short watch before it sleeps (DM_GUEST_WAIT_SPIN in hle_thread.c, block and wait_spin), judged by what the SVC returns and when, and by the watch's
// own counters (peanuts_wait_spin_counts: waits, watches, watches ended by the wake).
// Cases: a woken while it watches; b watch off; c a timeout shorter than the watch; d the watch runs out, then a wake; e watches that keep failing stop, and short waits bring
// them back; f a waker on the waiter's own guest core; g at most three threads watch at once; h two threads that hand work to each other 20,000 times.
// Guest threads as in t_lockspin.c: real CreateThread / StartThread SVCs whose entries are C functions (DM_TEST_THREAD_ENTER). Waits are WaitForAddress "while equal" and
// wakes SignalToAddress "increment if equal", so a wake that comes before its wait makes the wait return at once and is never lost.
#include "../dm.h"
#include <signal.h>
#include <stdatomic.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <sched.h>
#include <unistd.h>

int svc_thread(int num, uint64_t *regs);
uint32_t svc_thread_main_init(void);
uint64_t now_ns(void);
void (*dm_test_cv_after_release)(void);   // hle_thread.c refers to it under DM_TEST_HOOKS

#define P(x) ((uint64_t)(uintptr_t)(x))
#define MS 1000000ull
#define R_TIMEOUT 0xEA01u
static _Atomic uint64_t g_spin_ns;
uint64_t peanuts_wait_spin_ns(void) { return atomic_load(&g_spin_ns); }   // overrides hle_thread.c's weak one
enum { WS_WAITS, WS_SPINS, WS_HITS, WS_NS, WS_N };   // hle_thread.c's order
void peanuts_wait_spin_counts(uint64_t out[4]);
static uint64_t g_c0[WS_N];
static void counts_mark(void) { peanuts_wait_spin_counts(g_c0); }
static unsigned since(int i) { uint64_t c[WS_N]; peanuts_wait_spin_counts(c); return (unsigned)(c[i] - g_c0[i]); }

void dm_thread_enter(uint64_t entry, uint64_t arg, uint64_t sp) {
    (void)sp;
    ((void (*)(uint64_t))(uintptr_t)entry)(arg);
    uint64_t r[32] = {0}; svc_thread(0x0A, r);
    abort();
}
static void run_thread(void (*fn)(uint64_t), uint64_t arg, uint64_t core) {
    uint64_t r[32] = {0};
    r[1] = P(fn); r[2] = arg; r[4] = 44; r[5] = core;   // entry, argument, priority, core
    svc_thread(0x08, r);
    uint64_t s[32] = {(uint32_t)r[1]}; svc_thread(0x09, s);
}
static uint32_t wait_while(_Atomic uint32_t *a, uint32_t v, int64_t ns) { uint64_t r[32] = {P(a), 2, v, (uint64_t)ns}; svc_thread(0x34, r); return (uint32_t)r[0]; }
static void bump(_Atomic uint32_t *a, uint32_t v, int all) { uint64_t r[32] = {P(a), 1, v, all ? 0 : 1}; svc_thread(0x35, r); }
static void until(_Atomic int *p, int v) { while (atomic_load(p) < v) usleep(100); }

static int g_fails, g_total;
static void verdict(char letter, const char *what, int ok) {
    printf("%s %c: %s -- %u waits, %u watches, %u woken while watching\n", ok ? "PASS" : "FAIL", letter, what, since(WS_WAITS), since(WS_SPINS), since(WS_HITS));
    g_total++; if (!ok) g_fails++;
}

// A waiter thread runs a script of waits on one address; main (or a waker thread on a chosen core) ends each one a while after it began
static _Atomic uint32_t g_a, g_b; static _Atomic int g_in, g_done; static int g_n; static int64_t g_ns; static uint32_t g_res[64]; static uint64_t g_took[64], g_delay_us;
static void waiter(uint64_t base) {
    for (int i = 0; i < g_n; i++) {
        uint64_t t0 = now_ns(); atomic_store(&g_in, i + 1);
        g_res[i] = wait_while(&g_a, (uint32_t)base + (uint32_t)i, g_ns); g_took[i] = now_ns() - t0;
        if (g_res[i] == R_TIMEOUT) atomic_fetch_add(&g_a, 1);
    }
    atomic_fetch_add(&g_done, 1);
}
static void waker(uint64_t base) { for (int i = 0; i < g_n; i++) { until(&g_in, i + 1); usleep((useconds_t)g_delay_us); bump(&g_a, (uint32_t)base + (uint32_t)i, 0); } atomic_fetch_add(&g_done, 1); }
static void script(uint64_t spin, int n, int64_t timeout, uint64_t delay_us, int core_waiter, int core_waker) {
    atomic_store(&g_spin_ns, spin); atomic_store(&g_in, 0); atomic_store(&g_done, 0); g_n = n; g_ns = timeout; g_delay_us = delay_us; counts_mark();
    uint32_t base = atomic_load(&g_a); run_thread(waiter, base, (uint64_t)core_waiter); if (core_waker >= 0) run_thread(waker, base, (uint64_t)core_waker);
    until(&g_done, core_waker >= 0 ? 2 : 1);   // the waker too: it reads the script's numbers until its last round is over
}
static int all_ok(int n) { int ok = 1; for (int i = 0; i < n; i++) ok &= g_res[i] == 0; return ok; }

static void back_off(uint64_t base) {   // case e, one thread: what it learned must last from one part to the next
    for (int i = 0; i < 10; i++) { g_res[i] = wait_while(&g_a, (uint32_t)base, 5 * MS); }
    atomic_store(&g_in, 1); until(&g_done, 1);
    for (int i = 0; i < 3; i++) { atomic_store(&g_in, 2 + i); g_res[10 + i] = wait_while(&g_a, (uint32_t)base + (uint32_t)i, -1); }
    atomic_store(&g_done, 2);
}
static void crowd(uint64_t base) { atomic_fetch_add(&g_in, 1); if (wait_while(&g_b, (uint32_t)base, -1)) g_res[0] = 1; atomic_fetch_add(&g_done, 1); }

enum { ROUNDS = 20000 };
static void pong(uint64_t arg) { (void)arg; for (uint32_t i = 0; i < ROUNDS; i++) { while (atomic_load(&g_a) == i) wait_while(&g_a, i, -1); bump(&g_b, i, 0); } atomic_store(&g_done, 1); }
static void ping(uint64_t arg) { (void)arg; for (uint32_t i = 0; i < ROUNDS; i++) { bump(&g_a, i, 0); while (atomic_load(&g_b) == i) wait_while(&g_b, i, -1); } atomic_store(&g_in, 1); }
static void stress(const char *what, uint64_t spin) {
    atomic_store(&g_spin_ns, spin); atomic_store(&g_a, 0); atomic_store(&g_b, 0); atomic_store(&g_in, 0); atomic_store(&g_done, 0); counts_mark();
    run_thread(pong, 0, 1); run_thread(ping, 0, 2); until(&g_done, 1); until(&g_in, 1);
    verdict('h', what, atomic_load(&g_a) == ROUNDS && atomic_load(&g_b) == ROUNDS && (spin || !since(WS_SPINS)));
}

static void on_alarm(int sig) {
    (void)sig;
    static const char m[] = "FAIL watchdog: the test did not finish within 60 s\n";
    if (write(1, m, sizeof m - 1) < 0) { }
    _exit(1);
}
int main(void) {
    setvbuf(stdout, NULL, _IONBF, 0);
    signal(SIGALRM, on_alarm); alarm(60);
    svc_thread_main_init();
    script(500 * MS, 10, -1, 10000, 1, 2);
    verdict('a', "10 waits, each woken after 10 ms", all_ok(10) && since(WS_WAITS) == 10 && since(WS_SPINS) == 10 && since(WS_HITS) == 10);
    script(0, 10, -1, 10000, 1, 2);
    verdict('b', "the same with the watch off", all_ok(10) && !since(WS_WAITS) && !since(WS_SPINS));
    script(5000 * MS, 1, 20 * MS, 0, 1, -1);
    verdict('c', "a 20 ms timeout under a 5 s watch", g_res[0] == R_TIMEOUT && g_took[0] >= 20 * MS && g_took[0] < 4000 * MS && since(WS_SPINS) == 1 && !since(WS_HITS));
    script(MS, 1, -1, 50000, 1, 2);
    verdict('d', "a 1 ms watch, woken after 50 ms", all_ok(1) && g_took[0] >= 40 * MS && since(WS_SPINS) == 1 && !since(WS_HITS));

    atomic_store(&g_spin_ns, MS); atomic_store(&g_in, 0); atomic_store(&g_done, 0); counts_mark(); uint32_t base = atomic_load(&g_a);
    run_thread(back_off, base, 1); until(&g_in, 1);
    int timed = 1; for (int i = 0; i < 10; i++) timed &= g_res[i] == R_TIMEOUT;
    verdict('e', "10 waits that all run out: two watches, then none", timed && since(WS_WAITS) == 10 && since(WS_SPINS) == 2 && !since(WS_HITS));
    atomic_store(&g_spin_ns, 500 * MS); counts_mark(); atomic_store(&g_done, 1);
    for (int i = 0; i < 3; i++) { until(&g_in, 2 + i); usleep(10000); bump(&g_a, base + (uint32_t)i, 0); }
    until(&g_done, 2);
    verdict('e', "then 3 short waits: the third one watches again", !g_res[10] && !g_res[11] && !g_res[12] && since(WS_SPINS) == 1 && since(WS_HITS) == 1);

    script(500 * MS, 10, -1, 10000, 1, 1);
    verdict('f', "a waker on the same guest core: two watches, then none", all_ok(10) && since(WS_SPINS) == 2 && since(WS_HITS) == 2);

    atomic_store(&g_spin_ns, 5000 * MS); atomic_store(&g_in, 0); atomic_store(&g_done, 0); g_res[0] = 0; counts_mark(); base = atomic_load(&g_b);
    for (int i = 0; i < 6; i++) run_thread(crowd, base, 1 + (uint64_t)i % 2);
    until(&g_in, 6); usleep(100000); bump(&g_b, base, 1); until(&g_done, 6);
    verdict('g', "6 threads wait at once: three of them watch", !g_res[0] && since(WS_WAITS) == 6 && since(WS_SPINS) == 3 && since(WS_HITS) == 3);

    stress("20,000 handoffs each way, watch 40 us", 40000);
    stress("20,000 handoffs each way, watch 2 us", 2000);
    stress("20,000 handoffs each way, no watch", 0);
    alarm(0);
    if (g_fails) printf("FAILED: %d of %d cases\n", g_fails, g_total);
    else printf("all passed: %d/%d\n", g_total, g_total);
    fflush(stdout); _exit(g_fails ? 1 : 0);
}
