// CopyCommands copies a recording record by record (hle_nvn.c cmd_copy_list), and the game may record over the source's memory as soon as the copy is made, as NVN
// allows. Records that carry their own copy of an object point at it inside the record: BindProgram's program (nvn_progsnap.h), the textures of SetRenderTargets, the
// texture copies and clears and DLSS (hle_nvn.c tex_snap). A byte-for-byte copy kept pointing into the source, and the replay, up to a frame behind, read whatever the
// game had recorded there since ("a draw names program memory that holds no program", GitHub issue #3304). This test lays records out as hle_nvn.c does, copies them
// as cmd_copy_list does (nvn_capture.c cap_rec_moved), fills the source as the game's next recording would, and checks what the replay reads from the copies
#include <stdio.h>
#include "../../gfx/nvn/nvn_capture.c"
#include "../../gfx/nvn/nvn_progsnap.h"

static int fails;
#define CHECK(c, ...) do { if (!(c)) { fails++; printf("FAIL %s:%d: ", __FILE__, __LINE__); printf(__VA_ARGS__); printf("\n"); } } while (0)
#define SNAP_OFF(T) ((sizeof(T) + 7) & ~(size_t)7)   // hle_nvn.c: a record's copies start after its fields
#define TEX_MAGIC MAGIC('T', 'E', 'X', 0)

static uint8_t *put_rec(uint8_t *p, uint32_t op, size_t payload) {   // hle_nvn.c rec(): header, then the payload, zeroed
    uint32_t sz = (uint32_t)((8 + payload + 7) & ~(size_t)7); op_hdr h = {op, sz}; memcpy(p, &h, sizeof h); memset(p + 8, 0, sz - 8); return p + 8;
}
static const tex_t *snap_tex(void *rec, size_t off, int k, const tex_t *t) {   // hle_nvn.c tex_snap: a valid texture is copied into the record, an invalid one kept by address
    if (!t) return NULL;
    tex_t *s = (tex_t *)((uint8_t *)rec + off) + k; memcpy(s, t, sizeof *s);
    return s->magic == TEX_MAGIC ? s : t;
}
static size_t copy_list(uint8_t *dst, const uint8_t *src, size_t n, int move) {   // cmd_copy_list over one segment: each record copied, its copies moved with it
    size_t o = 0;
    while (o < n) { op_hdr h; memcpy(&h, src + o, sizeof h); memcpy(dst + o, src + o, h.size); if (move) cap_rec_moved(h.op, dst + o + 8, src + o + 8, h.size); o += h.size; }
    return o;
}
static const uint8_t *in(const void *p, const uint8_t *buf, size_t n) { return (const uint8_t *)p >= buf && (const uint8_t *)p < buf + n ? buf : NULL; }

