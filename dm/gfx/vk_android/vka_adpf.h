// ADPF graphics-pipeline thread selection and reactive EBUSY capping (vka_perf.c).
// By default every registered frame thread stays in the graphics-pipeline session as before. Only when
// APerformanceHint_setThreads or APerformanceHint_createSessionUsingConfig fails with EBUSY (e.g. a per-UID
// graphics-pipeline thread budget shared with HWUI/RenderThread), or when DM_VK_ADPF_MAX_PIPE_TIDS is set > 0,
// does the session cap its count — picking threads by role (replay, encoder, present first) rather than
// registration order. Pure C with callbacks so host tests can exercise the real decision logic without libandroid.
#pragma once
#include <errno.h>
#include <stddef.h>
#include <stdint.h>
#include <stdio.h>

enum {
    VKA_PERF_REPLAY   = 0,   // vk-replay (or inline submitting thread when DM_VK_WORKER=0)
    VKA_PERF_ENCODER  = 1,   // vk-enc (command encoder thread)
    VKA_PERF_PRESENT  = 2,   // vk-present (swapchain acquire/blit/present thread)
    VKA_PERF_GAME     = 3,   // game acquire/present thread (dm_perf_time_constraint / vka_perf_frame)
    VKA_PERF_COMPLETE = 4,   // vk-complete (GPU fence completion thread)
    VKA_PERF_TLSIG    = 5,   // vk-tlsig (host-signalled timeline semaphore thread)
    VKA_PERF_OTHER    = 6,
};

void vka_perf_thread(int nice);
void vka_perf_thread_role(int nice, int role);

enum { VKA_ADPF_MAXT = 16 };

typedef struct {
    int32_t tid;
    int role;
    int order;
} vka_adpf_ent;

typedef struct {
    vka_adpf_ent ent[VKA_ADPF_MAXT];
    int nt;
    int next_order;
    int pipe_max;        // from APerformanceHint_getMaxGraphicsPipelineThreadsCount() (0 if unknown)
    int env_cap;         // DM_VK_ADPF_MAX_PIPE_TIDS (0 = auto: uncapped until EBUSY)
    int learned_cap;     // > 0 once EBUSY has triggered reactive capping
    int pipe_sess;       // 1 if the current session is a graphics-pipeline session
    int32_t active_tid[VKA_ADPF_MAXT];
    int active_role[VKA_ADPF_MAXT];
    int active_nt;
    int ebusy_log_n;
    int pipe_err_log_n;
    int plain_err_log_n;
} vka_adpf_state;

typedef struct {
    void *ctx;
    int (*set_threads)(void *ctx, void *sess, const int32_t *tids, size_t n);
    int (*create_pipe)(void *ctx, const int32_t *tids, size_t n, int64_t target, void **out);
    void *(*create_plain)(void *ctx, const int32_t *tids, size_t n, int64_t target);
    void (*close_sess)(void *ctx, void *sess);
    void (*log_msg)(void *ctx, int is_err, const char *msg);
} vka_adpf_ops;

static inline const char *vka_adpf_role_name(int role) {
    switch (role) {
    case VKA_PERF_REPLAY:   return "replay";
    case VKA_PERF_ENCODER:  return "encoder";
    case VKA_PERF_PRESENT:  return "present";
    case VKA_PERF_GAME:     return "game";
    case VKA_PERF_COMPLETE: return "complete";
    case VKA_PERF_TLSIG:    return "tlsig";
    default:                return "other";
    }
}

static inline int vka_adpf_is_ebusy(int r) {
    return r == EBUSY || r == -EBUSY;
}

static inline int vka_adpf_register(vka_adpf_state *st, int32_t tid, int role) {
    if (role < VKA_PERF_REPLAY || role > VKA_PERF_OTHER) role = VKA_PERF_OTHER;
    for (int i = 0; i < st->nt; i++) {
        if (st->ent[i].tid == tid) {
            if (role < st->ent[i].role) { st->ent[i].role = role; return 1; }
            return 0;
        }
    }
    if (st->nt < VKA_ADPF_MAXT) {
        st->ent[st->nt].tid = tid;
        st->ent[st->nt].role = role;
        st->ent[st->nt].order = st->next_order++;
        st->nt++;
        return 1;
    }
    int worst = -1;
    for (int i = 0; i < st->nt; i++) {
        if (st->ent[i].role > role &&
            (worst < 0 || st->ent[i].role > st->ent[worst].role ||
             (st->ent[i].role == st->ent[worst].role && st->ent[i].order > st->ent[worst].order))) {
            worst = i;
        }
    }
    if (worst < 0) return 0;
    st->ent[worst].tid = tid;
    st->ent[worst].role = role;
    st->ent[worst].order = st->next_order++;
    return 1;
}

