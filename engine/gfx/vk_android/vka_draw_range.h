// byte ranges consumed by Vulkan draw input, independent of device state.
#pragma once
#include <stdint.h>

// A direct draw starts at index 0 of this binding. For an indirect draw both
// firstIndex and indexCount are GPU inputs: bind every complete mapped index.
static inline uint64_t vkdi_index_span(uint64_t mapped, unsigned width, uint32_t count, int indirect) {
    uint64_t bytes = (uint64_t)count * width;
    return indirect ? mapped & ~(uint64_t)(width - 1) : bytes <= mapped ? bytes : 0;
}

static inline uint64_t vkdi_arg_span(uint32_t n, uint32_t stride, uint32_t record_bytes) {
    return n ? (uint64_t)(n - 1) * stride + record_bytes : 0;
}

// 1: quads as triangles; 2: a closed line strip. Reject a result that cannot
// be expressed by vkCmdDrawIndexed before allocating or writing its indices.
static inline uint32_t vkdi_expanded_count(int expand, uint32_t count) {
    uint64_t n = expand == 1 ? (uint64_t)(count / 4) * 6 : (uint64_t)count + 1;
    return count && n <= UINT32_MAX ? (uint32_t)n : 0;
}

// Quad lists drawn as triangles: quad q becomes {4q, 4q+1, 4q+2, 4q, 4q+2, 4q+3} of its indices.
// vkdi_quad_fill writes that pattern for indices first, first + 1, ... (the shared index buffer, vka_draw.c quad_ib).
static inline void vkdi_quad_fill(uint32_t *o, uint32_t first, uint32_t quads) {
    for (uint32_t q = 0; q < quads; q++) { uint32_t v = first + 4 * q; o[0] = v; o[1] = v + 1; o[2] = v + 2; o[3] = v; o[4] = v + 2; o[5] = v + 3; o += 6; }
}
// 1 when a quad list's indices run v, v + 1, v + 2, ... (and do not wrap): the draw is the shared pattern with v as its vertex offset.
static inline int vkdi_quad_run(const uint32_t *src, uint32_t count) {
    if (!count || src[0] > UINT32_MAX - (count - 1)) return 0;
    for (uint32_t i = 1; i < count; i++) if (src[i] != src[0] + i) return 0;
    return 1;
}
