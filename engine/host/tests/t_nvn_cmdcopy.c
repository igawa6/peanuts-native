// Regression test for inline texture-snapshot relocation when CopyCommands copies records (engine/gfx/nvn/nvn_cmdcopy.h; nvn_cmdmem.c cmd_copy_list).
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include "../../gfx/nvn/nvn_cmdcopy.h"

static int fails;
#define CHECK(c, ...) do { if (!(c)) { fails++; printf("FAIL %s:%d: ", __FILE__, __LINE__); printf(__VA_ARGS__); printf("\n"); } } while (0)

int main(void) {
    // OP_SET_RT: inline color and depth snapshots relocated, external pointer and NULL preserved, source wiped
    {
        size_t pay = NVN_SNAP_OFF(p_set_rt) + 3 * sizeof(tex_t);
        uint8_t *s = calloc(1, pay), *d = calloc(1, pay);
        tex_t ext = {.magic = MAGIC('T', 'E', 'X', 0), .serial = 999};
        p_set_rt *rs = (p_set_rt *)s;
        rs->n = 2;
        tex_t *ts = (tex_t *)(s + NVN_SNAP_OFF(p_set_rt));
        ts[0].magic = MAGIC('T', 'E', 'X', 0); ts[0].serial = 11;
        ts[2].magic = MAGIC('T', 'E', 'X', 0); ts[2].serial = 33;
        rs->color[0] = &ts[0];
        rs->color[1] = &ext;
        rs->depth = &ts[2];
        memcpy(d, s, pay);
        nvn_cmd_copy_reloc(OP_SET_RT, s, d, pay);
        memset(s, 0xff, pay);
        p_set_rt *rd = (p_set_rt *)d;
        tex_t *td = (tex_t *)(d + NVN_SNAP_OFF(p_set_rt));
        CHECK(rd->color[0] == &td[0] && rd->color[0]->serial == 11, "OP_SET_RT color[0] relocated");
        CHECK(rd->color[1] == &ext, "OP_SET_RT external color[1] preserved");
        CHECK(rd->depth == &td[2] && rd->depth->serial == 33, "OP_SET_RT depth relocated");

        // Invalid n and truncated payload ignored safely
        ((p_set_rt *)s)->n = 99;
        memcpy(d, s, pay);
        nvn_cmd_copy_reloc(OP_SET_RT, s, d, pay);
        nvn_cmd_copy_reloc(OP_SET_RT, s, d, 4);
        free(s); free(d);
    }

    // OP_COPY_B2T and OP_COPY_T2B
    {
        uint32_t ops[2] = {OP_COPY_B2T, OP_COPY_T2B};
        for (int i = 0; i < 2; i++) {
            size_t pay = NVN_SNAP_OFF(p_copy_b2t) + sizeof(tex_t);
            uint8_t *s = calloc(1, pay), *d = calloc(1, pay);
            p_copy_b2t *rs = (p_copy_b2t *)s;
            tex_t *ts = (tex_t *)(s + NVN_SNAP_OFF(p_copy_b2t));
            ts->magic = MAGIC('T', 'E', 'X', 0); ts->serial = 77 + (uint64_t)i;
            rs->tex = ts;
            memcpy(d, s, pay);
            nvn_cmd_copy_reloc(ops[i], s, d, pay);
            memset(s, 0, pay);
            p_copy_b2t *rd = (p_copy_b2t *)d;
            CHECK(rd->tex == (const tex_t *)(d + NVN_SNAP_OFF(p_copy_b2t)) && rd->tex->serial == 77 + (uint64_t)i, "OP_COPY_B2T/T2B relocated");
            nvn_cmd_copy_reloc(ops[i], s, d, 4);
            free(s); free(d);
        }
    }

    // OP_CLEAR_TEX
    {
        size_t pay = NVN_SNAP_OFF(p_clear_tex) + sizeof(tex_t);
        uint8_t *s = calloc(1, pay), *d = calloc(1, pay);
        p_clear_tex *rs = (p_clear_tex *)s;
        tex_t *ts = (tex_t *)(s + NVN_SNAP_OFF(p_clear_tex));
        ts->magic = MAGIC('T', 'E', 'X', 0); ts->serial = 88;
        rs->tex = ts;
        memcpy(d, s, pay);
        nvn_cmd_copy_reloc(OP_CLEAR_TEX, s, d, pay);
        memset(s, 0, pay);
        p_clear_tex *rd = (p_clear_tex *)d;
        CHECK(rd->tex == (const tex_t *)(d + NVN_SNAP_OFF(p_clear_tex)) && rd->tex->serial == 88, "OP_CLEAR_TEX relocated");
        free(s); free(d);
    }

    // OP_COPY_T2T including nested copy s -> d -> d2
    {
        size_t pay = NVN_SNAP_OFF(p_copy_t2t) + 2 * sizeof(tex_t);
        uint8_t *s = calloc(1, pay), *d = calloc(1, pay), *d2 = calloc(1, pay);
        p_copy_t2t *rs = (p_copy_t2t *)s;
        tex_t *ts = (tex_t *)(s + NVN_SNAP_OFF(p_copy_t2t));
        ts[0].serial = 101; ts[1].serial = 102;
        rs->src = &ts[0]; rs->dst = &ts[1];
        memcpy(d, s, pay);
        nvn_cmd_copy_reloc(OP_COPY_T2T, s, d, pay);
        memset(s, 0xaa, pay);
        memcpy(d2, d, pay);
        nvn_cmd_copy_reloc(OP_COPY_T2T, d, d2, pay);
        memset(d, 0x55, pay);
        tex_t *td2 = (tex_t *)(d2 + NVN_SNAP_OFF(p_copy_t2t));
        p_copy_t2t *rd2 = (p_copy_t2t *)d2;
        CHECK(rd2->src == &td2[0] && rd2->src->serial == 101, "OP_COPY_T2T nested src relocated");
        CHECK(rd2->dst == &td2[1] && rd2->dst->serial == 102, "OP_COPY_T2T nested dst relocated");
        free(s); free(d); free(d2);
    }

    // OP_DLSS: inline slots relocated, NULL preserved
    {
        size_t pay = NVN_SNAP_OFF(p_dlss) + (size_t)DLSS_TEXTURES * sizeof(tex_t);
        uint8_t *s = calloc(1, pay), *d = calloc(1, pay);
        p_dlss *rs = (p_dlss *)s;
        tex_t *ts = (tex_t *)(s + NVN_SNAP_OFF(p_dlss));
        for (int k = 0; k < DLSS_TEXTURES; k++) {
            ts[k].serial = 200 + (uint64_t)k;
            rs->tex[k] = (k % 2) ? NULL : &ts[k];
        }
        memcpy(d, s, pay);
        nvn_cmd_copy_reloc(OP_DLSS, s, d, pay);
        memset(s, 0, pay);
        tex_t *td = (tex_t *)(d + NVN_SNAP_OFF(p_dlss));
        p_dlss *rd = (p_dlss *)d;
        for (int k = 0; k < DLSS_TEXTURES; k++) {
            if (k % 2) CHECK(rd->tex[k] == NULL, "OP_DLSS NULL slot %d preserved", k);
            else CHECK(rd->tex[k] == &td[k] && rd->tex[k]->serial == 200 + (uint64_t)k, "OP_DLSS slot %d relocated", k);
        }
        free(s); free(d);
    }

    // Non-snapshot op untouched
    {
        uint64_t s[2] = {0x1234, 0x5678}, d[2] = {0x1234, 0x5678};
        nvn_cmd_copy_reloc(OP_DRAW, (const uint8_t *)s, (uint8_t *)d, sizeof d);
        CHECK(d[0] == 0x1234 && d[1] == 0x5678, "OP_DRAW untouched");
    }

    if (fails) { printf("t_nvn_cmdcopy: %d FAILED\n", fails); return 1; }
    printf("t_nvn_cmdcopy: ok\n");
    return 0;
}
