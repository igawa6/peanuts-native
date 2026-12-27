// Recovery from a frozen shared endpoint, on Linux with a small stand-in for audioserver: every shared stream plays through one endpoint, which lives until the last stream on it is closed.
// A frozen endpoint accepts opens and starts but never moves a frame: each stream times out, as on an AYN Odin 3 (Android 15) after a long sleep, and a stream reopened while another one is
// still open gets the same endpoint again. The outputs must come back by themselves after a suspend and after a freeze during play, with outputs the game keeps open but stopped too.
#define T_AUDIO_OWN_STREAMS
#include "t_audio_linux.h"
#include <assert.h>
__thread _Atomic int dm_host_work;   // defined by the graphics host in a full build

uint64_t now_ns(void) { struct timespec t; clock_gettime(CLOCK_MONOTONIC, &t); return (uint64_t)t.tv_sec * 1000000000ull + t.tv_nsec; }
static struct { const void *k; void *v; } om[8];
void *objmap_get(const void *k) { for (int i = 0; i < 8; i++) if (om[i].k == k) return om[i].v; return NULL; }
void objmap_put(const void *k, void *v) { for (int i = 0; i < 8; i++) if (!om[i].k) { om[i].k = k; om[i].v = v; return; } }
void *objmap_del(const void *k) { for (int i = 0; i < 8; i++) if (om[i].k == k) { om[i].k = 0; return om[i].v; } return NULL; }
void hle_signal_system_event(void *g) { (void)g; }
void hle_bind_system_event(void *g, int autoclear) { (void)g; (void)autoclear; }
module_t *module_of(const void *p) { (void)p; return NULL; }
int dm_guest_as_contains(uintptr_t a) { (void)a; return 0; }
void dm_host_helper_qos(plat_qos_t q) { (void)q; }

// ---- the stand-in for audioserver ----
enum { TIMEOUT_MS = 200, ERR_TIMEOUT = -885 };   // the client's processData timeout (2,200 ms on the device)
static struct { pthread_mutex_t m; int refs, frozen, made; } ep = {PTHREAD_MUTEX_INITIALIZER, 0, 0, 0};
struct AAudioStreamBuilder { AAudioStream_dataCallback data; AAudioStream_errorCallback err; void *ctx, *ectx; };
struct AAudioStream { AAudioStream_dataCallback data; AAudioStream_errorCallback err; void *ctx, *ectx; pthread_t th; int joinable; _Atomic int run, state; };
static void ep_freeze(void) { pthread_mutex_lock(&ep.m); ep.frozen = ep.refs > 0; pthread_mutex_unlock(&ep.m); }
static int ep_get(int *field) { pthread_mutex_lock(&ep.m); int v = *field; pthread_mutex_unlock(&ep.m); return v; }
static void *stream_thread(void *p) {
    AAudioStream *s = p; int16_t buf[96 * 2]; int stuck = 0;
    while (atomic_load(&s->run)) {
        usleep(2000);
        if (!ep_get(&ep.frozen)) { stuck = 0; s->data(s, s->ctx, buf, 96); continue; }
        stuck += 2;
        if (stuck >= TIMEOUT_MS) { s->err(s, s->ectx, ERR_TIMEOUT); break; }
    }
    return NULL;
}
aaudio_result_t AAudio_createStreamBuilder(AAudioStreamBuilder **b) { *b = calloc(1, sizeof **b); return AAUDIO_OK; }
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
void AAudioStreamBuilder_setDataCallback(AAudioStreamBuilder *b, AAudioStream_dataCallback f, void *c) { b->data = f; b->ctx = c; }
void AAudioStreamBuilder_setErrorCallback(AAudioStreamBuilder *b, AAudioStream_errorCallback f, void *c) { b->err = f; b->ectx = c; }
aaudio_result_t AAudioStreamBuilder_openStream(AAudioStreamBuilder *b, AAudioStream **out) {
    AAudioStream *s = calloc(1, sizeof *s); s->data = b->data; s->err = b->err; s->ctx = b->ctx; s->ectx = b->ectx;
    atomic_init(&s->run, 0); atomic_init(&s->state, 2);
    pthread_mutex_lock(&ep.m); if (!ep.refs++) { ep.frozen = 0; ep.made++; } pthread_mutex_unlock(&ep.m);
    *out = s; return AAUDIO_OK;
}
aaudio_result_t AAudioStreamBuilder_delete(AAudioStreamBuilder *b) { free(b); return AAUDIO_OK; }
aaudio_result_t AAudioStream_requestStop(AAudioStream *s) {
    atomic_store(&s->run, 0); if (s->joinable) { pthread_join(s->th, NULL); s->joinable = 0; }
    atomic_store(&s->state, AAUDIO_STREAM_STATE_STOPPED); return AAUDIO_OK;
}
aaudio_result_t AAudioStream_close(AAudioStream *s) {
    AAudioStream_requestStop(s);
    pthread_mutex_lock(&ep.m); ep.refs--; assert(ep.refs >= 0); pthread_mutex_unlock(&ep.m);
    free(s); return AAUDIO_OK;
}
aaudio_result_t AAudioStream_requestStart(AAudioStream *s) {
    AAudioStream_requestStop(s); atomic_store(&s->run, 1); atomic_store(&s->state, 4);
    s->joinable = !pthread_create(&s->th, NULL, stream_thread, s); return AAUDIO_OK;
}
int32_t AAudioStream_getBufferCapacityInFrames(AAudioStream *s) { (void)s; return 1536; }
int32_t AAudioStream_getDeviceId(AAudioStream *s) { (void)s; return 2; }
int32_t AAudioStream_getFramesPerBurst(AAudioStream *s) { (void)s; return 96; }
int32_t AAudioStream_getPerformanceMode(AAudioStream *s) { (void)s; return AAUDIO_PERFORMANCE_MODE_LOW_LATENCY; }
int32_t AAudioStream_getSampleRate(AAudioStream *s) { (void)s; return 48000; }
int32_t AAudioStream_getSharingMode(AAudioStream *s) { (void)s; return AAUDIO_SHARING_MODE_SHARED; }
aaudio_stream_state_t AAudioStream_getState(AAudioStream *s) { return atomic_load(&s->state); }
aaudio_result_t AAudioStream_setBufferSizeInFrames(AAudioStream *s, int32_t n) { (void)s; return n; }
aaudio_result_t AAudioStream_waitForStateChange(AAudioStream *s, aaudio_stream_state_t i, aaudio_stream_state_t *o, int64_t t) { (void)i; (void)t; *o = atomic_load(&s->state); return AAUDIO_OK; }

