// a Peanuts test file (the feeder ring in hle_audio.c, DM_AUDIO_FEED)
// The Android output path of hle_audio.c on Linux (stubbed AAudio): a six-channel AudioOut played through the stereo device callback, and the feeder ring that keeps a game with
// a shallow queue (3 blocks of 256 frames) from underrunning a 960-frame burst (Octopath Traveler 0, issue #9).
//
// The timing checks run on a SIMULATED clock, single-threaded: this file's now_ns() is a virtual clock, aa_feed_step() (the body of the feeder thread's loop in hle_audio.c, which returns
// the sleep it wants instead of sleeping) is called by the test at the virtual instants the feeder would wake, and the AAudio callbacks and the game's recycling of released blocks are
// events on the same timeline, in a fixed order (feeder, then callback, then the game, at equal times). Nothing depends on the scheduler or the machine's load, so every expected value
// below is exact and derived from the constants of hle_audio.c (FEED_CHUNK, FEED_STEP_NS, FEED_CATCHUP, the target) and not from a measurement.
//
// The real thing, a threaded feeder on the real clock, is the opt-in stress mode: AUDIO_FEED_STRESS=1 (AUDIO_FEED_STRESS_SECS=n, default 10) after the deterministic checks, e.g.
//     AUDIO_FEED_STRESS=1 make -C engine/host/tests GAME=<title ID> audio-feed        (run it again under `sh -c 'while :; do :; done' &` loads to see the feeder's gaps grow)
// It prints the underruns, wrong samples and the longest oversleep of the feeder thread's sleeps, and fails only on a wrong sample (never on timing).
#include <stdbool.h>
#include <pthread.h>
#include "../hle.h"
// the take-overs' trampolines are arm64 assembly and a section table: on Linux they are plain functions nothing calls
#undef HLE_FORCE
#undef HLE_FORCE_BIG
#define HLE_FORCE(mangled, why, ret, cname, ...) static ret cname(__VA_ARGS__) __attribute__((unused)); static ret cname(__VA_ARGS__)
#define HLE_FORCE_BIG HLE_FORCE
plat_sem_t *plat_sem_create(long v) { (void)v; return NULL; }   // the release notify and host outputs, not reached
void plat_sem_signal(plat_sem_t *s) { (void)s; }
int plat_sem_wait_ns(plat_sem_t *s, int64_t ns) { (void)s; (void)ns; return -1; }
void plat_sem_destroy(plat_sem_t *s) { (void)s; }
void *dm_bigstack_caller(void *ra) { return ra; }
#include <unistd.h>
#include <stdatomic.h>
#include <time.h>
// The clock and the threads, as hle_audio.c sees them: vmode 1 is the simulation (now_ns() is vnow, aa_feed_start makes no thread and the test calls aa_feed_step itself), vmode 0 the real
// clock and real threads of the stress mode. test_usleep is the feeder thread's usleep in the stress mode: it records the longest time a sleep overshot.
static int vmode; static uint64_t vnow;
static uint64_t real_ns(void) { struct timespec t; clock_gettime(CLOCK_MONOTONIC, &t); return (uint64_t)t.tv_sec * 1000000000ull + t.tv_nsec; }
uint64_t now_ns(void) { return vmode ? vnow : real_ns(); }
static __thread int is_feeder; static _Atomic uint64_t feeder_late_ns;
static int test_usleep(useconds_t us) {
    uint64_t t0 = real_ns(); int r = usleep(us);
    if (is_feeder) { uint64_t d = real_ns() - t0, want = (uint64_t)us * 1000, late = d > want ? d - want : 0, m = atomic_load(&feeder_late_ns); while (late > m && !atomic_compare_exchange_weak(&feeder_late_ns, &m, late)); }
    return r;
}
static int test_pthread_create(pthread_t *t, const pthread_attr_t *at, void *(*f)(void *), void *arg) { return vmode ? 0 : pthread_create(t, at, f, arg); }
static int test_pthread_join(pthread_t t, void **r) { return vmode ? 0 : pthread_join(t, r); }
// dm_guest_suspended: hle_audio.c defines a weak default (hle_os.c has the real one), in this same translation unit, so it cannot be overridden by a second definition. The macro pastes the
// definition's "(void)" onto DGS_ and a call's "()" onto the empty DGS_: the definition becomes a differently named weak function nothing calls, the calls read the test's flag.
static int susp;
static int test_susp(void) { return susp; }
#define dm_guest_suspended(...) DGS_##__VA_ARGS__ (__VA_ARGS__)
#define DGS_void dgs_weak_default
#define DGS_ test_susp
#define usleep test_usleep
#define pthread_create test_pthread_create
#define pthread_join test_pthread_join
#include "../hle_audio.c"
#undef usleep
#undef pthread_create
#undef pthread_join
#undef dm_guest_suspended
#include <assert.h>
__thread _Atomic int dm_host_work;
static aout A;
static char guest_au[16];   // the guest's AudioOut object of the open-output cases: objmap_get maps it to A, every other key is an unopened output
void *objmap_get(const void *k) { return k == guest_au ? (void *)&A : NULL; }
void objmap_put(const void *k, void *v) { (void)k; (void)v; }
void *objmap_del(const void *k) { (void)k; return NULL; }
void hle_signal_system_event(void *g) { (void)g; }
void hle_bind_system_event(void *g, int ac) { (void)g; (void)ac; }
module_t *module_of(const void *p) { (void)p; return NULL; }
int dm_guest_as_contains(uintptr_t a) { (void)a; return 0; }
void dm_host_helper_qos(plat_qos_t q) { (void)q; is_feeder = 1; }   // the feeder's first call

