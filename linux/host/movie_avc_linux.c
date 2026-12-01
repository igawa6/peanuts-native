// Linux H.264/AVC software decoder (openh264 v2.4.1, Cisco BSD-2).
// Implements the mavc_* interface from dm/host/hle_movie_avc.h.
// Models on dm/host/plat/movie_avc_android.c; NAL-parsing helpers are verbatim copies.
// CMakeLists.txt sets -I${TP}/openh264/codec/api/wels so codec_api.h resolves directly.
#include "dm.h"
#include "hle_movie_avc.h"
#include "codec_api.h"   /* ISVCDecoder vtable, WelsCreateDecoder, WelsDestroyDecoder */
#include <stdlib.h>
#include <string.h>
#include <arm_neon.h>

#define QMAX 16

struct mavc {
    uint8_t sps[512], pps[512]; int nsps, npps, dirty;
    ISVCDecoder *dec;            /* const ISVCDecoderVtbl**; NULL until first picture */
    int cw, chh, bt709;         /* current picture dimensions; bt709 set from height */
    struct { uint8_t *nv12; int w, h; int64_t pts; } q[QMAX]; int nq;
    uint8_t *au; size_t aucap;  /* Annex B access-unit build buffer */
    int red, rgba, eos_sent;
};

mavc *mavc_new(void) { mavc *a = calloc(1, sizeof *a); if (!a) die("movie: AVC decoder allocation failed"); return a; }
static void close_dec(mavc *a) {
    if (a->dec) { (*a->dec)->Uninitialize(a->dec); WelsDestroyDecoder(a->dec); a->dec = NULL; }
    a->eos_sent = 0;
}
void mavc_drop(mavc *a) {
    for (int i = 0; i < a->nq; i++) free(a->q[i].nv12);
    a->nq = 0; a->eos_sent = 0;
}
void mavc_free(mavc *a) { if (!a) return; mavc_drop(a); close_dec(a); free(a->au); free(a); }
int mavc_queued(const mavc *a) { return a->nq; }
void mavc_set_rgba(mavc *a) { if (a) a->rgba = 1; }

/* ---- NAL parsing: verbatim copy from dm/host/plat/movie_avc_android.c ---- */
static void keep_ps(mavc *a, const uint8_t *nal, size_t n) {
    int t = nal[0] & 31; uint8_t *dst = t == 7 ? a->sps : a->pps; int *dn = t == 7 ? &a->nsps : &a->npps;
    if (n > sizeof a->sps) { if (!a->red++) LOG("[RED] movie: AVC parameter set of %zu bytes, too long", n); return; }
    if ((size_t)*dn == n && !memcmp(dst, nal, n)) return;
    memcpy(dst, nal, n); *dn = (int)n; a->dirty = 1;
}
static size_t next_sc(const uint8_t *p, size_t n, size_t i) { for (; i + 3 <= n; i++) if (!p[i] && !p[i + 1] && p[i + 2] == 1) return i; return n; }
static void each_nal(const uint8_t *p, size_t n, void (*fn)(void *, const uint8_t *, size_t), void *ctx) {
    size_t s = next_sc(p, n, 0);
    if (s < n && s <= 1) {
        while (s < n) {
            size_t b = s + 3, e = next_sc(p, n, b), end = e;
            while (end > b && !p[end - 1]) end--;
            if (end > b) fn(ctx, p + b, end - b);
            s = e;
        }
    } else for (size_t i = 0; i + 4 <= n;) {
        size_t len = (size_t)p[i] << 24 | (size_t)p[i + 1] << 16 | (size_t)p[i + 2] << 8 | p[i + 3]; i += 4;
        if (!len || len > n - i) break;
        fn(ctx, p + i, len); i += len;
    }
}
static void ps_only(void *ctx, const uint8_t *nal, size_t n) { int t = nal[0] & 31; if (t == 7 || t == 8) keep_ps(ctx, nal, n); }
void mavc_param_sets(mavc *a, const uint8_t *p, size_t n) { each_nal(p, n, ps_only, a); }
void mavc_avcc(mavc *a, const uint8_t *p, size_t n) {
    if (n < 7 || p[0] != 1) { if (!a->red++) LOG("[RED] movie: unrecognized avcC record (%zu bytes, version %d)", n, n ? p[0] : -1); return; }
    size_t i = 5;
    for (int set = 0; set < 2 && i < n; set++) {
        int cnt = set ? p[i] : p[i] & 31; i++;
        for (int k = 0; k < cnt && i + 2 <= n; k++) { size_t len = (size_t)p[i] << 8 | p[i + 1]; i += 2; if (len > n - i) return; if (len) keep_ps(a, p + i, len); i += len; }
    }
}
/* -------------------------------------------------------------------------- */

