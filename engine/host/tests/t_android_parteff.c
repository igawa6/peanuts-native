// t_android_parteff: the effects a part of a submission takes with it and the parts' queue (vka_parteff.h). The selection keeps the game's order: it stops at the first
// effect that has to wait for the whole submission. The queue: a replay thread hands out 100,000 parts, some with a submission end that waits for them, while the parts'
// thread runs them; each runs once, in order, and before the end that waits for it (a missed wake-up leaves a thread asleep: the alarm fails the test).
#include "../../gfx/vk_android/vka_parteff.h"
#include <assert.h>
#include <sched.h>
#include <signal.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <unistd.h>

typedef struct { int kind; uint32_t pad[3]; uint64_t addr, q0, q1; } op;   // laid out as vka_exec.c's pop: only the stride and the first field matter
static int take(const int *k, int n) {
    op o[16] = {{0}}; assert(n <= 16);
    for (int i = 0; i < n; i++) o[i].kind = k[i];
    return vka_parteff_take(&o[0].kind, sizeof o[0], n);
}
// What is left of a list after a part, and what the part took (0: nothing), as vka_exec.c pe_part does it. A letter an effect: T timestamp, C another counter's report
static const char *part(const char *in, char *took) {
    static char left[64]; static const char K[] = "?ETSMRQA"; op o[32] = {{0}}; int n = (int)strlen(in); assert(n < 32);
    for (int i = 0; i < n; i++) { o[i].kind = in[i] == 'C' ? 2 : (int)(strchr(K, in[i]) - K); o[i].pad[2] = in[i] == 'T' ? 7 + (uint32_t)(i & 1) : 3; o[i].addr = (uint64_t)i; }
    int s = vka_parteff_skip(&o[0].kind, &o[0].pad[2], sizeof o[0], n, 7, 8), k = s < n ? vka_parteff_take(&o[s].kind, sizeof o[0], n - s) : 0;
    for (int i = 0; i < k; i++) { took[i] = in[s + i]; assert(o[s + i].addr == (uint64_t)(s + i)); }
    took[k] = 0;
    if (k) { op m = {.kind = 7, .addr = 99}; n = vka_parteff_splice(o, sizeof o[0], n, s, k, &m); assert(o[s].addr == 99); }
    uint64_t last = 0; for (int i = 0; i < n; i++) { left[i] = o[i].kind == 2 && o[i].pad[2] == 3 ? 'C' : K[o[i].kind]; if (o[i].addr != 99) { assert(!i || o[i].addr >= last); last = o[i].addr; } }
    left[n] = 0; return left;
}
#define PART(in, took_, left_) do { char t_[32]; const char *l_ = part(in, t_); assert(!strcmp(t_, took_) && !strcmp(l_, left_)); } while (0)
#define TAKE(...) take((const int[]){__VA_ARGS__}, (int)(sizeof((const int[]){__VA_ARGS__}) / sizeof(int)))

static vka_parteff_ring Q = VKA_PE_RING_INIT;
enum { N = 100000 };
static uint64_t ran;   // the parts' thread's; read by the main thread only after vka_parteff_wait
static void *parts(void *arg) {
    (void)arg;
    for (;;) {
        vka_parteff_rec e = vka_parteff_next(&Q);
        assert(e.seq == ran + 1 && e.n == (int)(e.seq % 1000) && e.after == e.seq / 3);   // in order, none lost, none twice, its own record
        ran = e.seq; vka_parteff_finish(&Q, e.seq);
        if (e.seq == N) return NULL;
        if (e.seq % 11 == 0) for (volatile int k = 0; k < 500; k++) {}
    }
}
// Submissions with one part each, whose effects wait for the submission before (after): the completion thread's step covers batch of them, as after a hang
static vka_parteff_ring Q2 = VKA_PE_RING_INIT;
static uint64_t f_done; static pthread_mutex_t f_mu = PTHREAD_MUTEX_INITIALIZER; static pthread_cond_t f_cv = PTHREAD_COND_INITIALIZER;
enum { SUBS = 600 };
static void *parts2(void *arg) {
    (void)arg;
    for (;;) {
        vka_parteff_rec e = vka_parteff_next(&Q2);
        pthread_mutex_lock(&f_mu); while (f_done < e.after) pthread_cond_wait(&f_cv, &f_mu); pthread_mutex_unlock(&f_mu);
        vka_parteff_finish(&Q2, e.seq);
        if (e.after == SUBS - 1) return NULL;
    }
}
static void steps(uint64_t batch) {   // completion_main's order (vka_dev.c): each fence's effects, then it is published
    pthread_t t; uint64_t seq[SUBS + 1], sent = 0; f_done = 0;
    assert(!pthread_create(&t, NULL, parts2, NULL));
    for (uint64_t done = 0; done < SUBS;) {
        uint64_t v = done + batch < SUBS ? done + batch : SUBS;
        while (sent < v) { uint64_t s = vka_parteff_number(&Q2); assert(s); vka_parteff_push(&Q2, (vka_parteff_rec){s, sent, NULL, NULL, 0}); seq[++sent] = s; }
        for (uint64_t f = done + 1; f <= v; f++) { vka_parteff_wait(&Q2, seq[f]); if (f < v) vka_parteff_publish(&f_mu, &f_cv, &f_done, f); }
        vka_parteff_publish(&f_mu, &f_cv, &f_done, v); done = v;
    }
    pthread_join(t, NULL); assert(f_done == SUBS);
}
static void too_long(int sig) { (void)sig; static const char m[] = "t_android_parteff: a thread did not wake up\n"; (void)!write(2, m, sizeof m - 1); _exit(1); }