int main(void) {
    static uint64_t src_[512], dst_[512], old_[512]; uint8_t *src = (uint8_t *)src_, *dst = (uint8_t *)dst_, *old = (uint8_t *)old_;
    prog_t game = {.magic = PROG_MAGIC, .nstage = 2, .serial = 7};
    tex_t t1, t2, t3, bad; memset(&t1, 0, sizeof t1); t1.magic = TEX_MAGIC; t1.serial = 101; t2 = t1; t2.serial = 102; t3 = t1; t3.serial = 103;
    memset(&bad, 0, sizeof bad); bad.magic = 0x12345678; bad.serial = 999;   // finalized at record time: kept by address, read again at submit
    uint8_t key[6][8] = {{0}}; key[0][0] = 0x44;

    // the recording: BindProgram, SetRenderTargets (two colors and an invalid depth), a buffer-to-texture copy whose buffer address lies in the source, a texture clear
    // and DLSS with one texture
    uint8_t *p = src, *r;
    r = put_rec(p, OP_BIND_PROGRAM, SNAP_OFF(p_bind_program) + sizeof(prog_snap_t));
    p_bind_program *bp = (p_bind_program *)r; bp->prog = nvn_prog_snap((prog_snap_t *)(r + SNAP_OFF(p_bind_program)), &game, (const uint8_t (*)[8])key, 1); bp->stages = 0x1f;
    p += ((op_hdr *)p)->size;
    r = put_rec(p, OP_SET_RT, SNAP_OFF(p_set_rt) + 3 * sizeof(tex_t));
    p_set_rt *rt = (p_set_rt *)r; rt->n = 2; rt->color[0] = snap_tex(r, SNAP_OFF(p_set_rt), 0, &t1); rt->color[1] = snap_tex(r, SNAP_OFF(p_set_rt), 1, &t2); rt->depth = snap_tex(r, SNAP_OFF(p_set_rt), 2, &bad);
    p += ((op_hdr *)p)->size;
    r = put_rec(p, OP_COPY_B2T, SNAP_OFF(p_copy_b2t) + sizeof(tex_t));
    p_copy_b2t *cb = (p_copy_b2t *)r; cb->src = (uint64_t)(uintptr_t)(src + 16); cb->tex = snap_tex(r, SNAP_OFF(p_copy_b2t), 0, &t3);
    p += ((op_hdr *)p)->size;
    r = put_rec(p, OP_CLEAR_TEX, SNAP_OFF(p_clear_tex) + sizeof(tex_t));
    ((p_clear_tex *)r)->tex = snap_tex(r, SNAP_OFF(p_clear_tex), 0, &t1);
    p += ((op_hdr *)p)->size;
    r = put_rec(p, OP_DLSS, SNAP_OFF(p_dlss) + DLSS_TEXTURES * sizeof(tex_t));
    for (int k = 0; k < DLSS_TEXTURES; k++) ((p_dlss *)r)->tex[k] = snap_tex(r, SNAP_OFF(p_dlss), k, k == 1 ? &t2 : NULL);
    p += ((op_hdr *)p)->size;
    size_t n = (size_t)(p - src);
    CHECK(n <= sizeof src_, "the recording fits: %zu bytes", n);

    // CopyCommands, then the game records over the source
    CHECK(copy_list(dst, src, n, 1) == n, "copied whole");
    copy_list(old, src, n, 0);   // as before: the bytes only
    memset(src, 0xcd, n);

    // what the replay reads from the copy: the program and textures as they were bound
    const p_bind_program *cbp = (const p_bind_program *)(dst + 8);
    CHECK(in(cbp->prog, dst, n), "the program names the copy's own: %p", (const void *)cbp->prog);
    CHECK(nvn_prog_is_program(cbp->prog) && cbp->prog->serial == 7 && cbp->prog->nstage == 2, "the replay reads the program bound (magic %08x)", cbp->prog->magic);
    uint8_t k0[8]; CHECK(nvn_prog_snap_key(cbp->prog, 0, k0) && k0[0] == 0x44, "and its stage keys");
    size_t o = ((const op_hdr *)dst)->size;
    const p_set_rt *crt = (const p_set_rt *)(dst + o + 8);
    CHECK(in(crt->color[0], dst, n) && crt->color[0]->magic == TEX_MAGIC && crt->color[0]->serial == 101, "color 0");
    CHECK(in(crt->color[1], dst, n) && crt->color[1]->serial == 102, "color 1");
    CHECK(crt->depth == &bad, "an invalid texture stays the game's object, read again at submit");
    o += ((const op_hdr *)(dst + o))->size;
    const p_copy_b2t *ccb = (const p_copy_b2t *)(dst + o + 8);
    CHECK(in(ccb->tex, dst, n) && ccb->tex->serial == 103, "the copy's texture");
    CHECK(ccb->src == (uint64_t)(uintptr_t)(src + 16), "a buffer address is an address, kept even where it falls in the source");
    o += ((const op_hdr *)(dst + o))->size;
    const p_clear_tex *cct = (const p_clear_tex *)(dst + o + 8);
    CHECK(in(cct->tex, dst, n) && cct->tex->serial == 101, "the clear's texture");
    o += ((const op_hdr *)(dst + o))->size;
    const p_dlss *cd = (const p_dlss *)(dst + o + 8);
    CHECK(!cd->tex[0] && in(cd->tex[1], dst, n) && cd->tex[1]->serial == 102, "DLSS: a texture moved, a NULL kept");

    // the copy as it was made before: everything it carries is read from the source, which now holds the game's next records (the issue's nonsense magics)
    const p_bind_program *obp = (const p_bind_program *)(old + 8);
    CHECK(in(obp->prog, src, n) && !nvn_prog_is_program(obp->prog), "before: the program read from the reused source (magic %08x)", obp->prog->magic);
    const p_set_rt *ort = (const p_set_rt *)(old + ((const op_hdr *)old)->size + 8);
    CHECK(ort->color[0]->magic != TEX_MAGIC, "before: the texture read from the reused source");

    if (fails) { printf("t_nvn_copycmd: %d failures\n", fails); return 1; }
    printf("t_nvn_copycmd: ok\n");
    return 0;
}
