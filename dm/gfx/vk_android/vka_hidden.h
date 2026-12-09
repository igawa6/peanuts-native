// Skip hidden objects (DM_VK_SKIP_HIDDEN; Game settings › Skip hidden objects): the rules, free of Vulkan so the Mac's unit test (dm/host/tests/t_android_hidden.c) can check them.
// Ported from dsr-native (its skip_hidden, OccDecide and CollectOcclusion): on a tiler like the Mali-G57 most draws of the big world passes cover no pixel at all, yet are still
// vertex-shaded and tiled. A world draw gets an occlusion query; its result (read when its submission has finished) says whether it produced any sample. A draw whose key
// produced none enough times in a row is left out, and is drawn again with a query every few frames (staggered by key), so something that comes into view is back a few frames late
// at most. A draw is recognised by its shaders, index data, vertex buffer and target width, not by the object's constants (which change every frame while the camera moves: draws that
// share a mesh share a key, and the key counts as hidden only when none of them produced a sample).
// Level 1 (gentle): four empty results in a row, a retest every 4 frames, and a retest's draw stays drawn until its result is in. dsr-native also draws everything while the camera
// moves (it reads the camera matrix from one game's vertex constants); a replay for any game cannot, so here what tells that things are coming into view is a key the replay had
// left out turning visible: nothing is left out for kHidMoving frames after that. Level 2 (aggressive): two empty results, a retest every 3 frames, no such pause: more saved, more pop-in.
#ifndef VKA_HIDDEN_H
#define VKA_HIDDEN_H
#include <stdint.h>
#include <stdlib.h>
#include <string.h>

enum { VKHID_DRAW = 0, VKHID_QUERY = 1, VKHID_SKIP = 2 };   // vkhid_decide: drawn, drawn with a query, left out
enum { VKHID_MAX = 32768, VKHID_CAP = 1 << 16, VKHID_MOVING = 8 };
typedef struct { uint64_t key, test_seq; uint32_t last_test, last_seen; uint8_t hidden, veto, used; } vkhid_ent;
typedef struct { vkhid_ent *e; uint32_t cap, n; } vkhid_tab;
typedef struct { uint64_t judged, skipped, kept, queried, woke, nq_veto; } vkhid_stats;

static inline uint32_t vkhid_need(int level) { return level == 1 ? 4 : 2; }          // empty results in a row before a key is left out
static inline uint32_t vkhid_retest(int level) { return level == 1 ? 4 : 3; }        // frames between a hidden key's retests
// The key of a draw: its shaders, index data, first vertex buffer, mode and the target's width
static inline uint64_t vkhid_key(uint64_t vs, uint64_t fs, uint32_t count, uint32_t itype, int depth_write, uint64_t ibuf, int32_t base_vertex, uint32_t prim, uint64_t vbuf0, uint32_t target_w) {
    uint64_t h = 1469598103934665603ull;
#define VKHID_MIX(v) do { h ^= (uint64_t)(v); h *= 1099511628211ull; h ^= h >> 29; } while (0)
    VKHID_MIX(vs); VKHID_MIX(fs); VKHID_MIX((uint64_t)count | (uint64_t)itype << 40 | (uint64_t)(depth_write != 0) << 48); VKHID_MIX(ibuf); VKHID_MIX((uint64_t)(int64_t)base_vertex);
    VKHID_MIX(prim); VKHID_MIX(vbuf0); VKHID_MIX(target_w);
#undef VKHID_MIX
    return h ? h : 1;
}
static inline vkhid_ent *vkhid_find(vkhid_tab *t, uint64_t key, int add) {
    if (!t->cap) { if (!add) return NULL; t->e = (vkhid_ent *)calloc(VKHID_CAP, sizeof *t->e); if (!t->e) return NULL; t->cap = VKHID_CAP; }
    uint32_t i = (uint32_t)((key * 0x9E3779B97F4A7C15ull) >> 40) & (t->cap - 1);
    for (;; i = (i + 1) & (t->cap - 1)) {
        if (t->e[i].used && t->e[i].key == key) return &t->e[i];
        if (!t->e[i].used) {
            if (!add) return NULL;
            memset(&t->e[i], 0, sizeof t->e[i]); t->e[i].used = 1; t->e[i].key = key; t->n++;
            return &t->e[i];
        }
    }
}
// 0: draw it; 1: draw it with a query; 2: leave it out. frame: the game's frame; seq_next: the number the submission being recorded will have; seq_done: the last finished one;
// moving: nothing is left out while frame < moving (a key turned visible lately)
static inline int vkhid_decide(vkhid_tab *t, uint64_t key, int level, uint32_t frame, uint64_t seq_next, uint64_t seq_done, uint32_t moving, vkhid_stats *st) {
    if (t->n > VKHID_MAX && t->e) { memset(t->e, 0, (size_t)t->cap * sizeof *t->e); t->n = 0; }   // keys that never repeat: start over
    vkhid_ent *e = vkhid_find(t, key, 1);
    if (!e) return VKHID_DRAW;
    e->last_seen = frame; st->judged++;
    const int gentle = level == 1;
    if (e->hidden >= vkhid_need(level)) {
        if (e->last_test == frame) return VKHID_QUERY;                         // every draw of this key on its retest frame
        if (gentle && (int32_t)(frame - moving) < 0) { e->last_test = frame; e->test_seq = seq_next; st->queried++; return VKHID_QUERY; }   // things are coming into view: drawn, and tested again
        if (gentle && e->test_seq > seq_done) { st->kept++; return VKHID_DRAW; }   // its retest's result is not in yet: stays drawn
        uint32_t retest = vkhid_retest(level), since = frame - e->last_test;
        if (since < retest || (frame + (uint32_t)(key >> 7)) % retest != 0) { st->skipped++; return VKHID_SKIP; }
        e->test_seq = seq_next;
    }
    e->last_test = frame; st->queried++;
    return VKHID_QUERY;
}
// A draw of this key was to have a query and was drawn without one: its visibility is unknown until a later result
static inline void vkhid_veto(vkhid_tab *t, uint64_t key, vkhid_stats *st) { vkhid_ent *e = vkhid_find(t, key, 0); if (e) e->veto = 1; st->nq_veto++; }
// One key's result of a finished submission (visible: any of its draws there produced a sample). 1 = it had been left out and turned visible (nothing is left out for a while)
static inline int vkhid_result(vkhid_tab *t, uint64_t key, int visible, int level, vkhid_stats *st) {
    vkhid_ent *e = vkhid_find(t, key, 0);
    if (!e) return 0;
    if (visible || e->veto) {
        int woke = visible && e->hidden >= vkhid_need(level);
        if (woke) st->woke++;
        e->hidden = 0; e->veto = 0;
        return woke;
    }
    if (e->hidden < 255) e->hidden++;
    return 0;
}
#endif