// the NDK's calls the stream's open and close reach; no test starts a stream
aaudio_result_t AAudio_createStreamBuilder(AAudioStreamBuilder **b) { (void)b; return -1; }
const char *AAudio_convertResultToText(aaudio_result_t r) { (void)r; return "stub"; }
const char *AAudio_convertStreamStateToText(aaudio_stream_state_t s) { (void)s; return "stub"; }
void AAudioStreamBuilder_setDirection(AAudioStreamBuilder *b, int v) { (void)b; (void)v; }
void AAudioStreamBuilder_setPerformanceMode(AAudioStreamBuilder *b, int v) { (void)b; (void)v; }
void AAudioStreamBuilder_setSharingMode(AAudioStreamBuilder *b, int v) { (void)b; (void)v; }
void AAudioStreamBuilder_setFormat(AAudioStreamBuilder *b, int v) { (void)b; (void)v; }
void AAudioStreamBuilder_setChannelCount(AAudioStreamBuilder *b, int v) { (void)b; (void)v; }
void AAudioStreamBuilder_setSampleRate(AAudioStreamBuilder *b, int v) { (void)b; (void)v; }
void AAudioStreamBuilder_setUsage(AAudioStreamBuilder *b, int v) { (void)b; (void)v; }
void AAudioStreamBuilder_setContentType(AAudioStreamBuilder *b, int v) { (void)b; (void)v; }
void AAudioStreamBuilder_setDataCallback(AAudioStreamBuilder *b, AAudioStream_dataCallback f, void *c) { (void)b; (void)f; (void)c; }
void AAudioStreamBuilder_setErrorCallback(AAudioStreamBuilder *b, AAudioStream_errorCallback f, void *c) { (void)b; (void)f; (void)c; }
aaudio_result_t AAudioStreamBuilder_openStream(AAudioStreamBuilder *b, AAudioStream **s) { (void)b; (void)s; return -1; }
aaudio_result_t AAudioStreamBuilder_delete(AAudioStreamBuilder *b) { (void)b; return 0; }
aaudio_result_t AAudioStream_close(AAudioStream *s) { (void)s; return 0; }
aaudio_result_t AAudioStream_requestStart(AAudioStream *s) { (void)s; return 0; }
aaudio_result_t AAudioStream_requestStop(AAudioStream *s) { (void)s; return 0; }
int32_t AAudioStream_getBufferCapacityInFrames(AAudioStream *s) { (void)s; return 0; }
int32_t AAudioStream_getDeviceId(AAudioStream *s) { (void)s; return 0; }
int32_t AAudioStream_getFramesPerBurst(AAudioStream *s) { (void)s; return 0; }
int32_t AAudioStream_getPerformanceMode(AAudioStream *s) { (void)s; return 0; }
int32_t AAudioStream_getSampleRate(AAudioStream *s) { (void)s; return 0; }
int32_t AAudioStream_getSharingMode(AAudioStream *s) { (void)s; return 0; }
aaudio_stream_state_t AAudioStream_getState(AAudioStream *s) { (void)s; return 0; }
aaudio_result_t AAudioStream_setBufferSizeInFrames(AAudioStream *s, int32_t n) { (void)s; return n; }
aaudio_result_t AAudioStream_waitForStateChange(AAudioStream *s, aaudio_stream_state_t i, aaudio_stream_state_t *o, int64_t t) { (void)s; (void)i; (void)o; (void)t; return -1; }