static int open_dec(mavc *a) {
    close_dec(a);
    if (!a->nsps || !a->npps) { if (!a->red++) LOG("[RED] movie: AVC has no SPS / PPS, no pictures"); return 0; }
    if (WelsCreateDecoder(&a->dec) != 0 || !a->dec) {
        if (!a->red++) LOG("[RED] movie: WelsCreateDecoder failed");
        a->dec = NULL; return 0;
    }
    SDecodingParam p = {0};
    p.sVideoProperty.eVideoBsType = VIDEO_BITSTREAM_AVC;
    p.eEcActiveIdc = ERROR_CON_SLICE_COPY;
    p.bParseOnly = false;
    if ((*a->dec)->Initialize(a->dec, &p) != 0) {
        if (!a->red++) LOG("[RED] movie: openh264 Initialize failed");
        WelsDestroyDecoder(a->dec); a->dec = NULL; return 0;
    }
    LOG("[movie] AVC: openh264 decoding, profile %d", a->nsps > 1 ? a->sps[1] : 0);
    a->dirty = 0; return 1;
}

/* Convert one openh264 I420 output frame to a compact NV12 buffer and enqueue it.
   pDst[0]=Y, pDst[1]=U, pDst[2]=V with per-plane strides from info. */
static void keep_picture(mavc *a, unsigned char **pDst, SBufferInfo *info) {
    int W = (info->UsrData.sSystemBuffer.iWidth  + 1) & ~1;
    int H = (info->UsrData.sSystemBuffer.iHeight + 1) & ~1;
    int ystride  = info->UsrData.sSystemBuffer.iStride[0];
    int uvstride = info->UsrData.sSystemBuffer.iStride[1];
    int64_t pts  = (int64_t)info->uiOutYuvTimeStamp;
    if (W <= 0 || H <= 0 || !pDst[0] || !pDst[1] || !pDst[2]) return;
    if (a->cw != W || a->chh != H) {
        LOG("[movie] AVC: picture %d×%d", W, H);
        a->cw = W; a->chh = H; a->bt709 = H >= 720;
    }
    uint8_t *nv12 = malloc((size_t)W * H * 3 / 2);
    if (!nv12) return;
    /* Y plane: copy display-width rows, strip padding */
    for (int r = 0; r < H; r++)
        memcpy(nv12 + (size_t)r * W, pDst[0] + (size_t)r * ystride, (size_t)W);
    /* UV plane: interleave I420 U/V planes → NV12 using NEON vst2 */
    for (int r = 0; r < H / 2; r++) {
        const uint8_t *u = pDst[1] + (size_t)r * uvstride;
        const uint8_t *v = pDst[2] + (size_t)r * uvstride;
        uint8_t *out = nv12 + (size_t)W * H + (size_t)r * W;
        int x = 0, hw = W / 2;
        for (; x + 16 <= hw; x += 16) {
            uint8x16x2_t uv_pair;
            uv_pair.val[0] = vld1q_u8(u + x);
            uv_pair.val[1] = vld1q_u8(v + x);
            vst2q_u8(out + 2 * x, uv_pair);
        }
        for (; x < hw; x++) { out[2 * x] = u[x]; out[2 * x + 1] = v[x]; }
    }
    if (a->nq == QMAX) {
        if (!a->red++) LOG("[RED] movie: AVC picture queue full, dropping oldest");
        free(a->q[0].nv12); memmove(a->q, a->q + 1, --a->nq * sizeof a->q[0]);
    }
    a->q[a->nq].nv12 = nv12; a->q[a->nq].w = W; a->q[a->nq].h = H; a->q[a->nq].pts = pts; a->nq++;
}

/* Build an Annex B access unit in a->au, record IDR and picture flags. */
typedef struct { mavc *a; size_t len; int idr, picture; } au_ctx;
static void au_add(void *ctx, const uint8_t *nal, size_t n) {
    au_ctx *c = ctx; mavc *a = c->a; int t = nal[0] & 31;
    if (t == 7 || t == 8) { keep_ps(a, nal, n); return; }   /* store PS, do not add to AU */
    if (t == 9) return;                                       /* skip AUD */
    if (t == 5) c->idr = 1;
    if (t >= 1 && t <= 5) c->picture = 1;
    if (c->len + 4 + n > a->aucap) { a->aucap = (c->len + 4 + n) * 2; a->au = realloc(a->au, a->aucap); if (!a->au) die("movie: AVC buffer allocation failed"); }
    uint8_t *o = a->au + c->len; o[0] = o[1] = o[2] = 0; o[3] = 1; memcpy(o + 4, nal, n); c->len += 4 + n;
}

