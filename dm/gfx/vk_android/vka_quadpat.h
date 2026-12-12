// A quad list's index pattern, as the replay draws one on Vulkan (vka_draw.c's expand path, vka_dev.c's vka_quad_ib): no Vulkan topology is a quad, so each quad
// becomes two triangles, its vertices 4q..4q+3 in the order 0,1,2, 0,2,3. Free of Vulkan so the Mac's / Linux host's unit test (dm/host/tests/t_android_quadpat.c)
// checks it.
#ifndef VKA_QUADPAT_H
#define VKA_QUADPAT_H
#include <stdint.h>

enum { VKA_QUADPAT_PER_QUAD = 6 };   // indices a quad

// o[0 .. 6*nquads): the pattern's indices for nquads quads, each quad's local vertices 0..3 (the draw's first vertex is the vertex offset, not in here)
static inline void vka_quadpat(uint32_t *o, uint32_t nquads) {
    static const uint8_t t[6] = {0, 1, 2, 0, 2, 3};
    for (uint32_t q = 0; q < nquads; q++)
        for (int j = 0; j < 6; j++) o[6 * q + j] = 4 * q + t[j];
}

#endif