enum { NB = 3, BF = 256, BURST = 960 };
#define STEP FEED_STEP_NS
#define MS 1000000ull
#define CHUNK_FRAMES(t) ((uint64_t)FEED_CHUNK * (1 + (t) / STEP))   // frames the paced feeder has pulled by t (ns after its start), before the target caps them
_Static_assert(BURST + RATE / 200 == 1200 && 1200 % FEED_CHUNK == 0 && (uint64_t)FEED_CATCHUP * STEP / FEED_CHUNK == 28560000, "the constants this test's expected values are written for");
#define EXPECT(got, want, ...) do { unsigned long long g_ = (got), w_ = (want); if (g_ != w_) { printf("audio feed: FAIL " __VA_ARGS__); printf(": got %llu, expected %llu (virtual t = %llu us)\n", g_, w_, (unsigned long long)((vnow - O.t0) / 1000)); fflush(stdout); abort(); } } while (0)
static int16_t pcm[8][BF * 6];
static gbuf blk[8];
static struct aa_out O;
static void setup(int nblocks, int feed) {   // a queue of nblocks blocks of 256 frames (front left and center: left 10000 + 7070, right 7070), the output started, the ring on or off
    memset(&A, 0, sizeof A); memset(&O, 0, sizeof O);
    A.ch = 6; atomic_init(&A.state, STATE_STARTED); atomic_init(&A.vol, 0x3f800000u);
    for (int i = 0; i < nblocks; i++) {
        for (int f = 0; f < BF; f++) { int16_t *s = pcm[i] + f * 6; memset(s, 0, 12); s[0] = 10000; s[2] = 10000; }
        blk[i] = (gbuf){pcm[i], sizeof pcm[i], sizeof pcm[i]}; A.q[i] = &blk[i];
    }
    atomic_init(&A.q_tail, nblocks);
    O.a = &A; O.ch = 2; O.rate = RATE; atomic_init(&O.lost, 0);
    if (feed) { O.ring = malloc((size_t)FEED_RING * 4); O.target = BURST + RATE / 200; }
}
static void recycle(void) {   // the game's audio thread: every released block goes straight back to the pending queue
    for (;;) {
        uint32_t rh = atomic_load(&A.rel_head), rt = atomic_load(&A.rel_tail);
        if (rh == rt) return;
        gbuf *b = A.rel[rh & (RELMAX - 1)]; atomic_store(&A.rel_head, rh + 1);
        uint32_t qt = atomic_load(&A.q_tail); A.q[qt & (QMAX - 1)] = b; atomic_store(&A.q_tail, qt + 1); atomic_store(&A.t_app, vnow);   // as h_au_Append stamps it
    }
}

// ---- the simulation: three event sources on one virtual timeline --------------------------------------------------------------------------------------------------------------------
// the feeder: fw is when its sleep ends, fnext its pacing clock (the thread's `next`), frb that sleep's "re-read the clock after it" (aa_feed_step's *rebase), as aa_feeder's loop does them
// the card: callbacks of cb_fr frames every cb_per ns from cb_t (cb_on); the game: recycle() after every event (game_on)
static uint64_t fw, fnext, cb_t, cb_per; static int frb, last_us, cb_on, cb_fr, game_on; static char last_ev;
static int16_t ftmp[FEED_CATCHUP * FEED_MAXCH], out[BURST * 2];
static unsigned long wrong, cb_count, served_total;
static void sim_start(uint64_t t) {   // aa_feed_start at virtual time t, the feeder "thread" starting with next = now
    vmode = 1; vnow = t; cb_on = 0; game_on = 0; susp = 0; wrong = cb_count = served_total = 0;
    aa_feed_start(&O); assert(O.fon && O.t0 == t);
    fw = fnext = t; frb = 0; last_us = 0;
}
static void feeder_event(void) {   // aa_feeder's loop body at vnow == fw
    if (frb) { fnext = vnow; frb = 0; }
    int us, rb; do us = aa_feed_step(&O, &fnext, &rb, ftmp); while (us < 0);
    frb = rb; last_us = us; fw = vnow + (uint64_t)(us ? us : 1) * 1000;   // a sleep of less than a microsecond (usleep(0)) still takes one, or the simulated clock would stand still
}
// one AAudio callback of `frames`: what it must return is silence until the ring is primed, then the downmix for as many frames as it got and silence after (counted in under_b)
static void cb_exec(int frames) {
    uint64_t ub0 = atomic_load(&A.under_b); uint32_t rh0 = atomic_load(&O.rh);
    memset(out, 0x55, sizeof out);
    aa_render(NULL, &O, out, frames);
    uint32_t shortfall = (uint32_t)((atomic_load(&A.under_b) - ub0) / 12), served = (uint32_t)frames - shortfall;   // under_b is in the guest's 6-channel bytes
    if (O.fon && !O.primed) { assert(shortfall == 0 && atomic_load(&O.rh) == rh0); served = 0; }   // the hold-off: silence, nothing taken from the ring, nothing counted
    for (uint32_t f = 0; f < (uint32_t)frames; f++) {
        int want_l = f < served ? 10000 + 7070 : 0, want_r = f < served ? 7070 : 0;
        if (out[f * 2] != want_l || out[f * 2 + 1] != want_r) wrong++;
    }
    cb_count++; served_total += served;
}
static int sim_next(uint64_t limit) {   // the earliest event at or before limit (a tie: the feeder, then the callback), then the game; 0 when there is none
    int fe = fw <= limit, ce = cb_on && cb_t <= limit;
    if (!fe && !ce) return 0;
    if (fe && (!ce || fw <= cb_t)) { vnow = fw; feeder_event(); last_ev = 'f'; }
    else { vnow = cb_t; cb_exec(cb_fr); cb_t += cb_per; last_ev = 'c'; }
    if (game_on) recycle();
    return 1;
}
static void sim_to(uint64_t t) { while (sim_next(t)); vnow = t; }
static void sim_end(void) { aa_feed_stop(&O); free(O.ring); O.ring = NULL; vmode = 0; }
static uint32_t ring_fill(void) { return atomic_load(&O.rt) - atomic_load(&O.rh); }
static uint64_t calls_in(uint64_t lo, uint64_t hi) { return hi <= lo || cb_t >= hi ? 0 : (hi - 1 - cb_t) / cb_per + 1; }   // callbacks on the grid cb_t + k*cb_per inside [max(lo, cb_t), hi)
static unsigned under(void) { return (unsigned)atomic_load(&A.under_n); }
// the feeder's catch-up, from its constants: a feeder `lag` ns behind its pacing clock owes the real time, up to FEED_CATCHUP frames and 30 ms (FEED_CATCHUP steps' worth), never past the target
static uint32_t owed(uint64_t lag, uint32_t fill, uint32_t target) {
    if (lag > (uint64_t)FEED_CATCHUP * STEP / FEED_CHUNK) lag = (uint64_t)FEED_CATCHUP * STEP / FEED_CHUNK;
    uint32_t n = FEED_CHUNK + (uint32_t)(lag * FEED_CHUNK / STEP);
    if (n > FEED_CATCHUP) n = FEED_CATCHUP;
    return n > target - fill ? target - fill : n;
}
#define T0 5000000000ull   // the simulated clock starts at 5 s, so nothing may treat 0 as "no time"
// run until the ring is primed, polling with a zero-frame callback after every event (a poll that takes no frames, so priming does not consume a burst); returns the virtual time since start
static uint64_t sim_prime(void) {
    while (!O.primed) { assert(sim_next(T0 + 200 * MS)); aa_render(NULL, &O, out, 0); }
    return vnow - O.t0;
}

