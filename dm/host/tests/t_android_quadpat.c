// The index pattern of a quad list drawn as triangles (dm/gfx/vk_android/vka_quadpat.h): six indices a quad, its four vertices in the order 0,1,2, 0,2,3, each
// quad's own vertices 4q..4q+3 and nothing else, so the draw's first vertex can ride in vkaCmdDrawIndexed's vertex offset instead of the expansion being written
// into scratch every frame (Mario Golf: Super Rush's course load held 1.1 GB of one frame's staging in that expansion)
#include <stdio.h>
#include "../../gfx/vk_android/vka_quadpat.h"

static int fails;
#define CHECK(c, ...) do { if (!(c)) { fails++; printf("FAIL %s:%d: ", __FILE__, __LINE__); printf(__VA_ARGS__); printf("\n"); } } while (0)

int main(void) {
    enum { N = 9 };
    uint32_t o[N * VKA_QUADPAT_PER_QUAD];
    vka_quadpat(o, N);
    for (uint32_t q = 0; q < N; q++) {
        static const uint32_t want[6] = {0, 1, 2, 0, 2, 3};
        for (int j = 0; j < 6; j++)
            CHECK(o[6 * q + j] == 4 * q + want[j], "quad %u index %d is %u, want %u", q, j, o[6 * q + j], 4 * q + want[j]);
    }
    // every index is one of the quads' own four vertices: nothing reaches a neighbour's, and the last quad's last vertex is 4N-1
    for (int i = 0; i < N * VKA_QUADPAT_PER_QUAD; i++) CHECK(o[i] < 4 * N, "index %d is %u, past the %d vertices the %d quads have", i, o[i], 4 * N, N);
    CHECK(o[N * VKA_QUADPAT_PER_QUAD - 1] == 4 * N - 1, "the last index is not the last vertex");
    // the two triangles of a quad share its diagonal (vertices 0 and 2), so the quad keeps its winding and its shape
    for (uint32_t q = 0; q < N; q++) {
        CHECK(o[6 * q] == o[6 * q + 3] && o[6 * q + 2] == o[6 * q + 4], "quad %u's two triangles do not share the diagonal", q);
        CHECK(o[6 * q + 1] != o[6 * q + 2] && o[6 * q + 4] != o[6 * q + 5], "quad %u's triangles have a repeated vertex off the diagonal", q);
    }
    // the same pattern is what the old expansion wrote for a list whose first vertex is 0: 6 indices a quad, in draw order
    uint32_t expanded[N * VKA_QUADPAT_PER_QUAD];
    for (uint32_t q = 0; q < N; q++) { static const uint8_t t[6] = {0, 1, 2, 0, 2, 3}; for (int j = 0; j < 6; j++) expanded[6 * q + j] = 4 * q + t[j]; }
    for (int i = 0; i < N * VKA_QUADPAT_PER_QUAD; i++) CHECK(o[i] == expanded[i], "index %d differs from the expansion's", i);
    // no quads: nothing written, which is what the draw path asks of an empty list
    uint32_t one[VKA_QUADPAT_PER_QUAD] = {7, 7, 7, 7, 7, 7};
    vka_quadpat(one, 0);
    for (int j = 0; j < VKA_QUADPAT_PER_QUAD; j++) CHECK(one[j] == 7, "a zero-quad pattern wrote at %d", j);
    printf("%s: %s\n", __FILE__, fails ? "FAILED" : "ok");
    return fails != 0;
}
