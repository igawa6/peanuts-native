// Where a texel's stencil byte is in the storage of a compressible D24S8 texture, from the texture's start (read by stencil_plane.comp and by engine/host/tests/t_android_stencil.c:
// GLSL and C). The storage is block linear; each 256 bytes of it hold 8x8 texels with the stencil apart from the depth: 64 stencil bytes, then 192 depth bytes.
// The stencil bytes are taken as four blocks of 4x4 texels, each in rows. gobsX: the GOBs in a row of blocks, tileH: log2 of a block's GOBs in height
uint vka_stencil_plane_at(uint x, uint y, uint gobsX, uint tileH) {
    uint gobY = y >> 3, gob = (((gobY >> tileH) * gobsX + (x >> 4)) << tileH) + (gobY & ((1u << tileH) - 1u));
    return gob * 512u + ((x & 8u) << 5) + ((y & 4u) << 3) + ((x & 4u) << 2) + ((y & 3u) << 2) + (x & 3u);
}