// ---- 1 + 2: pacing from the start, the startup queue, and the hold-off ---------------------------------------------------------------------------------------------------------------
// 8 blocks (2048 frames) are queued before the game's pump re-appends anything, and AAudio's 3 x 960 pre-fill burst arrives at t = 0. Nothing may leave the ring (no playback before the
// start-up hold-off), so the ring's fill is the feeder's output alone, which must equal the pacing formula at every instant: CHUNK frames at t = 0 and CHUNK more per STEP, capped at the
// target. NCA::PumpThread's startup buffers must be consumed at that rate (MLB The Show 26's splash-screen hang: all 8 emptied in ~1.5 ms). The stream plays silence, uncounted, until the
// ring holds its full target (commit 94edbbd7), i.e. at the 10th chunk: 9 STEPs.
static void test_pacing_and_holdoff(void) {
    setup(8, 1); sim_start(T0);
    uint64_t t_primed = 0, tgt = O.target, prime_at = (uint64_t)((tgt + FEED_CHUNK - 1) / FEED_CHUNK - 1) * STEP;
    for (uint64_t t = 0; t <= 40 * MS && !t_primed; t += 10000) {
        sim_to(T0 + t);
        uint64_t want = CHUNK_FRAMES(t); if (want > tgt) want = tgt;
        EXPECT(ring_fill(), want, "pacing: ring fill");
        EXPECT(atomic_load(&A.rel_tail), want / BF, "pacing: startup blocks consumed");   // 256-frame blocks released once drained, never ahead of the paced fill
        EXPECT(atomic_load(&A.q_head), want / BF, "pacing: startup queue head");
        if (!t) for (int c = 0; c < 3; c++) { cb_exec(BURST); EXPECT(served_total, 0, "hold-off: pre-fill burst %d played", c); }   // AAudio's initial burst: silence, nothing taken from the ring
        aa_render(NULL, &O, out, 0);   // the priming poll
        if (O.primed) { t_primed = t; break; }
        cb_exec(48);   // a callback before that: silence, uncounted, and the ring is left alone
        EXPECT(served_total, 0, "hold-off: frames played before the ring is full"); EXPECT(atomic_load(&O.rh), 0, "hold-off: ring consumed before it is full"); EXPECT(under(), 0, "hold-off: underruns counted");
    }
    EXPECT(t_primed, prime_at, "hold-off: playback starts when the ring reaches its target (ns)");
    EXPECT(ring_fill(), tgt, "hold-off: ring at priming");
    EXPECT(wrong, 0, "hold-off: sound before priming");
    sim_to(T0 + 100 * MS);   // and the feeder idles at the target: it pulls nothing more from the startup queue
    EXPECT(ring_fill(), tgt, "idle ring"); EXPECT(atomic_load(&A.rel_tail), tgt / BF, "startup blocks consumed once the ring is full");
    printf("audio feed: pacing: ring = %d frames per %llu us from t = 0 (exact at every 10 us), %u of 8 startup blocks taken by the full ring; playback starts at %llu us\n", FEED_CHUNK, (unsigned long long)(STEP / 1000), (unsigned)(tgt / BF), (unsigned long long)(t_primed / 1000));
    sim_end();
}

