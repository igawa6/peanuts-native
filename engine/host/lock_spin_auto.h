#ifndef DM_LOCK_SPIN_AUTO_H
#define DM_LOCK_SPIN_AUTO_H

#include <stdint.h>
#include <stdlib.h>
#include <string.h>

#define LOCK_SPIN_AUTO_NS UINT64_MAX

static inline int lock_spin_setting(const char *e) {
    if (e && !strcmp(e, "auto")) return -2;
    int v = e && *e ? atoi(e) : 0;
    return v < 0 ? 0 : v > 200 ? 200 : v;
}

// Zero-initialized, private to the waiting thread. Sample a wider window
// every 32 eligible spins so short timeouts cannot hide longer handoffs.
typedef struct { unsigned ns, attempts; } lock_spin_history;

static inline uint64_t lock_spin_budget(lock_spin_history *h) {
    if (++h->attempts % 32 == 0) return 50000;
    return h->ns ? h->ns : 16000;
}

static inline void lock_spin_sample(lock_spin_history *h, int hit, uint64_t elapsed) {
    unsigned old = h->ns ? h->ns : 16000;
    if (!hit) {
        h->ns = old > 4000 ? old / 2 : 2000;
        return;
    }
    // Smooth successful waits with headroom. Clamp before arithmetic
    // because a descheduled waiter can report an arbitrarily late hit.
    unsigned target = elapsed >= 24000 ? 50000 : 2000 + 2 * (unsigned)elapsed;
    h->ns = (3 * old + target) / 4;
}

#endif
