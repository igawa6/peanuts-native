"""A movie of the Switch 2's video decoder API (engine/host/hle_codec_video.c) shows every picture, also when the game sends its packets well ahead of the pictures it shows.
A phone's decoder keeps the newest pictures of a stream and gives them up together at the end-of-stream packet: all of them must reach the game, the last one marked as the end.
hle_codec_video.c, hle_movie_av1.c and plat/movie_avc_android.c are compiled whole and as they are, as if for Android arm64, and driven through the nn::codec calls a game
makes. The test's own are the system libraries under them, MediaCodec, dav1d and libvpx (a decoder that keeps a set number of pictures back until the end of the stream), and
the game's events. Skipped without a C compiler."""
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import unittest

REPO = Path(__file__).resolve().parents[1]
HOST = REPO / 'engine/host'
WAITING = 12   # decoded pictures that may wait for the game while a stream runs (CV_HOLD)

DRIVER = r'''
#include "hle.h"
#include <unistd.h>
#undef PLAT_TABLE
#define PLAT_TABLE(name) __attribute__((unused))
// Whether the decode thread sleeps with nothing to wake it (decoder lock held): the game below waits for that, so the counts do not depend on the machine's load
static int parked; static __thread int decode_thread;
static int t_wait(pthread_cond_t *c, pthread_mutex_t *m) { if (decode_thread) parked = 1; int r = pthread_cond_wait(c, m); if (decode_thread) parked = 0; return r; }
static int t_signal(pthread_cond_t *c) { parked = 0; return pthread_cond_signal(c); }
#define pthread_cond_wait t_wait
#define pthread_cond_signal t_signal
#include "hle_codec_video.c"
#include "dav1d/dav1d.h"
#include "android/av_android.h"
#include <media/NdkMediaCodec.h>

// ---- the host around the decoder ----
__thread _Atomic int dm_host_work;
uint64_t now_ns(void) { struct timespec t; clock_gettime(CLOCK_MONOTONIC, &t); return (uint64_t)t.tv_sec * 1000000000ull + (uint64_t)t.tv_nsec; }
void plat_thread_set_name(const char *n) { decode_thread = !strncmp(n, "dm-codec", 8); }
void hle_signal_system_event(void *e) { (void)e; }
void hle_clear_system_event(void *e) { (void)e; }
void hle_bind_system_event(void *e, int autoclear) { (void)e; (void)autoclear; }
static void event_gone(void *e) { (void)e; }
void *guest_sym(const char *n) { (void)n; return (void *)event_gone; }
void nvn_dirty_hold(const void *a, size_t n) { (void)a; (void)n; }
void nvn_dirty_unhold(void) {}
int vka_swap_rb(void) { return 0; }
void md_nv12(const vpx_image_t *im, uint8_t *dst, int w, int h) { (void)im; memset(dst, 0, (size_t)w * h * 3 / 2); }
void md_rgba(const vpx_image_t *im, uint8_t *dst, int w, int h) { (void)im; memset(dst, 0, (size_t)w * h * 4); }

// ---- libvpx: picture memory only, no VP8 or VP9 stream is played ----
static _Atomic int images;   // pictures the host holds
vpx_image_t *vpx_img_alloc(vpx_image_t *im, vpx_img_fmt_t fmt, unsigned w, unsigned h, unsigned align) {
    (void)im; (void)align; vpx_image_t *c = calloc(1, sizeof *c); unsigned cw = (w + 1) / 2, ch = (h + 1) / 2;
    c->fmt = fmt; c->d_w = c->w = w; c->d_h = c->h = h; c->img_data = calloc(1, (size_t)w * h + 2 * (size_t)cw * ch);
    c->planes[0] = c->img_data; c->planes[1] = c->planes[0] + (size_t)w * h; c->planes[2] = c->planes[1] + (size_t)cw * ch;
    c->stride[0] = (int)w; c->stride[1] = c->stride[2] = (int)cw; images++; return c;
}
void vpx_img_free(vpx_image_t *im) { if (!im) return; free(im->img_data); free(im); images--; }
vpx_codec_iface_t *vpx_codec_vp8_dx(void) { return NULL; }
vpx_codec_iface_t *vpx_codec_vp9_dx(void) { return NULL; }
vpx_codec_err_t vpx_codec_dec_init_ver(vpx_codec_ctx_t *c, vpx_codec_iface_t *i, const vpx_codec_dec_cfg_t *g, vpx_codec_flags_t f, int v) { (void)c; (void)i; (void)g; (void)f; (void)v; return VPX_CODEC_ERROR; }
vpx_codec_err_t vpx_codec_decode(vpx_codec_ctx_t *c, const uint8_t *d, unsigned n, void *u, long t) { (void)c; (void)d; (void)n; (void)u; (void)t; return VPX_CODEC_ERROR; }
vpx_image_t *vpx_codec_get_frame(vpx_codec_ctx_t *c, vpx_codec_iter_t *it) { (void)c; (void)it; return NULL; }
vpx_codec_err_t vpx_codec_destroy(vpx_codec_ctx_t *c) { (void)c; return VPX_CODEC_OK; }
const char *vpx_codec_error(const vpx_codec_ctx_t *c) { (void)c; return ""; }
const char *vpx_codec_error_detail(const vpx_codec_ctx_t *c) { (void)c; return NULL; }

// ---- MediaCodec: gives pictures by their time, keeps the newest `keep` until the end of the stream: as many as an H.264 stream's own SPS allows, late for AV1 ----
enum { W = 64, H = 64 };
static int late; static uint8_t yuv[W * H * 3 / 2];
struct AMediaFormat { uint8_t csd[700]; size_t n; int32_t w, h; };
struct AMediaCodec { int keep, avc, format_told, ended, end_told, nin, nout; int64_t in[128], out[128]; uint8_t packet[W * H * 2]; };
AMediaFormat *AMediaFormat_new(void) { return calloc(1, sizeof(AMediaFormat)); }
media_status_t AMediaFormat_delete(AMediaFormat *f) { free(f); return AMEDIA_OK; }
void AMediaFormat_setString(AMediaFormat *f, const char *k, const char *v) { (void)f; (void)k; (void)v; }
void AMediaFormat_setInt32(AMediaFormat *f, const char *k, int32_t v) { if (!strcmp(k, "width")) f->w = v; if (!strcmp(k, "height")) f->h = v; }
void AMediaFormat_setBuffer(AMediaFormat *f, const char *k, const void *d, size_t n) { if (!strcmp(k, "csd-0") && n <= sizeof f->csd) { memcpy(f->csd, d, n); f->n = n; } }
bool AMediaFormat_getInt32(AMediaFormat *f, const char *k, int32_t *v) { (void)f; *v = !strcmp(k, "width") ? W : !strcmp(k, "height") ? H : 21; return !strcmp(k, "width") || !strcmp(k, "height") || !strcmp(k, "color-format"); }
bool AMediaFormat_getRect(AMediaFormat *f, const char *k, int32_t *l, int32_t *t, int32_t *r, int32_t *b) { (void)f; (void)k; (void)l; (void)t; (void)r; (void)b; return false; }
AMediaCodec *AMediaCodec_createDecoderByType(const char *mime) { AMediaCodec *c = calloc(1, sizeof *c); c->avc = !strcmp(mime, "video/avc"); return c; }
media_status_t AMediaCodec_configure(AMediaCodec *c, const AMediaFormat *f, void *s, void *cr, uint32_t fl) {
    (void)s; (void)cr; (void)fl; avc_sps_facts sps; c->keep = late;
    if (f->w != W || f->h != H) die("the decoder was given a %dx%d stream", f->w, f->h);
    if (c->avc && (!avc_sps_facts_read(f->csd + 4, f->n - 4, &sps) || !sps.restriction || (int)sps.own_reorder != late)) die("the test's SPS");
    return AMEDIA_OK;
}
media_status_t AMediaCodec_start(AMediaCodec *c) { (void)c; return AMEDIA_OK; }
media_status_t AMediaCodec_stop(AMediaCodec *c) { (void)c; return AMEDIA_OK; }
media_status_t AMediaCodec_delete(AMediaCodec *c) { free(c); return AMEDIA_OK; }
media_status_t AMediaCodec_flush(AMediaCodec *c) { c->nin = c->nout = c->ended = c->end_told = 0; return AMEDIA_OK; }
media_status_t AMediaCodec_getName(AMediaCodec *c, char **n) { (void)c; *n = (char *)"c2.test.decoder"; return AMEDIA_OK; }
void AMediaCodec_releaseName(AMediaCodec *c, char *n) { (void)c; (void)n; }
ssize_t AMediaCodec_dequeueInputBuffer(AMediaCodec *c, int64_t us) { (void)us; return c->ended ? -1 : 0; }
uint8_t *AMediaCodec_getInputBuffer(AMediaCodec *c, size_t i, size_t *n) { (void)i; *n = sizeof c->packet; return c->packet; }
media_status_t AMediaCodec_queueInputBuffer(AMediaCodec *c, size_t i, off_t o, size_t n, uint64_t us, uint32_t flags) {
    (void)i; (void)o; if (flags & AMEDIACODEC_BUFFER_FLAG_END_OF_STREAM) c->ended = 1; else if (n) c->in[c->nin++] = (int64_t)us;
    while (c->nin > (c->ended ? 0 : c->keep)) { int k = 0; for (int j = 1; j < c->nin; j++) if (c->in[j] < c->in[k]) k = j; c->out[c->nout++] = c->in[k]; c->in[k] = c->in[--c->nin]; }
    return AMEDIA_OK;
}
ssize_t AMediaCodec_dequeueOutputBuffer(AMediaCodec *c, AMediaCodecBufferInfo *b, int64_t us) {
    (void)us; memset(b, 0, sizeof *b);
    if (c->nout && !c->format_told) { c->format_told = 1; return AMEDIACODEC_INFO_OUTPUT_FORMAT_CHANGED; }
    if (c->nout) { b->size = sizeof yuv; b->presentationTimeUs = c->out[0]; memmove(c->out, c->out + 1, sizeof *c->out * (size_t)--c->nout); return 0; }
    if (c->ended && !c->end_told) { c->end_told = 1; b->flags = AMEDIACODEC_BUFFER_FLAG_END_OF_STREAM; return 0; }
    return AMEDIACODEC_INFO_TRY_AGAIN_LATER;
}
uint8_t *AMediaCodec_getOutputBuffer(AMediaCodec *c, size_t i, size_t *n) { (void)c; (void)i; *n = sizeof yuv; return yuv; }
media_status_t AMediaCodec_releaseOutputBuffer(AMediaCodec *c, size_t i, bool r) { (void)c; (void)i; (void)r; return AMEDIA_OK; }
AMediaFormat *AMediaCodec_getOutputFormat(AMediaCodec *c) { (void)c; return AMediaFormat_new(); }

// ---- dav1d with frame threads: a picture leaves max_frame_delay packets after its own; a second get in a row takes the next one in flight (dav1d_get_picture's drain) ----
struct Dav1dContext { int n, delay, drain; int64_t ts[32]; };
void dav1d_default_settings(Dav1dSettings *s) { memset(s, 0, sizeof *s); }
const char *dav1d_version(void) { return "test"; }
int dav1d_open(Dav1dContext **c, const Dav1dSettings *s) { *c = calloc(1, sizeof **c); (*c)->delay = s->max_frame_delay; return 0; }
void dav1d_close(Dav1dContext **c) { free(*c); *c = NULL; }
void dav1d_flush(Dav1dContext *c) { c->n = c->drain = 0; }
uint8_t *dav1d_data_create(Dav1dData *d, size_t n) { memset(d, 0, sizeof *d); d->sz = n; return (uint8_t *)(d->data = malloc(n)); }
void dav1d_data_unref(Dav1dData *d) { free((void *)d->data); memset(d, 0, sizeof *d); }
int dav1d_send_data(Dav1dContext *c, Dav1dData *d) {
    c->drain = 0; if (c->n > c->delay) return DAV1D_ERR(EAGAIN);
    c->ts[c->n++] = d->m.timestamp; dav1d_data_unref(d); return 0;
}
int dav1d_get_picture(Dav1dContext *c, Dav1dPicture *p) {
    int drain = c->drain; c->drain = 1; if (!c->n || (c->n <= c->delay && !drain)) return DAV1D_ERR(EAGAIN);
    static Dav1dSequenceHeader seq; seq.mtrx = DAV1D_MC_BT709;
    p->seq_hdr = &seq; p->p.w = W; p->p.h = H; p->p.bpc = 8; p->p.layout = DAV1D_PIXEL_LAYOUT_I420; p->m.timestamp = c->ts[0];
    p->data[0] = p->data[1] = p->data[2] = yuv; p->stride[0] = W; p->stride[1] = W / 2;
    memmove(c->ts, c->ts + 1, sizeof *c->ts * (size_t)--c->n); return 0;
}
void dav1d_picture_unref(Dav1dPicture *p) { memset(p, 0, sizeof *p); }

// ---- the game ----
#define TICK 33333000ll   // ns from one picture to the next
static int h264, ahead, most; static _Alignas(16) uint8_t dec[0x400], key[256]; static size_t nkey;   // key: the parameter sets or the sequence header, sent with the first packet
#define SDK(call) (h264 ? h_cv_h264##call : h_cv_av1##call)
static void rest(void) {   // until the decode thread has done all it can do now
    cv_dec *d = cv_of(dec);
    for (;;) { pthread_mutex_lock(&d->mu); int done = !d->th_ok || parked; if (d->nheld > most) most = d->nheld; pthread_mutex_unlock(&d->mu); if (done) return; usleep(200); }
}
static int shown_at(int i, int n) { static const int b[] = {0, 4, 2, 1, 3}; return !h264 || !i || i > (n - 1) / 4 * 4 ? i : (i - 1) / 4 * 4 + b[(i - 1) % 4 + 1]; }   // packet i's picture: H.264 sends a P and then the B pictures shown before it
static Result submit(int i, int n) {   // packet i of n, then the empty packet that ends the stream
    uint8_t p[512]; size_t k = 0; uint64_t id;
    if (i == n) return SDK(submit)(&id, dec, NULL, 0, 0, true);
    if (!i) { memcpy(p, key, nkey); k = nkey; }
    static const uint8_t slice[] = {0, 0, 0, 1, 0x65, 0xb8, 0xa5}, frame[] = {0x32, 1, 0x10};   // an H.264 slice; an AV1 frame OBU
    if (h264) { memcpy(p + k, slice, sizeof slice); if (i) p[k + 4] = 0x41; k += sizeof slice; } else { memcpy(p + k, frame, sizeof frame); k += sizeof frame; }
    return SDK(submit)(&id, dec, p, k, shown_at(i, n) * TICK, false);
}
static int pictures, disorder, end_at, extra; static int64_t last;   // end_at: the picture that carried the end of the stream, 0 none, -1 a buffer with no picture; extra: buffers filled after it
static int take(void) {   // the oldest buffer, once a picture is in it: shown and given back
    static int have; static uint32_t i; static cv_sync s; uint16_t w, h, cw, ch; int64_t ts; bool eos;
    if (!have && SDK(acq)(&i, &s, dec)) return 0;
    have = 1; if (!h_gs_trywait(&s) || SDK(props)(&w, &h, &cw, &ch, &ts, &eos, dec, i)) return 0;
    if (end_at) extra++; else if (w) { pictures++; if (ts <= last) disorder++; last = ts; }
    if (eos && !end_at) end_at = w ? (int)(ts / TICK) + 1 : -1;
    have = 0; SDK(rel)(dec, i, s); rest(); return 1;
}
static void play(int n, int stop_after) {   // n pictures; stop_after: the player stops when it has shown that many (0: never)
    pictures = disorder = end_at = extra = most = 0; last = -1;
    for (int sent = 0, got = 1; got || sent <= n;) {
        while (sent <= n && !submit(sent, n)) { sent++; rest(); if (!ahead) break; }   // ahead: as many packets as the decoder takes before each picture
        for (got = 0; take();) { got++; if (stop_after && pictures == stop_after) return; if (ahead) break; }
    }
    char end[32]; snprintf(end, sizeof end, end_at < 0 ? "a buffer of its own" : end_at ? "picture %d" : "none", end_at);
    printf("%d of %d pictures, %d out of order, end of stream on %s, %d after it; most waiting %d\n", pictures, n, disorder, end, extra, most);
}
int main(int c, char **a) {   // codec, pace, late, key packet in hex, pictures[, stop]
    (void)c; h264 = !strcmp(a[1], "h264"); ahead = !strcmp(a[2], "ahead"); late = atoi(a[3]); int n = atoi(a[5]);
    for (const char *p = a[4]; *p; p += 2) { unsigned v; sscanf(p, "%2x", &v); key[nkey++] = (uint8_t)v; }
    static _Alignas(16) uint8_t pool[4][0x20]; cv_pref pref = h_cv_pref(W, H, 3, 0); uint32_t i; cv_sync s;
    if (h264 ? h_cv_h264init2(dec, 0x10000, W, H, 1, 1, 3) : h_cv_av1init2(dec, 0x10000, W, H, 1, 1, 3)) return 2;
    for (i = 0; i < 4; i++) if (h_cv_pool(pool[i], NULL, 0, &pref, 1, 0) || SDK(reg)(dec, i, pool[i], 0)) return 2;
    if (SDK(start)(dec)) return 2;
    for (int k = 0; k < 4; k++) { if (SDK(acq)(&i, &s, dec)) return 2; SDK(rel)(dec, i, s); }   // the four buffers go to the decoder to be filled
    if (c > 6) { play(n, atoi(a[6])); SDK(stop)(dec); SDK(flush)(dec); printf("stopped: %d waiting\n", cv_of(dec)->nheld); while (take()); }   // the buffers filled before are given back, and the stream is played again from its start
    play(n, 0);
    SDK(fin)(dec); for (i = 0; i < 4; i++) h_cv_poolfin(pool[i]);
    if (images) printf("%d pictures never freed\n", images);
    return 0;
}
'''


