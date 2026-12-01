// Linux AAC software decoder via libavcodec. Implements the maac_* interface from dm/host/android/aac_android.h.
// Models on dm/host/android/aac_android.c; ch_map / FIFO logic are taken verbatim.
// avcodec's native AAC decoder handles LC, HE-AAC (SBR), and HE-AACv2 (PS); fdk_aac is used when compiled in.
#include "dm.h"
#include "android/aac_android.h"
#include "android/av_android.h"
#include <libavcodec/avcodec.h>
#include <libavutil/avutil.h>
#include <libavutil/opt.h>
#include <stdlib.h>
#include <string.h>
#include <stdint.h>

struct maac {
    AVCodecContext *ctx;
    AVPacket *pkt;
    AVFrame *frame;
    int ch, rate, och;      /* requested ch, track rate, decoder output ch */
    int16_t *fifo; size_t fn, fcap;
    int red;
};

maac *maac_new(int *rate, int *ch, const uint8_t *asc, int asc_n) {
    static const int rates[] = {96000,88200,64000,48000,44100,32000,24000,22050,16000,12000,11025,8000,7350};
    uint8_t asc_buf[64]; int an = 0;
    if (asc && asc_n > 0 && asc_n <= (int)sizeof asc_buf) {
        memcpy(asc_buf, asc, (size_t)asc_n); an = asc_n;
    }
    if (an >= 2) {
        int fi = (asc_buf[0] & 7) << 1 | asc_buf[1] >> 7, cc = asc_buf[1] >> 3 & 15;
        if (fi < 13 && *rate <= 0) *rate = rates[fi];
        if (cc && cc < 8 && *ch <= 0) *ch = cc == 7 ? 8 : cc;
    }
    if (*rate <= 0) *rate = 48000;
    if (*ch <= 0) *ch = 2;
    if (!an) {
        int fi = 3; for (int i = 0; i < 13; i++) if (rates[i] == *rate) fi = i;
        asc_buf[0] = (uint8_t)(2 << 3 | fi >> 1); asc_buf[1] = (uint8_t)((fi & 1) << 7 | (*ch & 15) << 3); an = 2;
    }

    const AVCodec *codec = avcodec_find_decoder(AV_CODEC_ID_AAC);
    if (!codec) { LOG("[RED] movie: libavcodec has no AAC decoder, outputting silence"); return NULL; }

    AVCodecContext *ctx = avcodec_alloc_context3(codec);
    if (!ctx) return NULL;

    ctx->extradata = av_malloc((size_t)an + AV_INPUT_BUFFER_PADDING_SIZE);
    if (!ctx->extradata) { avcodec_free_context(&ctx); return NULL; }
    memcpy(ctx->extradata, asc_buf, (size_t)an);
    memset(ctx->extradata + an, 0, AV_INPUT_BUFFER_PADDING_SIZE);
    ctx->extradata_size = an;

    if (avcodec_open2(ctx, codec, NULL) < 0) {
        LOG("[RED] movie: libavcodec refuses the AAC configuration (%d channels %d Hz), outputting silence", *ch, *rate);
        avcodec_free_context(&ctx); return NULL;
    }

    maac *m = calloc(1, sizeof *m); if (!m) { avcodec_free_context(&ctx); return NULL; }
    m->ctx = ctx;
    m->pkt = av_packet_alloc();
    m->frame = av_frame_alloc();
    if (!m->pkt || !m->frame) { maac_free(m); return NULL; }
    m->ch = m->och = *ch; m->rate = *rate;
    LOG("[movie] AAC: libavcodec (%s), %d channels %d Hz, AudioSpecificConfig %d bytes (object type %d)",
        codec->long_name ? codec->long_name : codec->name, *ch, *rate, an, asc_buf[0] >> 3);
    return m;
}

void maac_free(maac *m) {
    if (!m) return;
    av_packet_free(&m->pkt);
    av_frame_free(&m->frame);
    avcodec_free_context(&m->ctx);
    free(m->fifo); free(m);
}

static void keep(maac *m, AVFrame *f) {
    int och = f->ch_layout.nb_channels;
    if (och <= 0 || och > RS_MAXCH) return;
    if (och != m->och) {
        if (!m->red++) LOG("[movie] AAC: the decoder outputs %d channels for a %d-channel track: mapped", och, m->ch);
        m->och = och;
    }
    int nb = f->nb_samples;
    size_t need = m->fn + (size_t)nb * (size_t)(och > m->ch ? och : m->ch);
    if (need > m->fcap) {
        int16_t *nf = realloc(m->fifo, need * sizeof *nf); if (!nf) return;
        m->fifo = nf; m->fcap = need;
    }
    int16_t *o = m->fifo + m->fn;
    if (f->format == AV_SAMPLE_FMT_FLTP) {
        for (int i = 0; i < nb; i++)
            for (int c = 0; c < och; c++) {
                float v = ((const float *)f->data[c])[i] * 32767.f;
                o[i * och + c] = (int16_t)(v > 32767.f ? 32767 : v < -32768.f ? -32768 : (int16_t)v);
            }
    } else if (f->format == AV_SAMPLE_FMT_S16) {
        memcpy(o, f->data[0], (size_t)nb * (size_t)och * sizeof(int16_t));
    } else {
        memset(o, 0, (size_t)nb * (size_t)och * sizeof(int16_t));
    }
    if (och != m->ch) ch_map(o, och, o, m->ch, (size_t)nb);
    m->fn += (size_t)nb * (size_t)m->ch;
}

int maac_decode(maac *m, const uint8_t *p, int n, int64_t pts_us, int16_t *out, int max_vals) {
    if (n > 0) {
        av_packet_unref(m->pkt);
        m->pkt->data = (uint8_t *)(uintptr_t)p;
        m->pkt->size = n;
        m->pkt->pts = pts_us;
        int r = avcodec_send_packet(m->ctx, m->pkt);
        if (r < 0 && r != AVERROR(EAGAIN) && !m->red++)
            LOG("[RED] movie: libavcodec AAC send_packet: %d", r);
    }
    for (;;) {
        int r = avcodec_receive_frame(m->ctx, m->frame);
        if (r == AVERROR(EAGAIN) || r == AVERROR_EOF) break;
        if (r < 0) { if (!m->red++) LOG("[RED] movie: libavcodec AAC receive_frame: %d", r); break; }
        keep(m, m->frame);
        av_frame_unref(m->frame);
    }
    size_t v = m->fn < (size_t)max_vals ? m->fn : (size_t)max_vals;
    v -= v % (size_t)m->ch;
    if (!v) return 0;
    memcpy(out, m->fifo, v * sizeof *out);
    m->fn -= v; if (m->fn) memmove(m->fifo, m->fifo + v, m->fn * sizeof *m->fifo);
    return (int)v;
}