int main(void) {
    assert(vka_parteff_take(NULL, sizeof(op), 0) == 0);
    assert(TAKE(5, 5, 1, 5, 5, 1) == 6);      // Unreal Engine 3's queries: report, report, event
    assert(TAKE(5, 5, 1, 2, 5, 1) == 3);      // a timestamp report ends the run: what comes after it in the game's order stays after it
    assert(TAKE(1, 5, 1) == 0);               // an event on its own waits for the submission, and so does everything behind it
    assert(TAKE(5, 1, 1) == 3);               // two events after one report
    assert(TAKE(6, 1) == 1);                  // queries given back are no report
    assert(TAKE(3) == 0 && TAKE(4, 5) == 0 && TAKE(2) == 0);
    assert(TAKE(7) == 0 && TAKE(7, 1) == 0);  // an earlier part's marker alone is nothing to take
    assert(TAKE(7, 5, 1) == 3);               // and goes with the next effects
    assert(TAKE(5, 7, 1) == 2);
    PART("TRRERRE", "RRERRE", "TA");          // BioShock Infinite: the frame's timestamp first, then its queries
    PART("TARRE", "ARRE", "TA");              // the next part of the same submission: the first one's marker goes with it
    PART("TARRETSR", "ARRE", "TATSR");        // what stands behind them stays, in order
    PART("TTRE", "RE", "TTA");
    PART("RRE", "RRE", "A");                  // no timestamp: as before
    PART("T", "", "T"); PART("TA", "", "TA"); PART("TS", "", "TS"); PART("", "", "");
    PART("TERRE", "", "TERRE");               // an event right behind the timestamp says that it is written: nothing passes them
    PART("CRRE", "", "CRRE");                 // only timestamps are passed
    PART("TATRRE", "", "TATRRE");

    #define EVENTS(want, ...) do { op o_[] = {__VA_ARGS__}; assert(vka_parteff_take_events(&o_[0].kind, sizeof o_[0], (int)(sizeof o_ / sizeof o_[0])) == (want)); } while (0)
    EVENTS(1, {1});                           // DM_VK_PART_EFFECTS=2: an event on its own goes with its part
    EVENTS(4, {1}, {5}, {5}, {1});            // and what follows it, in order
    EVENTS(1, {1}, {2}, {1}, {5});            // XCOM 2 behind its first timestamp: the frame's event alone
    EVENTS(3, {5}, {5}, {1}, {2}, {1});       // never past a timestamp in between
    EVENTS(2, {7}, {1}, {3}, {1}); EVENTS(0, {2}, {1}); EVENTS(0, {3}); EVENTS(0, {7});

    signal(SIGALRM, too_long); alarm(60);
    pthread_t t; assert(!pthread_create(&t, NULL, parts, NULL));
    long full = 0, waits = 0;
    for (uint64_t i = 1; i <= N; i++) {
        uint64_t s;
        while (!(s = vka_parteff_number(&Q))) { full++; sched_yield(); }   // (the replay keeps the effects with the submission instead)
        assert(s == i);
        vka_parteff_push(&Q, (vka_parteff_rec){s, s / 3, NULL, NULL, (int)(s % 1000)});
        if (i % 7 == 0) { vka_parteff_wait(&Q, s); assert(ran >= s); waits++; }
    }
    vka_parteff_wait(&Q, N); pthread_join(t, NULL);
    steps(1); steps(2); steps(7); steps(200); alarm(0);
    assert(ran == N && Q.done == N);
    printf("t_android_parteff: the selection, and %d parts in order (%ld waits, queue full %ld times): all passed\n", N, waits, full);
    return 0;
}