def bits(*fields):
    """fields as a bit string: (value, bits), or a bare value as Exp-Golomb"""
    return ''.join(format(f[0], f'0{f[1]}b') if isinstance(f, tuple) else '0' * ((f + 1).bit_length() - 1) + format(f + 1, 'b') for f in fields)


def to_bytes(s):
    s += '1'
    return int(s.ljust(-(-len(s) // 8) * 8, '0'), 2).to_bytes(-(-len(s) // 8), 'big')


def h264_key(reorder):
    """SPS and PPS of a 64x64 Main stream that lets its decoder keep `reorder` pictures back (bitstream_restriction, H.264 E.1.1)"""
    vui = [(0, 5), (0, 3), (1, 1), (1, 1), 2, 1, 16, 16, reorder, 16]
    sps = bits((77, 8), (0, 8), (51, 8), 0, 0, 0, 4, 4, (0, 1), 3, 3, (1, 1), (1, 1), (0, 1), (1, 1), *vui)
    pps = bits(0, 0, (0, 1), (0, 1), 0, 0, 0, (0, 1), (0, 2), 0, 0, 0, (0, 3))
    return b''.join(b'\0\0\0\1' + head + re.sub(rb'\0\0(?=[\0-\3])', b'\0\0\3', to_bytes(nal)) for head, nal in ((b'\x67', sps), (b'\x68', pps)))


def av1_key():
    """The sequence header OBU of a 64x64 8-bit stream (AV1 5.5)"""
    head = bits((0, 3), (0, 1), (0, 1), (0, 1), (0, 1), (0, 5), (0, 12), (4, 5), (5, 4), (5, 4), (63, 6), (63, 6), (0, 1), (0, 3), (0, 4), (0, 1), (1, 1), (1, 1), (0, 3), (0, 1), (0, 1), (0, 1), (0, 1), (0, 2), (0, 1), (0, 1))
    b = to_bytes(head)
    return bytes([0x0a, len(b)]) + b


@unittest.skipUnless(shutil.which('cc'), 'needs a C compiler')
class CodecLastPictures(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.build = tempfile.TemporaryDirectory()
        cls.addClassCleanup(cls.build.cleanup)
        b = Path(cls.build.name)
        (b / 'driver.c').write_text(DRIVER, encoding='utf-8')
        flags = ['-D_GNU_SOURCE', '-D__ANDROID__=1', '-D_ASM_X86_SIGCONTEXT_H']
        if sys.platform == 'darwin':
            (b / 'ucontext.h').write_text('#include <signal.h>\n')   # plat.h names it for declarations nothing here uses
            flags.append('-D_DARWIN_C_SOURCE')
        inc = [b, HOST / 'tests/stub_media', HOST / 'tests/stub_aaudio', HOST, REPO / 'third_party/libvpx', REPO / 'third_party/dav1d/include']
        r = subprocess.run(['cc', '-std=gnu11', '-O1', '-g', '-w', '-pthread', '-fsanitize=address,undefined', '-fno-sanitize-recover=all', *flags, '-D__aarch64__=1',
                            *(f'-I{d}' for d in inc), '-o', str(b / 'driver'), str(b / 'driver.c'), str(HOST / 'hle_movie_av1.c'), str(HOST / 'plat/movie_avc_android.c'), '-lm'],
                           capture_output=True, text=True)
        assert r.returncode == 0, r.stderr[-4000:]
        cls.exe = b / 'driver'

    def play(self, codec, pace, late, n=41, stop=None, thread=True):
        """what the game saw of a stream of n pictures whose decoder keeps `late` of them until the end: the driver's lines"""
        env = {'ASAN_OPTIONS': 'detect_leaks=0', 'DM_CODEC_THREAD': '1' if thread else '0', **({'DM_AV1_DAV1D': 'fp', 'DM_DAV1D_FRAME_DELAY': str(late)} if codec == 'av1-fp' else {})}
        key = h264_key(late) if codec == 'h264' else av1_key()
        r = subprocess.run([str(self.exe), codec, pace, str(late), key.hex(), str(n), *([str(stop)] if stop else [])], capture_output=True, text=True, env=env, timeout=120)
        self.assertEqual(r.returncode, 0, r.stderr[-4000:])
        return r.stdout.splitlines(), r.stderr

    def whole(self, *args, n=41, **kw):
        lines, log = self.play(*args, n=n, **kw)
        seen, waiting = lines[-1].split('; most waiting ')
        self.assertEqual(seen, f'{n} of {n} pictures, 0 out of order, end of stream on picture {n}, 0 after it')
        self.assertNotIn('[RED]', log)
        return lines, int(waiting)

    def test_a_game_that_keeps_up(self):
        for codec, late in (('h264', 2), ('h264', 4), ('av1', 4), ('av1', 8), ('av1-fp', 5)):
            with self.subTest(codec=codec, late=late):
                self.whole(codec, 'even', late)

    def test_a_game_that_sends_ahead(self):
        for codec, late in (('h264', 2), ('h264', 4), ('h264', 16), ('av1', 4), ('av1', 8), ('av1-fp', 5), ('av1-fp', 8)):
            with self.subTest(codec=codec, late=late):
                _, waiting = self.whole(codec, 'ahead', late)
                if codec != 'av1-fp':
                    self.assertLessEqual(waiting, WAITING + late, 'only what the decoder kept comes on top')

    def test_on_the_submitting_thread(self):   # DM_CODEC_THREAD=0
        for codec, late in (('h264', 4), ('av1', 4), ('av1-fp', 5)):
            with self.subTest(codec=codec, late=late):
                self.whole(codec, 'ahead', late, thread=False)

    def test_stopped_among_the_last_pictures(self):
        for codec, late in (('h264', 4), ('av1', 8), ('av1-fp', 5)):
            with self.subTest(codec=codec, late=late):
                lines, _ = self.whole(codec, 'ahead', late, stop=34)
                self.assertEqual(lines[0], 'stopped: 0 waiting')


if __name__ == '__main__':
    unittest.main()