// ---- 3: a steady game, from the first callback after priming, at every phase of the card's 20 ms callbacks ------------------------------------------------------------------------------
// 3 blocks of 256 frames queued, recycled at once: 100 callbacks of 960 frames, the first at `phase` after the priming poll, no refill step: every one must play, and every sample is the
// downmix. (The ring holds 1.25 bursts; the feeder supplies ~1.05x what the card takes.)
static void test_steady(void) {
    static const uint64_t phases[] = {0, 1 * MS, 7300000, 19990000};
    for (unsigned p = 0; p < sizeof phases / sizeof *phases; p++) {
        setup(NB, 1); sim_start(T0); game_on = 1;
        uint64_t tp = sim_prime(); EXPECT(tp, 9 * STEP, "steady: priming time");
        cb_on = 1; cb_fr = BURST; cb_per = 20 * MS; cb_t = vnow + phases[p]; unsigned c0 = under();
        sim_to(vnow + 100 * 20 * MS - 1);   // phases below 20 ms: exactly 100 callbacks fall inside
        EXPECT(cb_count, 100, "steady: callbacks"); EXPECT(under() - c0, 0, "steady: underruns (phase %llu us)", (unsigned long long)(phases[p] / 1000));
        EXPECT(served_total, 100 * BURST, "steady: frames played"); EXPECT(wrong, 0, "steady: wrong samples");
        // GetAudioOutPlayedSampleCount counts what the feeder took from the guest queue: the frames the card played plus the ring's fill (the lead the ring gives, at most its target), no silence
        EXPECT(atomic_load(&A.played_bytes) / (2 * (uint64_t)A.ch), served_total + ring_fill(), "steady: played sample count = frames played + ring"); EXPECT(ring_fill() <= O.target, 1, "steady: ring lead within its target");
        sim_end();
    }
    printf("audio feed: steady game (%d-frame blocks queued x%d, %d-frame callbacks): 0 underruns and 0 wrong samples over 100 callbacks at 4 callback phases from the priming poll\n", BF, NB, BURST);
}