static inline int vka_adpf_select(const vka_adpf_state *st, int limit, int32_t *out_tid, int *out_role) {
    vka_adpf_ent sorted[VKA_ADPF_MAXT];
    int n = st->nt;
    if (n > VKA_ADPF_MAXT) n = VKA_ADPF_MAXT;
    for (int i = 0; i < n; i++) {
        vka_adpf_ent e = st->ent[i];
        int j = i;
        while (j > 0 && (sorted[j - 1].role > e.role ||
                         (sorted[j - 1].role == e.role && sorted[j - 1].order > e.order))) {
            sorted[j] = sorted[j - 1];
            j--;
        }
        sorted[j] = e;
    }
    if (limit > 0 && n > limit) n = limit;
    for (int i = 0; i < n; i++) {
        out_tid[i] = sorted[i].tid;
        if (out_role) out_role[i] = sorted[i].role;
    }
    return n;
}

static inline int vka_adpf_effective_cap(const vka_adpf_state *st) {
    int cap = st->env_cap > 0 ? st->env_cap : 0;
    if (st->learned_cap > 0 && (!cap || st->learned_cap < cap)) cap = st->learned_cap;
    return cap;
}

static inline int vka_adpf_same_tid_set(const vka_adpf_state *st, const int32_t *tids, int n) {
    if (st->active_nt != n) return 0;
    for (int i = 0; i < n; i++) {
        int found = 0;
        for (int j = 0; j < st->active_nt; j++) {
            if (st->active_tid[j] == tids[i]) { found = 1; break; }
        }
        if (!found) return 0;
    }
    return 1;
}

static inline void vka_adpf_set_active(vka_adpf_state *st, const int32_t *tids, const int *roles, int n) {
    st->active_nt = n;
    for (int i = 0; i < n; i++) {
        st->active_tid[i] = tids[i];
        st->active_role[i] = roles[i];
    }
}

static inline int vka_adpf_next_cap_on_ebusy(int failed_n, int pipe_max) {
    if (failed_n <= 1) return 0;
    int next = failed_n - 1;
    if (pipe_max > 0 && next > pipe_max) next = pipe_max;
    return next > 0 ? next : 0;
}

static inline void vka_adpf_fmt_threads(char *buf, size_t cap, const int32_t *tids, const int *roles, int n) {
    if (!cap) return;
    buf[0] = 0;
    size_t o = 0;
    for (int i = 0; i < n && o + 1 < cap; i++) {
        int w = snprintf(buf + o, cap - o, "%s%s(%d)", i ? ", " : "", vka_adpf_role_name(roles[i]), (int)tids[i]);
        if (w < 0) break;
        o += (size_t)w < cap - o ? (size_t)w : cap - o - 1;
    }
}

static inline void vka_adpf_log_active(const vka_adpf_state *st, const vka_adpf_ops *ops, int pipe, int64_t target_ns, int with_target) {
    if (!ops || !ops->log_msg) return;
    char list[256], msg[448];
    vka_adpf_fmt_threads(list, sizeof list, st->active_tid, st->active_role, st->active_nt);
    const char *kind = pipe ? " (graphics pipeline)" : "";
    if (with_target) {
        if (pipe && st->active_nt < st->nt)
            snprintf(msg, sizeof msg, "ADPF session%s: %d/%d threads [%s], target %.2f ms", kind, st->active_nt, st->nt, list, target_ns / 1e6);
        else
            snprintf(msg, sizeof msg, "ADPF session%s: %d threads [%s], target %.2f ms", kind, st->active_nt, list, target_ns / 1e6);
    } else {
        if (pipe && st->active_nt < st->nt)
            snprintf(msg, sizeof msg, "ADPF session%s: %d/%d threads [%s]", kind, st->active_nt, st->nt, list);
        else
            snprintf(msg, sizeof msg, "ADPF session%s: %d threads [%s]", kind, st->active_nt, list);
    }
    ops->log_msg(ops->ctx, 0, msg);
}

