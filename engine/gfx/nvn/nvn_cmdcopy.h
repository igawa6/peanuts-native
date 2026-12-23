// Relocation of inline texture-snapshot pointers when nvnCommandBufferCopyCommands copies a record (nvn_cmdmem.c cmd_copy_list).
// Records built with REC_SNAP (nvn_record.c) place tex_t copies directly after the record payload and store pointers into that region.
// A plain memcpy leaves those pointers aimed at the source command buffer, so reusing the source memory corrupts the copied record's textures.
// Only pointers matching the exact source snapshot slot are relocated; NULL and external object pointers stay as recorded.
// (OP_BIND_PROGRAM stores its snapshot in the host's chunked table via ps_bind rather than inline in the record, so it needs no relocation.)
#pragma once
#include "nvn_obj.h"

#define NVN_SNAP_OFF(T) ((sizeof(T) + 7) & ~(size_t)7)

static inline void nvn_cmd_copy_reloc(uint32_t op, const uint8_t *src, uint8_t *dst, size_t pay) {
    switch (op) {
    case OP_SET_RT: {
        size_t off = NVN_SNAP_OFF(p_set_rt);
        if (pay < off) break;
        p_set_rt *r = (p_set_rt *)dst;
        int n = r->n;
        if (n < 0 || n > 8) break;
        const tex_t *ss = (const tex_t *)(src + off), *ds = (const tex_t *)(dst + off);
        for (int i = 0; i < n; i++)
            if (pay >= off + (size_t)(i + 1) * sizeof(tex_t) && r->color[i] == ss + i) r->color[i] = ds + i;
        if (pay >= off + (size_t)(n + 1) * sizeof(tex_t) && r->depth == ss + n) r->depth = ds + n;
        break;
    }
    case OP_COPY_B2T: case OP_COPY_T2B: {
        size_t off = NVN_SNAP_OFF(p_copy_b2t);
        if (pay >= off + sizeof(tex_t)) {
            p_copy_b2t *r = (p_copy_b2t *)dst;
            if (r->tex == (const tex_t *)(src + off)) r->tex = (const tex_t *)(dst + off);
        }
        break;
    }
    case OP_CLEAR_TEX: {
        size_t off = NVN_SNAP_OFF(p_clear_tex);
        if (pay >= off + sizeof(tex_t)) {
            p_clear_tex *r = (p_clear_tex *)dst;
            if (r->tex == (const tex_t *)(src + off)) r->tex = (const tex_t *)(dst + off);
        }
        break;
    }
    case OP_COPY_T2T: {
        size_t off = NVN_SNAP_OFF(p_copy_t2t);
        if (pay >= off + 2 * sizeof(tex_t)) {
            p_copy_t2t *r = (p_copy_t2t *)dst;
            const tex_t *ss = (const tex_t *)(src + off), *ds = (const tex_t *)(dst + off);
            if (r->src == ss) r->src = ds;
            if (r->dst == ss + 1) r->dst = ds + 1;
        }
        break;
    }
    case OP_DLSS: {
        size_t off = NVN_SNAP_OFF(p_dlss);
        if (pay >= off + (size_t)DLSS_TEXTURES * sizeof(tex_t)) {
            p_dlss *r = (p_dlss *)dst;
            const tex_t *ss = (const tex_t *)(src + off), *ds = (const tex_t *)(dst + off);
            for (int k = 0; k < DLSS_TEXTURES; k++)
                if (r->tex[k] == ss + k) r->tex[k] = ds + k;
        }
        break;
    }
    default: break;
    }
}