// ---- 4: the feeder stalled while playback continues -----------------------------------------------------------------------------------------------------------------------------------
// The card takes 48 frames every 1 ms. At an idle poll of the feeder (ring full, its pacing clock set to the poll: next = P, sleep 2 ms) the wake is delayed by S, so it comes lag = 2 ms + S
// behind its pacing clock, with the ring drained by the callbacks in between. The step at the wake must refill by owed(lag): the real time missed up to 30 ms / FEED_CATCHUP, never past the
// target. A stall the ring can absorb (48 frames/ms of 1200) has no underrun; a longer one underruns by exactly what the card asked for beyond the ring: 48 frames per callback.
// The game keeps 8 blocks (2048 frames) queued here: a step can take only what is queued, so with the 3 blocks of the steady case (768 frames) the refill would be bounded by the queue
// instead of by the feeder's debt, which is the game's own limit and not what this check is about.
static void test_stall(uint64_t S) {
    setup(8, 1); sim_start(T0); game_on = 1;
    sim_prime(); cb_on = 1; cb_fr = 48; cb_per = MS; cb_t = vnow + MS / 3;   // the callbacks are off the feeder's own 2.38 ms / 2 ms grid
    sim_to(vnow + 100 * MS);
    do assert(sim_next(vnow + 20 * MS)); while (!(last_ev == 'f' && last_us == 2000));   // an idle poll of the feeder: the ring is full
    uint64_t P = vnow, W, cb0 = cb_t; unsigned u0 = under(); uint64_t ub0 = atomic_load(&A.under_b);
    EXPECT(ring_fill(), O.target, "stall: ring at the idle poll"); EXPECT(fw, P + 2 * MS, "stall: idle sleep"); EXPECT(fnext, P, "stall: pacing clock at the idle poll");
    fw += S; W = fw;
    uint64_t calls = calls_in(P, W); int64_t drain = 48 * (int64_t)calls;   // callbacks of [P, W) (the one at P is after the poll), the feeder's wake at W comes before the one at W
    uint32_t fill_w = drain >= (int64_t)O.target ? 0 : O.target - (uint32_t)drain, want_n = owed(W - P, fill_w, O.target);
    while (!(sim_next(W) && last_ev == 'f' && vnow == W)) ;
    EXPECT(ring_fill(), fill_w + want_n, "stall %llu ms: ring after the late wake", (unsigned long long)(S / MS));
    unsigned want_u = calls > 25 ? (unsigned)(calls - 25) : 0; uint64_t want_missing = drain > (int64_t)O.target ? (uint64_t)(drain - O.target) : 0;
    EXPECT(under() - u0, want_u, "stall %llu ms: underruns", (unsigned long long)(S / MS)); EXPECT((atomic_load(&A.under_b) - ub0) / 12, want_missing, "stall %llu ms: frames missing", (unsigned long long)(S / MS));
    sim_to(W + 300 * MS);   // the stream settles with no underruns beyond the stall's own (below), and the underruns noted for the start-up log:
    {   // each counted underrun was noted (the first 8: nothing drains the ring here): the first is the callback that finds the ring empty, 25 callbacks of 48 frames after P, with the feeder's last step at P
        aa_uv_line l[AA_UV_N]; int nl = aa_uv_take(&O, 7, l, AA_UV_N);
        EXPECT(nl, want_u > AA_UV_N ? AA_UV_N : want_u, "stall %llu ms: underruns noted", (unsigned long long)(S / MS));
        for (int i = 0; i < nl; i++) {
            const struct aa_uv *u = &l[i].u;
            EXPECT(l[i].k, i + 1, "stall: underrun number"); EXPECT(l[i].t0, O.t0, "stall: stream start"); EXPECT(l[i].tp, O.t0 + 9 * STEP, "stall: priming time");
            EXPECT(u->t, cb0 + (25 + i) * MS, "stall: time of the underrun"); EXPECT(u->frames, 48, "stall: callback frames"); EXPECT(u->miss, 48, "stall: frames missing"); EXPECT(u->fill, 0, "stall: ring before the callback");
            EXPECT(u->qd, 8, "stall: guest queue depth"); EXPECT(u->t_feed, P, "stall: feeder's last step"); EXPECT(u->t_app != 0 && u->t_app <= P, 1, "stall: game's last append");
            assert(!strcmp(aa_uv_class(u), "feeder-late"));
        }
        if (nl && S == 26 * MS) aa_uv_log(&l[0]);
    }
    EXPECT(under() - u0, want_u, "stall %llu ms: underruns after recovery", (unsigned long long)(S / MS)); EXPECT(wrong, 0, "stall: wrong samples");
    printf("audio feed: feeder stalled %2llu ms (lag %2llu ms): ring %4u -> %4u frames at the wake (+%u owed), %u underruns, %llu frames missing\n", (unsigned long long)(S / MS), (unsigned long long)((W - P) / MS), fill_w, fill_w + want_n, want_n, under() - u0, (unsigned long long)want_missing);
    sim_end();
}

// ---- 4b: the guest queue runs dry: the game has nothing queued ----------------------------------------------------------------------------------------------------------------------
// 8 blocks (2048 frames) and no game pump: the feeder is on time, and once the card has played the 2048 frames the callback finds the ring short and the queue empty (game-empty). The 43rd
// callback of 48 frames gets the last 32 frames and misses 16; the game never appended, so there is no append time. The other classes are taken from the numbers alone.
static void test_game_empty(void) {
    setup(8, 1); sim_start(T0);
    sim_prime(); cb_on = 1; cb_fr = 48; cb_per = MS; cb_t = vnow + MS / 3; uint64_t cb0 = cb_t;
    sim_to(vnow + 100 * MS);
    aa_uv_line l[AA_UV_N]; int nl = aa_uv_take(&O, 3, l, AA_UV_N); EXPECT(nl, AA_UV_N, "game-empty: underruns noted");
    const struct aa_uv *u = &l[0].u;
    EXPECT(u->t, cb0 + 42 * MS, "game-empty: time"); EXPECT(u->frames, 48, "game-empty: callback frames"); EXPECT(u->miss, 16, "game-empty: frames missing"); EXPECT(u->fill, 32, "game-empty: ring");
    EXPECT(u->qd, 0, "game-empty: guest queue depth"); EXPECT(u->t_app, 0, "game-empty: game's append"); assert(!strcmp(aa_uv_class(u), "game-empty"));
    for (int i = 1; i < nl; i++) { EXPECT(l[i].u.miss, 48, "game-empty: later underruns"); EXPECT(l[i].u.fill, 0, "game-empty: later ring"); }
    aa_uv_log(&l[0]);
    // the rest of the rule: a queued block and a feeder on time is game-late once the game has not appended for 2 callback lengths (at least 20 ms), none-late before that
    struct aa_uv v = {1000 * MS, 999 * MS, 900 * MS, 48, 0, 3, 48};
    assert(!strcmp(aa_uv_class(&v), "game-late")); v.t_app = 990 * MS; assert(!strcmp(aa_uv_class(&v), "none-late")); v.t_feed = 994 * MS; assert(!strcmp(aa_uv_class(&v), "feeder-late"));
    v.qd = 0; assert(!strcmp(aa_uv_class(&v), "game-empty"));
    sim_end();
}

