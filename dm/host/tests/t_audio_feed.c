// PEANUTS: a Peanuts test file (the feeder ring in hle_audio.c, DM_AUDIO_FEED)
// The Android output path of hle_audio.c on Linux (stubbed AAudio): a six-channel AudioOut played through the stereo device callback, and the feeder ring that keeps a game with
// a shallow queue (3 blocks of 256 frames) from underrunning a 960-frame burst (Octopath Traveler 0, issue #9). The "game" is a thread that gives each released block back at once.
#include <stdbool.h>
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
// the feeder thread's sleeps can be made late once, as a thread the scheduler did not run: test_usleep (the feeder's usleep in this translation unit) adds feeder_stall_us to the
// next sleep it is asked for
#include <unistd.h>
#include <stdatomic.h>
static __thread int is_feeder; static _Atomic unsigned feeder_stall_us;
static int test_usleep(useconds_t us) {
    unsigned st = is_feeder ? atomic_exchange(&feeder_stall_us, 0) : 0;
    return usleep(us + st);
}
#define usleep test_usleep
#include "../hle_audio.c"
#undef usleep
#include <assert.h>
#include <time.h>
__thread _Atomic int dm_host_work;
uint64_t now_ns(void) { struct timespec t; clock_gettime(CLOCK_MONOTONIC, &t); return (uint64_t)t.tv_sec * 1000000000ull + t.tv_nsec; }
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
static int16_t pcm[NB][BF * 6];
static gbuf blk[NB];
static struct aa_out O;
static _Atomic int game_run;
static void *game(void *p) {   // as the game's audio thread: a released block goes straight back to the pending queue
    (void)p;
    while (atomic_load(&game_run)) {
        uint32_t rh = atomic_load(&A.rel_head), rt = atomic_load(&A.rel_tail);
        if (rh == rt) { usleep(200); continue; }
        gbuf *b = A.rel[rh & (RELMAX - 1)]; atomic_store(&A.rel_head, rh + 1);
        uint32_t qt = atomic_load(&A.q_tail); A.q[qt & (QMAX - 1)] = b; atomic_store(&A.q_tail, qt + 1);
    }
    return NULL;
}
static void setup(int feed) {
    memset(&A, 0, sizeof A); memset(&O, 0, sizeof O);
    A.ch = 6; atomic_init(&A.state, STATE_STARTED); atomic_init(&A.vol, 0x3f800000u);
    for (int i = 0; i < NB; i++) {
        for (int f = 0; f < BF; f++) { int16_t *s = pcm[i] + f * 6; memset(s, 0, 12); s[0] = 10000; s[2] = 10000; }   // front left and center: left 10000 + 7070, right 7070
        blk[i] = (gbuf){pcm[i], sizeof pcm[i], sizeof pcm[i]}; A.q[i] = &blk[i];
    }
    atomic_init(&A.q_tail, NB);
    O.a = &A; O.ch = 2; O.rate = RATE; atomic_init(&O.lost, 0);
    if (feed) { O.ring = malloc((size_t)FEED_RING * 4); O.target = BURST + RATE / 200; }
}
// The feeder holds the stream in silence (uncounted, by design) until the ring has a burst: BURST frames at ~1.05x real time is about 20 ms. PRIME_MAX_NS is 2x that: a longer
// hold-off must fail here instead of passing unnoticed. The ring run is compared only once primed, so what is checked is the audio after the hold-off, not the hold-off's silence.
enum { PRIME_MAX_NS = 40000000 };
static uint64_t prime_ns;   // measured: stream start to the ring holding the prime threshold
static unsigned run(int feed, int *bad_samples) {
    setup(feed); atomic_store(&game_run, 1); pthread_t g; pthread_create(&g, NULL, game, NULL);
    aa_feed_start(&O);
    int16_t out[BURST * 2]; *bad_samples = 0;
    if (feed) {
        uint64_t dt;
        while (!O.primed) {   // the callback itself decides: aa_take returns silence until its prime condition holds, then plays (this call's burst is discarded)
            aa_render(NULL, &O, out, BURST);
            if (O.primed) break;
            if ((dt = now_ns() - O.t0) > 2000000000ull) { printf("audio feed: stream never primed in %llu ms\n", (unsigned long long)(dt / 1000000)); fflush(stdout); abort(); }
            usleep(200);
        }
        prime_ns = now_ns() - O.t0;
        if (prime_ns > PRIME_MAX_NS) { printf("audio feed: ring primed after %llu us, limit %llu us\n", (unsigned long long)(prime_ns / 1000), (unsigned long long)(PRIME_MAX_NS / 1000)); fflush(stdout); abort(); }
        // then let the ring refill to its target, the state the stream settled in before the hold-off existed: the callbacks take 960 frames per 20 ms against ~1008 supplied, so a ring
        // that starts at the prime threshold (960) has no headroom for the game thread's recycle latency and shows an occasional underrun that is the test's pacing, not the feeder
        while (atomic_load(&O.rt) - atomic_load(&O.rh) < O.target && now_ns() - O.t0 < 2000000000ull) usleep(200);
    }
    for (int c = 0; c < 25; c++) {
        memset(out, 0x55, sizeof out);
        aa_render(NULL, &O, out, BURST);
        if (c || feed) for (int f = 0; f < BURST; f++) if (out[f * 2] != 10000 + 7070 || out[f * 2 + 1] != 7070) (*bad_samples)++;
        usleep(20000);
    }
    aa_feed_stop(&O); atomic_store(&game_run, 0); pthread_join(g, NULL); free(O.ring);
    return (unsigned)atomic_load(&A.under_n);
}
int main(void) {
    // one callback, no ring: a 6-channel block reaches the stereo device whole and in order (the frame stride is the guest's 12 bytes, the device's 4), the rest is silence
    setup(0); int16_t out[BURST * 2]; memset(out, 0x55, sizeof out);
    aa_render(NULL, &O, out, BURST);
    for (int f = 0; f < NB * BF; f++) assert(out[f * 2] == 10000 + 7070 && out[f * 2 + 1] == 7070);
    for (int f = NB * BF; f < BURST; f++) assert(out[f * 2] == 0 && out[f * 2 + 1] == 0);
    assert(atomic_load(&A.under_n) >= 1 && atomic_load(&A.under_b) == (BURST - NB * BF) * 12);   // the shortfall in the guest's 6-channel bytes (one underrun per 128-frame pull that found the queue empty)
    assert(atomic_load(&A.rel_tail) == NB);
    int bad; unsigned plain = run(0, &bad), fed = run(1, &bad);
    printf("audio feed: burst of %d frames, %d-frame blocks queued x%d: %u underruns without the ring, %u with it (%d wrong samples after priming at %llu us)\n", BURST, BF, NB, plain, fed, bad, (unsigned long long)(prime_ns / 1000));
    fflush(stdout); assert(plain >= 20);   // a callback comes up short each time: the shallow queue, as in the report
    assert(bad == 0);   // once primed, every sample is the downmix
    assert(fed <= 1);
    // PEANUTS: a starved feeder catches up. The sound card keeps playing 48 frames/ms (the consumer below) while the feeder wakes 15 ms late once; the real time it missed is owed, so the
    // ring is back near its target soon after, not left ~720 frames short and draining (the catch-up was capped at two 120-frame steps, which the 1.05x pace never made up).
    {
        setup(1); atomic_store(&game_run, 1); pthread_t g; pthread_create(&g, NULL, game, NULL);
        aa_feed_start(&O);
        while (!O.primed) { aa_render(NULL, &O, out, BURST); if (now_ns() - O.t0 > 2000000000ull) { puts("audio feed: stream never primed"); fflush(stdout); abort(); } usleep(200); }
        while (atomic_load(&O.rt) - atomic_load(&O.rh) < O.target && now_ns() - O.t0 < 2000000000ull) usleep(200);
        uint64_t t_prev = now_ns(), t_start = t_prev, t_stall = 0; uint32_t sample = 0, low = O.target; unsigned u0 = (unsigned)atomic_load(&A.under_n);
        while (now_ns() - t_start < 120000000ull) {
            usleep(1000);
            uint64_t now = now_ns(); uint32_t fr = (uint32_t)((now - t_prev) * 48 / 1000000); t_prev += (uint64_t)fr * 1000000 / 48;   // what the card played since the last look
            if (fr > BURST) fr = BURST; aa_render(NULL, &O, out, (int32_t)fr);
            if (!t_stall && now - t_start >= 30000000ull) { t_stall = now; atomic_store(&feeder_stall_us, 15000); }
            if (t_stall && now - t_stall >= 15000000ull + 10000000ull && !sample) sample = atomic_load(&O.rt) - atomic_load(&O.rh);   // 10 ms after the late wake
        }
        unsigned du = (unsigned)atomic_load(&A.under_n) - u0; (void)low;
        aa_feed_stop(&O); atomic_store(&game_run, 0); pthread_join(g, NULL); free(O.ring);
        printf("audio feed: feeder 15 ms late once: ring %u of %u frames 10 ms after it woke, %u underruns\n", sample, O.target, du);
        fflush(stdout); assert(sample >= O.target - 4 * FEED_CHUNK);   // refilled (steady state saw 940-1060 here; the old two-step cap left 390-460, rising 2 frames/ms)
        assert(du == 0);
    }
    // PEANUTS: startup pacing: 8x256 frames queued before the game's pump starts re-appending, plus a 3x960 AAudio pre-fill burst at t=0.
    // The clock-paced feeder must not drain the whole initial queue in <15 ms (MLB The Show 26 SCREAM audio init deadlock).
    {
        static int16_t pcm8[8][BF * 6]; static gbuf blk8[8];
        memset(&A, 0, sizeof A); memset(&O, 0, sizeof O);
        A.ch = 6; atomic_init(&A.state, STATE_STARTED); atomic_init(&A.vol, 0x3f800000u);
        for (int i = 0; i < 8; i++) { blk8[i] = (gbuf){pcm8[i], sizeof pcm8[i], sizeof pcm8[i]}; A.q[i] = &blk8[i]; }
        atomic_init(&A.q_tail, 8);
        O.a = &A; O.ch = 2; O.rate = RATE; atomic_init(&O.lost, 0);
        O.ring = malloc((size_t)FEED_RING * 4); O.target = BURST + RATE / 200;
        aa_feed_start(&O);
        for (int c = 0; c < 3; c++) aa_render(NULL, &O, out, BURST);   // AAudio's initial 2880-frame pre-fill burst
        usleep(15000);
        uint32_t left = atomic_load(&A.q_tail) - atomic_load(&A.q_head);
        aa_feed_stop(&O); free(O.ring);
        printf("audio feed: startup pacing after 3x%d pre-fill + 15 ms: %u of 8 blocks still queued\n", BURST, left);
        assert(left >= 3 && left <= 6);   // coarse; 4 of 8 blocks are still queued without the pacing too, so the rate check below is the discriminating one
    }
    // PEANUTS: the pacing itself. With nothing playing from the ring, the feeder fills it toward its target (BURST + 5 ms = 1200 frames) at ~1.05x real time (120 frames per 2.38 ms,
    // 50.4 frames/ms) from the moment it starts, plus at most two steps (240 frames) of catch-up credit and one chunk (120) of granularity. Unpaced it fills the whole target in
    // well under a millisecond. Sample the fill as often as the scheduler allows and hold every sample to rate * elapsed + 360 frames: the bound is against real elapsed time
    // (read after the fill), so a descheduled test thread or a loaded machine only loosens it, and the paced run keeps >= ~600 frames of margin at 2 ms.
    {
        static int16_t pcmq[8][BF * 6]; static gbuf blkq[8];
        memset(&A, 0, sizeof A); memset(&O, 0, sizeof O);
        A.ch = 6; atomic_init(&A.state, STATE_STARTED); atomic_init(&A.vol, 0x3f800000u);
        for (int i = 0; i < 8; i++) { blkq[i] = (gbuf){pcmq[i], sizeof pcmq[i], sizeof pcmq[i]}; A.q[i] = &blkq[i]; }
        atomic_init(&A.q_tail, 8);
        O.a = &A; O.ch = 2; O.rate = RATE; atomic_init(&O.lost, 0);
        O.ring = malloc((size_t)FEED_RING * 4); O.target = BURST + RATE / 200;
        aa_feed_start(&O);
        uint32_t fill = 0; int samples = 0, early = 0; uint64_t dt = 0;
        while (fill < O.target && dt < 2000000000ull) {
            fill = atomic_load(&O.rt) - atomic_load(&O.rh);
            dt = now_ns() - O.t0; samples++;
            uint32_t bound = (uint32_t)(dt * FEED_CHUNK / FEED_STEP_NS) + 360;   // frames: dt ns * 120 / 2.38 ms
            if (dt < 10000000ull) early++;
            if (fill > bound) { printf("audio feed: pacing broken: %u frames in the ring after %llu us (bound %u)\n", fill, (unsigned long long)(dt / 1000), bound); fflush(stdout); abort(); }
            usleep(300);
        }
        aa_feed_stop(&O); free(O.ring);
        printf("audio feed: pacing: ring filled to %u frames in %llu us over %d samples (%d in the first 10 ms)\n", fill, (unsigned long long)(dt / 1000), samples, early);
        assert(fill >= O.target);   // and it does get there
    }
    // PEANUTS(upstream-candidate): unopened AudioOut getters fall back to the guest struct (matching the SDK's single load) instead of aborting;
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
    puts("audio feed: six-channel blocks through the stereo path, ring, startup pacing, and underrun accounting passed");
    return 0;
}
