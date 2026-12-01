// Linux stub for AAC movie audio decoding (aac_android.h). No software AAC decoder on Linux yet.
// Games with H.264 cutscenes have silent audio for those cutscenes; gameplay audio is unaffected (nn::audio HLE).
// maac_new returning NULL is the existing "no decoder" path in hle_movie.c.
#include "../../../dm/host/android/aac_android.h"

struct maac { int dummy; };

maac *maac_new(int *rate, int *ch, const uint8_t *asc, int asc_n) { (void)rate; (void)ch; (void)asc; (void)asc_n; return 0; }
void maac_free(maac *m) { (void)m; }
int maac_decode(maac *m, const uint8_t *p, int n, int64_t pts_us, int16_t *out, int max_vals) { (void)m; (void)p; (void)n; (void)pts_us; (void)out; (void)max_vals; return 0; }