// ---- 5: the pacing is reset by an idle ring and by suspend --------------------------------------------------------------------------------------------------------------------------
static void test_resets(void) {
    setup(NB, 1); sim_start(T0); game_on = 1;
    sim_prime(); sim_to(vnow + 1000 * MS);   // a full ring, idle for a second: no callbacks, the feeder polls every 2 ms
    do assert(sim_next(vnow + 5 * MS)); while (!(last_ev == 'f' && last_us == 2000));
    uint64_t P = vnow; EXPECT(ring_fill(), O.target, "idle: ring"); sim_to(P + MS / 2);
    cb_exec(600); EXPECT(ring_fill(), O.target - 600, "idle: ring after a 600-frame callback");
    // the feeder owes the 2 ms it slept, not the second it idled: FEED_CHUNK + 2 ms * 120 / 2.38 ms frames
    sim_to(P + 2 * MS); EXPECT(ring_fill(), O.target - 600 + FEED_CHUNK + (uint32_t)(2 * MS * FEED_CHUNK / STEP), "idle: ring after the first step (the pacing clock restarts at an idle ring)");
    // suspend: the ring stands still for 10 s, then resumes with no burst: one chunk, then one per STEP
    uint32_t f0 = ring_fill(); susp = 1; sim_to(vnow + 10000 * MS); EXPECT(ring_fill(), f0, "suspend: ring while suspended");
    susp = 0; do assert(sim_next(vnow + 200 * MS)); while (last_ev != 'f' || ring_fill() == f0);
    EXPECT(ring_fill(), f0 + FEED_CHUNK, "suspend: ring at the first step after the resume");
    sim_to(fw); EXPECT(ring_fill(), f0 + 2 * FEED_CHUNK, "suspend: ring at the second step");
    printf("audio feed: pacing resets: idle ring -> +%u frames at the first step (2 ms owed); 10 s suspend -> +%d frames (no burst)\n", FEED_CHUNK + (unsigned)(2 * MS * FEED_CHUNK / STEP), FEED_CHUNK);
    sim_end();
}

// ---- the opt-in stress mode: a real thread on the real clock -------------------------------------------------------------------------------------------------------------------------
static _Atomic int game_run;
static void *game_thread(void *p) {   // the game's audio thread, on its own: a released block goes straight back
    (void)p;
    while (atomic_load(&game_run)) { if (atomic_load(&A.rel_head) == atomic_load(&A.rel_tail)) { usleep(200); continue; } recycle(); }
    return NULL;
}
static int stress(void) {
    const char *s = getenv("AUDIO_FEED_STRESS_SECS"); int secs = s ? atoi(s) : 10; if (secs < 1) secs = 10;
    setup(NB, 1); vmode = 0; atomic_store(&game_run, 1); pthread_t g; pthread_create(&g, NULL, game_thread, NULL);
    aa_feed_start(&O); uint64_t t0 = real_ns();
    while (!O.primed) { aa_render(NULL, &O, out, 0); if (real_ns() - t0 > 2000000000ull) { puts("audio feed stress: stream never primed"); fflush(stdout); abort(); } usleep(200); }
    uint64_t prime_ns = real_ns() - O.t0, next = real_ns() + 20 * MS; unsigned u0 = under(); unsigned long bad = 0, cbs = 0;
    for (; real_ns() - t0 < (uint64_t)secs * 1000000000ull; cbs++) {
        struct timespec ts = {(time_t)(next / 1000000000ull), (long)(next % 1000000000ull)}; clock_nanosleep(CLOCK_MONOTONIC, TIMER_ABSTIME, &ts, NULL); next += 20 * MS;
        uint64_t ub0 = atomic_load(&A.under_b); memset(out, 0x55, sizeof out); aa_render(NULL, &O, out, BURST);
        uint32_t served = BURST - (uint32_t)((atomic_load(&A.under_b) - ub0) / 12);
        for (uint32_t f = 0; f < BURST; f++) if (f < served ? (out[f * 2] != 10000 + 7070 || out[f * 2 + 1] != 7070) : (out[f * 2] != 0 || out[f * 2 + 1] != 0)) bad++;
    }
    unsigned du = under() - u0;
    aa_feed_stop(&O); atomic_store(&game_run, 0); pthread_join(g, NULL); free(O.ring);
    printf("audio feed stress: %d s, %lu callbacks of %d frames on the real clock with a real feeder thread: %u underruns, %lu wrong samples, longest feeder oversleep %llu us, primed after %llu us\n",
           secs, cbs, BURST, du, bad, (unsigned long long)(atomic_load(&feeder_late_ns) / 1000), (unsigned long long)(prime_ns / 1000));
    fflush(stdout); return bad != 0;   // timing is only reported; a wrong sample is a bug at any speed
}

