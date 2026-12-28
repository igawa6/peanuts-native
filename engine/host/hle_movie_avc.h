// H.264 (AVC) decoding for the movie decoder (hle_movie.c), on Apple's VideoToolbox; see hle_movie_avc.c
#pragma once
#include <stdint.h>
#include <stddef.h>

typedef struct mavc mavc;
mavc *mavc_new(void);
void mavc_free(mavc *a);
void mavc_param_sets(mavc *a, const uint8_t *p, size_t n);   // SPS / PPS (Configure's csd-0 / csd-1), with or without Annex B start codes
void mavc_avcc(mavc *a, const uint8_t *p, size_t n);         // SPS / PPS from an AVCDecoderConfigurationRecord (the MP4 avcC box)
int mavc_decode(mavc *a, const uint8_t *p, int n, int64_t pts_us);   // one access unit; 0 = decoded (or nothing to decode), -1 = error
// the next picture in presentation order, as NV12 (Y stride w, then interleaved UV at w*h, stride w; a smaller picture is padded with black, a larger one cropped):
// 1 = a picture was written (its time in *pts_us), 0 = none yet; with flush every queued picture comes out (end of stream)
int mavc_take(mavc *a, int flush, uint8_t *nv12, int w, int h, int64_t *pts_us);
int mavc_queued(const mavc *a);
int mavc_end_drain(mavc *a);   // the player stopped sending without an end-of-stream packet: queue one to MediaCodec so its held pictures come out (the internal end-of-stream output is not handed to the player); 1 = a drain is under way or done, 0 = nothing to do
// The guard for mavc_end_drain (hle_movie.c md_pump): no packet queued, no output ready, every input held by the player,
// at least one packet sent, and two quiet pump rounds. A mid-stream pause has a packet or an output before that.
static inline int mavc_end_drain_ready(int npend, int noutq, int all_inputs_held, unsigned long sends, int idle_rounds) {
    return !npend && !noutq && all_inputs_held && sends > 0 && idle_rounds >= 2;
}
void mavc_set_rgba(mavc *a);   // pictures come out as 4-byte RGBA (stride w * 4) instead of NV12: the native texture mode
void mavc_drop(mavc *a);   // a flush / seek: queued pictures are discarded
// the colour space the stream's SPS declares, by the rule of the SDK's decoder (movie_vui.h): 1 with *bt709 (0 BT.601, 1 BT.709, 2 BT.2020) and
// *full set, 0 while no SPS has been read
int mavc_colour(const mavc *a, int *bt709, int *full);
