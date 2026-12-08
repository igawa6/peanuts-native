"""Verify ADPF graphics-pipeline reactive EBUSY capping and role-based thread selection (vka_adpf.h)."""
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[2]

HARNESS = r'''
#include <assert.h>
#include <errno.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#include "dm/gfx/vk_android/vka_adpf.h"

typedef struct {
    int pipe_limit;            // max threads accepted in graphics-pipeline session (0 = unlimited)
    int reject_swap_at_limit;  // if 1, set_threads returns EBUSY when union(old, new) > pipe_limit
    int leak_handle_on_ebusy;  // if 1, create_pipe populates *out even when returning EBUSY
    int fail_pipe_err;         // if != 0, create_pipe always returns this error
    int set_calls;
    int create_pipe_calls;
    int create_plain_calls;
    int close_calls;
    int open_sessions;
    int cur_is_pipe;
    int cur_n;
    int32_t cur_tids[VKA_ADPF_MAXT];
    char last_log[512];
} mock_ctx;

typedef struct {
    int id;
    int is_pipe;
} mock_sess;

static int next_id = 1;

static int union_count(const int32_t *a, int na, const int32_t *b, int nb) {
    int32_t u[VKA_ADPF_MAXT * 2];
    int nu = 0;
    for (int i = 0; i < na; i++) u[nu++] = a[i];
    for (int i = 0; i < nb; i++) {
        int seen = 0;
        for (int j = 0; j < nu; j++) if (u[j] == b[i]) { seen = 1; break; }
        if (!seen) u[nu++] = b[i];
    }
    return nu;
}

static int mock_set_threads(void *vctx, void *vs, const int32_t *tids, size_t n) {
    mock_ctx *c = (mock_ctx *)vctx;
    mock_sess *s = (mock_sess *)vs;
    c->set_calls++;
    if (s->is_pipe && c->pipe_limit > 0) {
        if ((int)n > c->pipe_limit) return EBUSY;
        if (c->reject_swap_at_limit && union_count(c->cur_tids, c->cur_n, tids, (int)n) > c->pipe_limit)
            return EBUSY;
    }
    c->cur_n = (int)n;
    memcpy(c->cur_tids, tids, n * sizeof(int32_t));
    return 0;
}

static int mock_create_pipe(void *vctx, const int32_t *tids, size_t n, int64_t target, void **out) {
    (void)target;
    mock_ctx *c = (mock_ctx *)vctx;
    c->create_pipe_calls++;
    *out = NULL;
    if (c->fail_pipe_err) return c->fail_pipe_err;
    if (c->pipe_limit > 0 && (int)n > c->pipe_limit) {
        if (c->leak_handle_on_ebusy) {
            mock_sess *s = (mock_sess *)calloc(1, sizeof *s);
            s->id = next_id++; s->is_pipe = 1;
            c->open_sessions++;
            *out = s;
        }
        return EBUSY;
    }
    mock_sess *s = (mock_sess *)calloc(1, sizeof *s);
    s->id = next_id++; s->is_pipe = 1;
    c->open_sessions++;
    c->cur_is_pipe = 1;
    c->cur_n = (int)n;
    memcpy(c->cur_tids, tids, n * sizeof(int32_t));
    *out = s;
    return 0;
}

static void *mock_create_plain(void *vctx, const int32_t *tids, size_t n, int64_t target) {
    (void)target;
    mock_ctx *c = (mock_ctx *)vctx;
    c->create_plain_calls++;
    mock_sess *s = (mock_sess *)calloc(1, sizeof *s);
    s->id = next_id++; s->is_pipe = 0;
    c->open_sessions++;
    c->cur_is_pipe = 0;
    c->cur_n = (int)n;
    memcpy(c->cur_tids, tids, n * sizeof(int32_t));
    return s;
}

static void mock_close(void *vctx, void *vs) {
    mock_ctx *c = (mock_ctx *)vctx;
    if (!vs) return;
    c->close_calls++;
    c->open_sessions--;
    free(vs);
}

static void mock_log(void *vctx, int is_err, const char *msg) {
    (void)is_err;
    mock_ctx *c = (mock_ctx *)vctx;
    snprintf(c->last_log, sizeof c->last_log, "%s", msg);
}

static vka_adpf_ops make_ops(mock_ctx *c) {
    vka_adpf_ops o = { c, mock_set_threads, mock_create_pipe, mock_create_plain, mock_close, mock_log };
    return o;
}

static int has_tid(const int32_t *tids, int n, int32_t t) {
    for (int i = 0; i < n; i++) if (tids[i] == t) return 1;
    return 0;
}

static void reg_sync(vka_adpf_state *st, void **sess, const vka_adpf_ops *ops, int32_t tid, int role) {
    if (vka_adpf_register(st, tid, role)) vka_adpf_sync(st, sess, 16666667, 1, ops);
}

/* 1. Unaffected API 36 phone: never hits EBUSY, keeps all 5 threads in graphics-pipeline session. */
static void test_unaffected_keeps_all(void) {
    vka_adpf_state st = {0}; st.pipe_max = 5;
    mock_ctx c = {0};
    vka_adpf_ops ops = make_ops(&c);
    void *s = NULL;
    reg_sync(&st, &s, &ops, 100, VKA_PERF_COMPLETE);
    reg_sync(&st, &s, &ops, 101, VKA_PERF_PRESENT);
    reg_sync(&st, &s, &ops, 102, VKA_PERF_GAME);
    reg_sync(&st, &s, &ops, 103, VKA_PERF_REPLAY);
    reg_sync(&st, &s, &ops, 104, VKA_PERF_ENCODER);
    assert(st.pipe_sess == 1);
    assert(st.learned_cap == 0);
    assert(c.cur_is_pipe == 1 && c.cur_n == 5);
    assert(c.create_plain_calls == 0);
    assert(c.open_sessions == 1);
    mock_close(&c, s);
}

/* 2. Vivo I2405 sequence (complete -> present -> game -> replay -> encoder), limit=3, in-place setThreads swap works. */
static void test_vivo_reactive_cap_inplace_swap(void) {
    vka_adpf_state st = {0}; st.pipe_max = 5;
    mock_ctx c = {0}; c.pipe_limit = 3;
    vka_adpf_ops ops = make_ops(&c);
    void *s = NULL;
    reg_sync(&st, &s, &ops, 100, VKA_PERF_COMPLETE);
    assert(st.pipe_sess == 1 && c.cur_n == 1 && st.learned_cap == 0);
    reg_sync(&st, &s, &ops, 101, VKA_PERF_PRESENT);
    assert(st.pipe_sess == 1 && c.cur_n == 2 && st.learned_cap == 0);
    reg_sync(&st, &s, &ops, 102, VKA_PERF_GAME);
    assert(st.pipe_sess == 1 && c.cur_n == 3 && st.learned_cap == 0);

    /* 4th thread (replay) triggers EBUSY at 4 -> drops to 3, evicting complete for replay. */
    reg_sync(&st, &s, &ops, 103, VKA_PERF_REPLAY);
    assert(st.pipe_sess == 1 && st.learned_cap == 3);
    assert(c.cur_n == 3);
    assert(has_tid(c.cur_tids, 3, 103));   /* replay */
    assert(has_tid(c.cur_tids, 3, 101));   /* present */
    assert(has_tid(c.cur_tids, 3, 102));   /* game */
    assert(!has_tid(c.cur_tids, 3, 100));  /* complete evicted */
    assert(c.create_plain_calls == 0);

    /* 5th thread (encoder) replaces game so replay, encoder, present hold the 3 slots. */
    reg_sync(&st, &s, &ops, 104, VKA_PERF_ENCODER);
    assert(st.pipe_sess == 1 && st.learned_cap == 3);
    assert(c.cur_n == 3);
    assert(c.cur_tids[0] == 103 && c.cur_tids[1] == 104 && c.cur_tids[2] == 101);
    assert(strstr(c.last_log, "replay(103), encoder(104), present(101)") != NULL);

    /* 6th thread (tlsig, lower priority) is a no-op with zero extra setThreads calls. */
    int sets_before = c.set_calls;
    reg_sync(&st, &s, &ops, 105, VKA_PERF_TLSIG);
    assert(c.set_calls == sets_before);
    assert(c.open_sessions == 1);
    mock_close(&c, s);
}

/* 3. Strict HintManagerService: setThreads rejects same-size swap (union 4 > 3); close+recreate keeps all 3 slots! */
static void test_vivo_strict_swap_recreates_at_3(void) {
    vka_adpf_state st = {0}; st.pipe_max = 5;
    mock_ctx c = {0}; c.pipe_limit = 3; c.reject_swap_at_limit = 1;
    vka_adpf_ops ops = make_ops(&c);
    void *s = NULL;
    reg_sync(&st, &s, &ops, 100, VKA_PERF_COMPLETE);
    reg_sync(&st, &s, &ops, 101, VKA_PERF_PRESENT);
    reg_sync(&st, &s, &ops, 102, VKA_PERF_GAME);
    reg_sync(&st, &s, &ops, 103, VKA_PERF_REPLAY);
    assert(st.pipe_sess == 1 && st.learned_cap == 3 && c.cur_n == 3);
    assert(has_tid(c.cur_tids, 3, 103) && has_tid(c.cur_tids, 3, 101) && has_tid(c.cur_tids, 3, 102));

    reg_sync(&st, &s, &ops, 104, VKA_PERF_ENCODER);
    assert(st.pipe_sess == 1 && st.learned_cap == 3 && c.cur_n == 3);
    assert(c.cur_tids[0] == 103 && c.cur_tids[1] == 104 && c.cur_tids[2] == 101);
    assert(c.create_plain_calls == 0);
    assert(c.open_sessions == 1);
    mock_close(&c, s);
}

/* 4. Lower-priority thread arrives 4th when top-3 are already active: latches cap without closing/updating session. */
static void test_lower_role_4th_no_churn(void) {
    vka_adpf_state st = {0}; st.pipe_max = 5;
    mock_ctx c = {0}; c.pipe_limit = 3;
    vka_adpf_ops ops = make_ops(&c);
    void *s = NULL;
    reg_sync(&st, &s, &ops, 200, VKA_PERF_REPLAY);
    reg_sync(&st, &s, &ops, 201, VKA_PERF_ENCODER);
    reg_sync(&st, &s, &ops, 202, VKA_PERF_PRESENT);
    int creates_before = c.create_pipe_calls, closes_before = c.close_calls;
    reg_sync(&st, &s, &ops, 203, VKA_PERF_COMPLETE);
    assert(st.pipe_sess == 1 && st.learned_cap == 3);
    assert(c.create_pipe_calls == creates_before && c.close_calls == closes_before);
    assert(c.cur_tids[0] == 200 && c.cur_tids[1] == 201 && c.cur_tids[2] == 202);
    mock_close(&c, s);
}

/* 5. create_pipe returns EBUSY with non-null leaked handle and tight 2-slot budget -> closes leaked handles, lands at 2. */
static void test_create_ebusy_leak_cleanup_and_stepdown(void) {
    vka_adpf_state st = {0}; st.pipe_max = 5;
    mock_ctx c = {0}; c.pipe_limit = 2; c.leak_handle_on_ebusy = 1;
    vka_adpf_ops ops = make_ops(&c);
    void *s = NULL;
    vka_adpf_register(&st, 300, VKA_PERF_COMPLETE);
    vka_adpf_register(&st, 301, VKA_PERF_PRESENT);
    vka_adpf_register(&st, 302, VKA_PERF_ENCODER);
    vka_adpf_register(&st, 303, VKA_PERF_REPLAY);
    vka_adpf_sync(&st, &s, 16666667, 1, &ops);
    assert(st.pipe_sess == 1 && st.learned_cap == 2 && c.cur_n == 2);
    assert(c.cur_tids[0] == 303 && c.cur_tids[1] == 302);   /* replay + encoder */
    assert(c.open_sessions == 1);   /* leaked handles from failed 4 and 3 were closed */
    mock_close(&c, s);
    assert(c.open_sessions == 0);
}

/* 6. Non-EBUSY graphics-pipeline failure falls back to plain session with ALL threads. */
static void test_plain_fallback_keeps_all(void) {
    vka_adpf_state st = {0};
    mock_ctx c = {0}; c.fail_pipe_err = ENOTSUP;
    vka_adpf_ops ops = make_ops(&c);
    void *s = NULL;
    reg_sync(&st, &s, &ops, 400, VKA_PERF_COMPLETE);
    reg_sync(&st, &s, &ops, 401, VKA_PERF_PRESENT);
    reg_sync(&st, &s, &ops, 402, VKA_PERF_REPLAY);
    reg_sync(&st, &s, &ops, 403, VKA_PERF_ENCODER);
    assert(st.pipe_sess == 0 && c.cur_is_pipe == 0 && c.cur_n == 4);
    assert(c.open_sessions == 1);
    mock_close(&c, s);
}

/* 7. Role upgrade on same TID (e.g. DM_VK_WORKER=0: GAME first, then REPLAY) promotes the thread into a capped session. */
static void test_same_tid_role_upgrade(void) {
    vka_adpf_state st = {0}; st.env_cap = 2;
    mock_ctx c = {0};
    vka_adpf_ops ops = make_ops(&c);
    void *s = NULL;
    reg_sync(&st, &s, &ops, 500, VKA_PERF_ENCODER);
    reg_sync(&st, &s, &ops, 501, VKA_PERF_PRESENT);
    reg_sync(&st, &s, &ops, 502, VKA_PERF_GAME);
    assert(c.cur_n == 2 && has_tid(c.cur_tids, 2, 500) && has_tid(c.cur_tids, 2, 501));

    /* TID 502 later calls replay path -> upgrades from GAME to REPLAY and enters top 2. */
    reg_sync(&st, &s, &ops, 502, VKA_PERF_REPLAY);
    assert(c.cur_n == 2 && c.cur_tids[0] == 502 && c.cur_tids[1] == 500);
    mock_close(&c, s);
}

int main(void) {
    test_unaffected_keeps_all();
    test_vivo_reactive_cap_inplace_swap();
    test_vivo_strict_swap_recreates_at_3();
    test_lower_role_4th_no_churn();
    test_create_ebusy_leak_cleanup_and_stepdown();
    test_plain_fallback_keeps_all();
    test_same_tid_role_upgrade();
    puts("vka_adpf tests ok");
    return 0;
}
'''


class AdpfPipeCapTests(unittest.TestCase):
    @unittest.skipUnless(shutil.which("cc"), "C compiler required")
    def test_reactive_ebusy_and_role_selection(self):
        with tempfile.TemporaryDirectory() as tmp:
            src = Path(tmp) / "t_adpf.c"
            exe = Path(tmp) / "t_adpf"
            src.write_text(HARNESS, encoding="utf-8")
            cc = subprocess.run(
                ["cc", "-std=c11", "-Wall", "-Wextra", "-Werror", f"-I{ROOT}", str(src), "-o", str(exe)],
                capture_output=True, text=True,
            )
            self.assertEqual(cc.returncode, 0, cc.stderr)
            run = subprocess.run([str(exe)], capture_output=True, text=True)
            self.assertEqual(run.returncode, 0, run.stderr)
            self.assertIn("vka_adpf tests ok", run.stdout)


if __name__ == "__main__":
    unittest.main()