static inline void vka_adpf_sync(vka_adpf_state *st, void **sess, int64_t target_ns, int want_pipe, const vka_adpf_ops *ops) {
    if (!st || !sess || !ops || !st->nt) return;
    int32_t sel_tid[VKA_ADPF_MAXT];
    int sel_role[VKA_ADPF_MAXT];
    int cap = vka_adpf_effective_cap(st);
    int recreate_n = 0;
    int ebusy_seen = 0;

    if (*sess && st->pipe_sess) {
        int want_n = vka_adpf_select(st, cap, sel_tid, sel_role);
        if (vka_adpf_same_tid_set(st, sel_tid, want_n)) {
            vka_adpf_set_active(st, sel_tid, sel_role, want_n);
            return;
        }
        if (ops->set_threads) {
            int r = ops->set_threads(ops->ctx, *sess, sel_tid, (size_t)want_n);
            if (!r) {
                vka_adpf_set_active(st, sel_tid, sel_role, want_n);
                vka_adpf_log_active(st, ops, 1, target_ns, 0);
                return;
            }
            if (vka_adpf_is_ebusy(r)) {
                ebusy_seen = 1;
                if (want_n > st->active_nt) {
                    int k = vka_adpf_next_cap_on_ebusy(want_n, st->pipe_max);
                    if (ops->log_msg && st->ebusy_log_n++ < 4) {
                        char msg[192];
                        snprintf(msg, sizeof msg, "ADPF graphics pipeline setThreads(%d) hit EBUSY (%d): capping to %d by role", want_n, r, k);
                        ops->log_msg(ops->ctx, 0, msg);
                    }
                    if (k > 0) {
                        int k_n = vka_adpf_select(st, k, sel_tid, sel_role);
                        if (vka_adpf_same_tid_set(st, sel_tid, k_n)) {
                            st->learned_cap = k;
                            vka_adpf_set_active(st, sel_tid, sel_role, k_n);
                            vka_adpf_log_active(st, ops, 1, target_ns, 0);
                            return;
                        }
                        if (!ops->set_threads(ops->ctx, *sess, sel_tid, (size_t)k_n)) {
                            st->learned_cap = k;
                            vka_adpf_set_active(st, sel_tid, sel_role, k_n);
                            vka_adpf_log_active(st, ops, 1, target_ns, 0);
                            return;
                        }
                        // setThreads swap failed (e.g. HintManagerService counting union of old+new TIDs):
                        // close and recreate at k before stepping lower
                        recreate_n = k;
                    }
                } else {
                    // Same-or-smaller swap (e.g. replacing a lower-role thread with encoder) hit EBUSY:
                    // close first to release old UID slots and retry create_pipe at want_n before shrinking
                    recreate_n = want_n;
                }
            }
        }
    } else if (*sess) {
        int all_n = vka_adpf_select(st, 0, sel_tid, sel_role);
        if (vka_adpf_same_tid_set(st, sel_tid, all_n)) {
            vka_adpf_set_active(st, sel_tid, sel_role, all_n);
            return;
        }
        if (ops->set_threads && !ops->set_threads(ops->ctx, *sess, sel_tid, (size_t)all_n)) {
            vka_adpf_set_active(st, sel_tid, sel_role, all_n);
            vka_adpf_log_active(st, ops, 0, target_ns, 0);
            return;
        }
    }

    if (*sess && ops->close_sess) ops->close_sess(ops->ctx, *sess);
    *sess = NULL;
    st->pipe_sess = 0;
    st->active_nt = 0;

    if (want_pipe && ops->create_pipe) {
        int try_n = recreate_n > 0 ? recreate_n : (cap > 0 && st->nt > cap ? cap : st->nt);
        while (try_n >= 1) {
            int sel_n = vka_adpf_select(st, try_n, sel_tid, sel_role);
            void *ns = NULL;
            int r = ops->create_pipe(ops->ctx, sel_tid, (size_t)sel_n, target_ns, &ns);
            if (!r && ns) {
                *sess = ns;
                st->pipe_sess = 1;
                if (ebusy_seen && (!st->learned_cap || try_n < st->learned_cap)) st->learned_cap = try_n;
                vka_adpf_set_active(st, sel_tid, sel_role, sel_n);
                vka_adpf_log_active(st, ops, 1, target_ns, 1);
                return;
            }
            if (ns && ops->close_sess) ops->close_sess(ops->ctx, ns);
            if (vka_adpf_is_ebusy(r)) {
                ebusy_seen = 1;
                int next = vka_adpf_next_cap_on_ebusy(sel_n, st->pipe_max);
                if (next > 0) {
                    if (ops->log_msg && st->ebusy_log_n++ < 4) {
                        char msg[192];
                        snprintf(msg, sizeof msg, "ADPF graphics pipeline session of %d/%d threads hit EBUSY (%d): retrying with %d by role", sel_n, st->nt, r, next);
                        ops->log_msg(ops->ctx, 0, msg);
                    }
                    try_n = next;
                    continue;
                }
            }
            if (ops->log_msg && st->pipe_err_log_n++ < 2) {
                char msg[192];
                snprintf(msg, sizeof msg, "ADPF graphics pipeline session of %d/%d threads not made (%d): a plain one", sel_n, st->nt, r);
                ops->log_msg(ops->ctx, 0, msg);
            }
            break;
        }
    }

    int all_n = vka_adpf_select(st, 0, sel_tid, sel_role);
    *sess = ops->create_plain ? ops->create_plain(ops->ctx, sel_tid, (size_t)all_n, target_ns) : NULL;
    if (!*sess) {
        if (ops->log_msg && st->plain_err_log_n++ < 2) {
            char msg[96];
            snprintf(msg, sizeof msg, "ADPF session of %d threads not made", all_n);
            ops->log_msg(ops->ctx, 1, msg);
        }
    } else {
        st->pipe_sess = 0;
        vka_adpf_set_active(st, sel_tid, sel_role, all_n);
        vka_adpf_log_active(st, ops, 0, target_ns, 1);
    }
}