// ---- the checks ----
static uint32_t guest[2][16];
static uint64_t calls(int i) { return atomic_load_explicit(&ao(guest[i])->cb_n, memory_order_relaxed); }
static int plays(int i) { uint64_t n = calls(i); usleep(60000); return calls(i) >= n + 5; }
static int back_after_ms(int mask, int limit) {   // ms until every output of the mask plays, -1 when it never does within the limit
    uint64_t t0 = now_ns();
    for (;;) {
        int ok = 1; for (int i = 0; i < 2; i++) if (mask >> i & 1) ok &= plays(i);
        int ms = (int)((now_ns() - t0) / 1000000); if (ok) return ms;
        if (ms > limit) return -1;
    }
}
static int bad;
static void check(const char *what, int ms) { printf("%-66s %s", what, ms < 0 ? "SILENT\n" : "ok"); if (ms >= 0) printf(" (%d ms)\n", ms); else bad = 1; fflush(stdout); }

int main(int argc, char **argv) {
    int only = argc > 1 ? atoi(argv[1]) : 0;   // one case alone, 0 all
    setenv("DM_AUDIO", "1", 1);
    uint8_t prm[16]; h_au_InitParam(prm);
    for (int i = 0; i < 2; i++) assert(h_au_OpenDef0(guest[i], prm) == RES_OK);
    h_au_Start(guest[0]); h_au_Start(guest[1]);
    check("two outputs play", back_after_ms(3, 2000));
    if (!only || only == 1) {
        dm_audio_suspend(1); usleep(100000); dm_audio_suspend(0);
        check("suspend and resume, healthy endpoint", back_after_ms(3, 8000));
    }
    if (!only || only == 2) {
        dm_audio_suspend(1); ep_freeze(); usleep(100000); dm_audio_suspend(0);
        check("the endpoint froze while suspended", back_after_ms(3, 8000));
    }
    if (!only || only == 3) {
        h_au_Stop(guest[1]); dm_audio_suspend(1); ep_freeze(); usleep(100000); dm_audio_suspend(0);
        check("the same, one output open but stopped", back_after_ms(1, 8000));
        h_au_Start(guest[1]); check("  the stopped output starts again", back_after_ms(3, 8000));
    }
    if (!only || only == 4) {
        ep_freeze(); check("the endpoint froze during play", back_after_ms(3, 12000));
    }
    if (!only || only == 5) {
        h_au_Stop(guest[1]); ep_freeze(); check("froze during play, one output open but stopped", back_after_ms(1, 12000));
        h_au_Start(guest[1]); check("  the stopped output starts again", back_after_ms(3, 8000));
    }
    h_au_Close(guest[0]); h_au_Close(guest[1]);
    assert(ep_get(&ep.refs) == 0);   // no stream leaked
    puts(bad ? "audio frozen endpoint: FAILED" : "audio frozen endpoint: all outputs came back");
    return bad;
}