int mavc_decode(mavc *a, const uint8_t *p, int n, int64_t pts_us) {
    au_ctx c = {a, 0, 0, 0}; each_nal(p, (size_t)n, au_add, &c);
    if (!c.picture) return 0;
    if (a->eos_sent) { close_dec(a); a->dirty = 1; }   /* new stream after EOS: re-init */
    if ((a->dirty || !a->dec) && !open_dec(a)) return -1;
    /* Prepend stored SPS/PPS as Annex B NALs before every IDR access unit */
    size_t au_len = c.len;
    if (c.idr && a->nsps && a->npps) {
        size_t prefix = 4 + (size_t)a->nsps + 4 + (size_t)a->npps;
        size_t total = prefix + c.len;
        if (total > a->aucap) { a->aucap = total * 2; a->au = realloc(a->au, a->aucap); if (!a->au) die("movie: AVC buffer allocation failed"); }
        memmove(a->au + prefix, a->au, c.len);
        uint8_t *q = a->au;
        q[0] = q[1] = q[2] = 0; q[3] = 1; memcpy(q + 4, a->sps, (size_t)a->nsps); q += 4 + (size_t)a->nsps;
        q[0] = q[1] = q[2] = 0; q[3] = 1; memcpy(q + 4, a->pps, (size_t)a->npps);
        au_len = total;
    }
    SBufferInfo info; memset(&info, 0, sizeof info);
    info.uiInBsTimeStamp = (unsigned long long)(pts_us < 0 ? 0 : pts_us);
    DECODING_STATE st = (*a->dec)->DecodeFrameNoDelay(a->dec, a->au, (int)au_len, info.pDst, &info);
    if (st != dsErrorFree && st != dsFramePending) {
        if (!a->red++) LOG("[RED] movie: openh264 decode error %#x (pts %lld)", (unsigned)st, (long long)pts_us);
    }
    if (info.iBufferStatus == 1) keep_picture(a, info.pDst, &info);
    return (st == dsErrorFree || st == dsFramePending) ? 0 : -1;
}

/* Drain the decoder's DPB on EOS by looping FlushFrame. */
static void flush_dec(mavc *a) {
    if (!a->dec || a->eos_sent) return;
    int eos = 1; (*a->dec)->SetOption(a->dec, DECODER_OPTION_END_OF_STREAM, &eos);
    a->eos_sent = 1;
    while (1) {
        SBufferInfo info; memset(&info, 0, sizeof info);
        (*a->dec)->FlushFrame(a->dec, info.pDst, &info);
        if (info.iBufferStatus != 1) break;
        keep_picture(a, info.pDst, &info);
    }
}

/* Convert one NV12 pixel row to RGBA; limited-range BT.601 (< 720p) or BT.709 (≥ 720p). */
static inline uint8_t clamp_u8(int v) { return v < 0 ? 0 : v > 255 ? 255 : (uint8_t)v; }
static void nv12_row_to_rgba(const uint8_t *y, const uint8_t *uv, uint32_t *out, int w, int bt709) {
    for (int x = 0; x < w; x++) {
        int Y = (y[x] - 16) * 298 + 128, Cb = (int)uv[x & ~1] - 128, Cr = (int)uv[x | 1] - 128, R, G, B;
        if (bt709) { R = (Y + 459*Cr) >> 8; G = (Y - 55*Cb - 136*Cr) >> 8; B = (Y + 541*Cb) >> 8; }
        else       { R = (Y + 409*Cr) >> 8; G = (Y - 100*Cb - 208*Cr) >> 8; B = (Y + 516*Cb) >> 8; }
        /* VK_FORMAT_R8G8B8A8_UNORM on little-endian: R in byte 0, A=0xFF in byte 3 */
        out[x] = (0xFFu << 24) | ((uint32_t)clamp_u8(B) << 16) | ((uint32_t)clamp_u8(G) << 8) | (uint32_t)clamp_u8(R);
    }
}

int mavc_take(mavc *a, int flush, uint8_t *dst, int w, int h, int64_t *pts_us) {
    if (flush && !a->nq) flush_dec(a);
    if (!a->nq) return 0;
    uint8_t *f = a->q[0].nv12; int pw = a->q[0].w, ph = a->q[0].h; if (pts_us) *pts_us = a->q[0].pts;
    memmove(a->q, a->q + 1, --a->nq * sizeof a->q[0]);
    int cw = pw < w ? pw : w, chh = ph < h ? ph : h;
    if (a->rgba) {
        if (cw < w || chh < h) for (size_t i = 0; i < (size_t)w * h; i++) ((uint32_t *)dst)[i] = 0xff000000u;
        for (int r = 0; r < chh; r++)
            nv12_row_to_rgba(f + (size_t)r * pw, f + (size_t)pw * ph + (size_t)(r / 2) * pw, (uint32_t *)dst + (size_t)r * w, cw, a->bt709);
    } else {
        if (cw < w || chh < h) { memset(dst, 16, (size_t)w * h); memset(dst + (size_t)w * h, 128, (size_t)w * h / 2); }
        for (int r = 0; r < chh; r++) memcpy(dst + (size_t)r * w, f + (size_t)r * pw, (size_t)cw);
        size_t uvb = (size_t)((cw + 1) & ~1); if (uvb > (size_t)w) uvb = (size_t)w;
        for (int r = 0; r < (chh + 1) / 2 && r < h / 2; r++) memcpy(dst + (size_t)w * h + (size_t)r * w, f + (size_t)pw * ph + (size_t)r * pw, uvb);
    }
    free(f);
    return 1;
}
