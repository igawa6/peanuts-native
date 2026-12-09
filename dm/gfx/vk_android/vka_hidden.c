// Skip hidden objects (DM_VK_SKIP_HIDDEN, Game settings › Skip hidden objects): the Vulkan side. The rules are in vka_hidden.h; vka_draw.c asks vka_hid_decide for each world
// draw, wraps the draws that get a query in vkCmdBeginQuery / vkCmdEndQuery, and vka_exec.c hands each submission's queries to the completion thread (a vka_hid_take segment, op
// kind 7), where vka_hid_done reads them once the submission has finished and gives them back, like the occlusion queries of vka_exec.c (a ring by sequence number, host query reset).
// Nothing waits for the GPU: a result that is not available counts as unknown (the key's count does not move).
#include "vka.h"
#include "vka_hidden.h"
#include <pthread.h>
#include <stdatomic.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

uint64_t vka_frame(void);
enum { HQ_N = 8192, HQ_RB = 256 };   // queries in the ring (about 3 frames of a busy scene); results read at a time
static struct { VkQueryPool pool; PFN_vkResetQueryPool hreset; PFN_vkGetQueryPoolResults get; } HQ;
static _Atomic int g_hid_level = -1;                  // 0 off (or no query pool), 1 gentle, 2 aggressive; -1 not decided yet
static pthread_mutex_t g_hid_mu = PTHREAD_MUTEX_INITIALIZER;   // the table: the replay thread decides, the completion thread applies results
static vkhid_tab g_tab; static vkhid_stats g_st; static uint32_t g_moving;
static uint64_t g_head, g_seg0, g_key[HQ_N];          // the next query's sequence number (replay thread), the open segment's first, the key of each query
static _Atomic uint64_t g_ready;                      // queries below it are reset and may begin (the completion thread moves it on)
static uint64_t g_unav, g_full, g_judged0, g_skipped0, g_kept0, g_queried0, g_woke0, g_veto0, g_unav0, g_full0, g_fly, g_q0;   // statistics (vka_hid_stats)
static int g_logged;

int vka_hid_level(void) {
    int l = atomic_load_explicit(&g_hid_level, memory_order_acquire);
    if (l >= 0) return l;
    pthread_mutex_lock(&g_hid_mu);
    l = atomic_load(&g_hid_level);
    if (l < 0) {
        l = VKA_ENV("DM_VK_SKIP_HIDDEN", 0); if (l < 0) l = 0; if (l > 2) l = 2;
        if (l && !vka_ok()) { VRED("skip hidden objects: no device yet"); l = 0; }
        if (l) {
            VkPhysicalDeviceVulkan12Features f12 = {VK_STRUCTURE_TYPE_PHYSICAL_DEVICE_VULKAN_1_2_FEATURES};
            VkPhysicalDeviceFeatures2 f2 = {VK_STRUCTURE_TYPE_PHYSICAL_DEVICE_FEATURES_2, .pNext = &f12};
            vk.vkGetPhysicalDeviceFeatures2(V.pd, &f2);
            HQ.hreset = (PFN_vkResetQueryPool)vk.vkGetDeviceProcAddr(V.dev, "vkResetQueryPool"); HQ.get = (PFN_vkGetQueryPoolResults)vk.vkGetDeviceProcAddr(V.dev, "vkGetQueryPoolResults");
            PFN_vkCreateQueryPool create = (PFN_vkCreateQueryPool)vk.vkGetDeviceProcAddr(V.dev, "vkCreateQueryPool");
            VkQueryPoolCreateInfo ci = {VK_STRUCTURE_TYPE_QUERY_POOL_CREATE_INFO, .queryType = VK_QUERY_TYPE_OCCLUSION, .queryCount = HQ_N};
            if (!f12.hostQueryReset || !HQ.hreset || !HQ.get || !create || !vk.vkCmdBeginQuery || !vk.vkCmdEndQuery) { VRED("skip hidden objects: the device has no host query reset or the query calls: off"); l = 0; }
            else if (create(V.dev, &ci, NULL, &HQ.pool)) { HQ.pool = VK_NULL_HANDLE; VRED("skip hidden objects: no query pool: off"); l = 0; }
            else { HQ.hreset(V.dev, HQ.pool, 0, HQ_N); atomic_store(&g_ready, HQ_N);
                   VLOG("skip hidden objects: %s (draws that covered no pixel lately are left out, retested every few frames; a ring of %d occlusion queries; DM_VK_SKIP_HIDDEN=0 turns it off)", l == 1 ? "gentle" : "aggressive", HQ_N); }
        }
        atomic_store_explicit(&g_hid_level, l, memory_order_release);
    }
    pthread_mutex_unlock(&g_hid_mu);
    return l;
}
VkQueryPool vka_hid_pool(void) { return HQ.pool; }

