// The frame rate the launcher's overlay shows (nxhost_fps, vk_android.h): the present thread counts each image it hands to the swapchain (vka_fps_note), the game's own
// frames apart from frames the frame generation made (vka_framegen.c), and publishes the counts once a second. Nothing is drawn here: the launcher reads the numbers through JNI,
// draws its text into a bitmap and hands it back (nxhost_overlay_set), and the present draws that into the game's images (vka_present.c ovl_draw). The log gets the same
// numbers every 15 s ("[vk] fps: ...")
#include "vka.h"
#include "vk_android.h"

static uint64_t g_win_t0, g_base_n, g_out_n, g_base_ns_sum, g_last_base, g_log_t;   // present thread only
static _Atomic uint32_t g_pub_base, g_pub_out, g_pub_ft;   // published: fps x 100, fps x 100, frame time in µs
static _Atomic uint64_t g_pub_t;                          // when they were published (now_ns)
static _Atomic int g_fg_state, g_fg_mult;                 // frame generation: 0 off, 1 generating, 2 on but not generating (warming up, paced out), -1 unavailable; frames per game frame
static _Atomic uint32_t g_pub_rw, g_pub_rh, g_pub_bw, g_pub_bh;   // presented window texture: rendered size (after DM_RES_SCALE), game's own size

void vka_fps_fg(int state, int mult) { atomic_store(&g_fg_state, state); atomic_store(&g_fg_mult, mult); }
void vka_fps_res(int w, int h, int bw, int bh) {
    if (w <= 0 || h <= 0) return;
    atomic_store(&g_pub_rw, (uint32_t)w); atomic_store(&g_pub_rh, (uint32_t)h);
    atomic_store(&g_pub_bw, (uint32_t)bw); atomic_store(&g_pub_bh, (uint32_t)bh);
    static int lw, lh, lbw, lbh;   // present thread only: log each real change so the overlay values can be checked against the log
    if (w != lw || h != lh || bw != lbw || bh != lbh) {
        lw = w; lh = h; lbw = bw; lbh = bh;
        VLOG("overlay res: game %dx%d -> presented %dx%d (effective x%.2f, host DM_RES_SCALE x%.2f)", bw, bh, w, h,
             bw > 0 ? (double)w / bw : 0.0, vka_rs_q / 4.0);
    }
}

void vka_fps_note(int shown, int generated) {
    if (!shown) return;
    uint64_t t = now_ns();
    if (!g_win_t0) g_win_t0 = t;
    g_out_n++;
    if (!generated) {
        if (g_last_base && t - g_last_base < 1000000000ull) g_base_ns_sum += t - g_last_base;
        g_last_base = t; g_base_n++;
    }
    uint64_t dt = t - g_win_t0;
    if (dt < 1000000000ull) return;
    double s = dt / 1e9;
    atomic_store(&g_pub_base, (uint32_t)(g_base_n / s * 100 + 0.5));
    atomic_store(&g_pub_out, (uint32_t)(g_out_n / s * 100 + 0.5));
    atomic_store(&g_pub_ft, g_base_n ? (uint32_t)(g_base_ns_sum / g_base_n / 1000) : 0);
    atomic_store(&g_pub_t, t);
    if (t - g_log_t >= 15000000000ull) {
        g_log_t = t;
        int st = atomic_load(&g_fg_state);
        VLOG("fps: %.1f game frames a second (%.1f ms), %.1f presented%s", g_base_n / s, g_base_n ? g_base_ns_sum / g_base_n / 1e6 : 0.0, g_out_n / s,
             st == 1 ? " (frame generation on)" : st == 2 ? " (frame generation on, not generating)" : st < 0 ? " (frame generation unavailable)" : "");
    }
    g_win_t0 = t; g_base_n = g_out_n = g_base_ns_sum = 0;
}

// The GPU's busy time a frame, averaged over up to 32 recent frames whose time is in (vka_exec.c reads two timestamps per submission; a frame's time is in 8 frames
// later): only when the overlay asks (twice a second), a few atomic loads a frame. -1 without GPU timestamps
uint64_t vka_frame(void); double gpb_gpu_ms(uint64_t f);
static float gpu_ms(void) {
    uint64_t f = vka_frame(); double sum = 0; int n = 0;
    for (uint64_t i = f > 41 ? f - 41 : 0; i + 9 <= f; i++) { double g = gpb_gpu_ms(i); if (g >= 0) { sum += g; n++; } }
    return n ? (float)(sum / n) : -1;
}

int nxhost_fps(float *out, int n) {
    float v[11];
    uint64_t t = atomic_load(&g_pub_t);
    int fresh = t && now_ns() - t < 2500000000ull;   // no present for 2.5 s (a load, the app in the background): nothing to show
    v[0] = fresh ? atomic_load(&g_pub_base) / 100.0f : 0;
    v[1] = fresh ? atomic_load(&g_pub_out) / 100.0f : 0;
    v[2] = fresh ? atomic_load(&g_pub_ft) / 1000.0f : 0;
    v[3] = (float)atomic_load(&g_fg_state);
    v[4] = (float)atomic_load(&g_fg_mult);
    v[5] = fresh && n > 5 ? gpu_ms() : -1;
    uint32_t rw = atomic_load(&g_pub_rw), rh = atomic_load(&g_pub_rh), bw = atomic_load(&g_pub_bw), bh = atomic_load(&g_pub_bh);
    int dw = (int)rw, dh = (int)rh, sw = (int)bw, sh = (int)bh;
    if (vka_scene_res(&dw, &dh)) {
        // No profile hook: the main colour+depth pass recorded this frame gives the scene's real target or viewport size while the
        // presented window texture keeps the game's window shape. Its own asked size is not the window's shape.
        sw = dw; sh = dh;
    }
    v[6] = (float)dw; v[7] = (float)dh;   // the resolution the game is really rendering at
    v[8] = (float)sw; v[9] = (float)sh;   // the size the game asked for (scene shape when known, else the presented texture)
    v[10] = bw > 0 ? (float)rw / (float)bw : 0.0f;   // actual presented texture width / game's requested width (not the saved setting)
    static _Atomic int lw, lh, lsw, lsh;
    if (dw > 0 && dh > 0 && (dw != atomic_load_explicit(&lw, memory_order_relaxed) || dh != atomic_load_explicit(&lh, memory_order_relaxed) ||
        sw != atomic_load_explicit(&lsw, memory_order_relaxed) || sh != atomic_load_explicit(&lsh, memory_order_relaxed))) {
        atomic_store(&lw, dw); atomic_store(&lh, dh); atomic_store(&lsw, sw); atomic_store(&lsh, sh);
        VLOG("overlay res: rendered %dx%d (asked %dx%d, presented %ux%u, host DM_RES_SCALE x%.2f)", dw, dh, sw, sh, rw, rh, vka_rs_q / 4.0);
    }
    for (int i = 0; i < n && i < 11; i++) out[i] = v[i];
    return fresh;
}