int main(void) {
    // one callback, no ring: a 6-channel block reaches the stereo device whole and in order (the frame stride is the guest's 12 bytes, the device's 4), the rest is silence
    setup(NB, 0); memset(out, 0x55, sizeof out);
    aa_render(NULL, &O, out, BURST);
    for (int f = 0; f < NB * BF; f++) assert(out[f * 2] == 10000 + 7070 && out[f * 2 + 1] == 7070);
    for (int f = NB * BF; f < BURST; f++) assert(out[f * 2] == 0 && out[f * 2 + 1] == 0);
    assert(atomic_load(&A.under_n) >= 1 && atomic_load(&A.under_b) == (BURST - NB * BF) * 12);   // the shortfall in the guest's 6-channel bytes (one underrun per 128-frame pull that found the queue empty)
    assert(atomic_load(&A.rel_tail) == NB);
    // without the ring, 25 callbacks of a shallow queue that the game refills between them: every one comes up short (the report)
    {
        setup(NB, 0); vmode = 1; vnow = T0; game_on = 1; cb_on = 1; cb_fr = BURST; cb_per = 20 * MS; cb_t = vnow; wrong = cb_count = served_total = 0;
        sim_to(vnow + 25 * 20 * MS - 1);
        EXPECT(cb_count, 25, "no ring: callbacks"); EXPECT(served_total, 25 * NB * BF, "no ring: frames played"); EXPECT(wrong, 0, "no ring: wrong samples");
        printf("audio feed: burst of %d frames, %d-frame blocks queued x%d: %u underruns in 25 callbacks without the ring\n", BURST, BF, NB, under());
        EXPECT(under(), 25 * 2, "no ring: underruns");   // two per callback, as counted by pull_x on this queue
        vmode = 0;
    }
    test_pacing_and_holdoff();
    test_steady();
    { static const unsigned stalls[] = {5, 15, 22, 26, 40}; for (unsigned i = 0; i < sizeof stalls / sizeof *stalls; i++) test_stall(stalls[i] * MS); }
    test_game_empty();
    test_resets();
    // unopened AudioOut getters fall back to the guest struct (matching the SDK's single load) instead of aborting;
    // ContainsAudioOutBuffer returns 0 for an unopened output and tracks pending + unreleased buffers when open
    {
        uint32_t unopen[4] = {0, 0, 0, 1};
        assert(h_au_Rate(unopen) == 0 && h_au_Ch(unopen) == 0 && h_au_Fmt(unopen) == 0);
        assert(h_au_Contains(unopen, &blk[0]) == 0);
    }
    // ContainsAudioOutBuffer on an OPEN output: a buffer is contained from its append until GetReleasedAudioOutBuffer hands it back
    {
        static gbuf X, Y, never; static int16_t px[BF * 6];
        memset(&A, 0, sizeof A); memset(&O, 0, sizeof O);
        A.ch = 6; atomic_init(&A.state, STATE_STARTED); atomic_init(&A.vol, 0x3f800000u);
        X = (gbuf){px, sizeof px, sizeof px}; Y = X;
        assert(h_au_Contains(guest_au, &X) == 0);                       // open but nothing appended yet
        assert(h_au_Append(guest_au, &X) && h_au_Append(guest_au, &Y));
        assert(h_au_Contains(guest_au, &X) == 1 && h_au_Contains(guest_au, &Y) == 1);   // pending in q
        assert(h_au_Contains(guest_au, &never) == 0);                   // never appended
        assert(atomic_load(&A.rel_tail) == 0);
        int16_t o2[BF * 2]; pull_device(&A, (uint8_t *)o2, BF * 4);     // one block played: X moves from q to rel, Y stays pending
        assert(atomic_load(&A.rel_tail) - atomic_load(&A.rel_head) == 1);
        assert(h_au_Contains(guest_au, &X) == 1);                       // played, not yet returned by GetReleasedAudioOutBuffer
        assert(h_au_Contains(guest_au, &Y) == 1);
        assert(h_au_Released(guest_au) == &X);
        assert(h_au_Contains(guest_au, &X) == 0);                       // returned: no longer contained
        assert(h_au_Contains(guest_au, &Y) == 1 && h_au_Contains(guest_au, &never) == 0);
    }
    if (getenv("AUDIO_FEED_STRESS") && atoi(getenv("AUDIO_FEED_STRESS")) && stress()) return 1;
    puts("audio feed: six-channel blocks through the stereo path, ring, startup pacing, catch-up and underrun accounting passed");
    return 0;
}