// The replay thread: what to do with a world draw of this key (VKHID_*)
int vka_hid_decide(uint64_t key) {
    int level = vka_hid_level();
    if (!level) return VKHID_DRAW;
    pthread_mutex_lock(&g_hid_mu);
    int act = vkhid_decide(&g_tab, key, level, (uint32_t)vka_frame(), vka_fence_last() + 1, vka_done(), g_moving, &g_st);
    pthread_mutex_unlock(&g_hid_mu);
    return act;
}
// A query for a draw of this key, begun by the caller (vkCmdBeginQuery on vka_hid_pool): its index, or -1 when the ring is full (the key's visibility stays unknown)
int vka_hid_query(uint64_t key) {
    uint64_t ready = atomic_load_explicit(&g_ready, memory_order_acquire);
    if (g_head >= ready) {
        g_full++;
        pthread_mutex_lock(&g_hid_mu); vkhid_veto(&g_tab, key, &g_st); pthread_mutex_unlock(&g_hid_mu);
        return -1;
    }
    if (g_head + 1 - (ready - HQ_N) > g_fly) g_fly = g_head + 1 - (ready - HQ_N);
    uint32_t q = (uint32_t)(g_head % HQ_N); g_key[q] = key; g_head++; g_q0++;
    return (int)q;
}
void vka_hid_veto(uint64_t key) {   // a draw that was to have a query was drawn without one (another path of the draw call, a query already open)
    if (!vka_hid_level()) return;
    pthread_mutex_lock(&g_hid_mu); vkhid_veto(&g_tab, key, &g_st); pthread_mutex_unlock(&g_hid_mu);
}
// vka_exec.c, at a submission's commit: the queries begun since the last one (0: none)
int vka_hid_take(uint64_t *q0, uint64_t *q1) {
    if (g_head == g_seg0) return 0;
    *q0 = g_seg0; *q1 = g_head; g_seg0 = g_head;
    return 1;
}
typedef struct { uint64_t key; uint8_t vis; } hid_res;
static int hid_cmp(const void *a, const void *b) { uint64_t x = ((const hid_res *)a)->key, y = ((const hid_res *)b)->key; return x < y ? -1 : x > y; }
// The completion thread, after the submission that recorded queries q0..q1 has finished: their results into the table, the queries given back in order
static void hid_done(uint64_t q0, uint64_t q1);
void vka_hid_done(uint64_t q0, uint64_t q1) {   // (vka_fence_cpu may run a submission's effects on another thread: one at a time, in order)
    static pthread_mutex_t mu = PTHREAD_MUTEX_INITIALIZER;
    pthread_mutex_lock(&mu); hid_done(q0, q1); pthread_mutex_unlock(&mu);
}
static void hid_done(uint64_t q0, uint64_t q1) {
    if (!HQ.pool || q1 <= q0) return;
    static hid_res *res; static size_t cap;
    size_t n = (size_t)(q1 - q0);
    if (n > HQ_N) n = HQ_N;
    if (cap < n) { hid_res *r = realloc(res, n * sizeof *r); if (!r) { for (uint64_t q = q0; q < q1;) { uint32_t s = (uint32_t)(q % HQ_N), k = (uint32_t)(q1 - q < HQ_N - s ? q1 - q : HQ_N - s); HQ.hreset(V.dev, HQ.pool, s, k); q += k; }
                                          atomic_store_explicit(&g_ready, q1 + HQ_N, memory_order_release); return; }   // (no memory: nothing learned, the queries back)
                                res = r; cap = n; }
    size_t m = 0; uint64_t un = 0, r2[2 * HQ_RB];
    for (uint64_t q = q0; q < q1;) {
        uint32_t s = (uint32_t)(q % HQ_N), k = (uint32_t)(q1 - q < HQ_N - s ? q1 - q : HQ_N - s); if (k > HQ_RB) k = HQ_RB;
        memset(r2, 0, 16 * (size_t)k);
        VkResult e = HQ.get(V.dev, HQ.pool, s, k, 16 * (size_t)k, r2, 16, VK_QUERY_RESULT_64_BIT | VK_QUERY_RESULT_WITH_AVAILABILITY_BIT);   // (no wait: VK_NOT_READY leaves the unavailable ones 0)
        for (uint32_t i = 0; i < k; i++) {
            if (e < 0 || !r2[2 * i + 1]) { un++; continue; }   // never ran, or not in: unknown
            if (m < n) { res[m].key = g_key[s + i]; res[m].vis = r2[2 * i] != 0; m++; }
        }
        q += k;
    }
    qsort(res, m, sizeof *res, hid_cmp);
    int level = vka_hid_level(); uint32_t frame = (uint32_t)vka_frame();
    pthread_mutex_lock(&g_hid_mu);
    for (size_t i = 0; i < m;) {   // one key's draws of this submission: visible when any of them was
        size_t j = i; int vis = 0;
        while (j < m && res[j].key == res[i].key) vis |= res[j++].vis;
        if (vkhid_result(&g_tab, res[i].key, vis, level, &g_st)) g_moving = frame + VKHID_MOVING;
        i = j;
    }
    pthread_mutex_unlock(&g_hid_mu);
    g_unav += un;
    for (uint64_t q = q0; q < q1;) { uint32_t s = (uint32_t)(q % HQ_N), k = (uint32_t)(q1 - q < HQ_N - s ? q1 - q : HQ_N - s); HQ.hreset(V.dev, HQ.pool, s, k); q += k; }
    atomic_store_explicit(&g_ready, q1 + HQ_N, memory_order_release);
}
// A line for the replay statistics (every 300 frames): what the last period did; none while the setting is off
void vka_hid_stats(char *b, size_t n, double frames) {
    b[0] = 0;
    if (atomic_load(&g_hid_level) <= 0 || frames <= 0) return;
    pthread_mutex_lock(&g_hid_mu); vkhid_stats s = g_st; pthread_mutex_unlock(&g_hid_mu);
    snprintf(b, n, "skip hidden objects (%s) per frame: %.1f draws judged, %.1f left out (%.0f%%), %.1f drawn with a query, %.1f kept drawn until a retest's result is in, %.2f turned visible after being left out, "
             "%.2f drawn without a query (ring full: %.2f), %.2f results not available; %zu keys tracked; queries in flight up to %llu of %d",
             atomic_load(&g_hid_level) == 1 ? "gentle" : "aggressive", (s.judged - g_judged0) / frames, (s.skipped - g_skipped0) / frames, s.judged > g_judged0 ? 100.0 * (double)(s.skipped - g_skipped0) / (double)(s.judged - g_judged0) : 0.0,
             (s.queried - g_queried0) / frames, (s.kept - g_kept0) / frames, (s.woke - g_woke0) / frames, (s.nq_veto - g_veto0) / frames, (g_full - g_full0) / frames, (g_unav - g_unav0) / frames,
             (size_t)g_tab.n, (unsigned long long)g_fly, HQ_N);
    g_judged0 = s.judged; g_skipped0 = s.skipped; g_kept0 = s.kept; g_queried0 = s.queried; g_woke0 = s.woke; g_veto0 = s.nq_veto; g_unav0 = g_unav; g_full0 = g_full; g_fly = 0;
    (void)g_logged;
}
