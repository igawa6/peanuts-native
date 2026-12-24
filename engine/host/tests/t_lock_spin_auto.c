// cc -std=c11 -Wall -Wextra -Werror t_lock_spin_auto.c -o /tmp/t_auto && /tmp/t_auto
#include "../lock_spin_auto.h"
#include <assert.h>
#include <limits.h>

int main(void) {
    assert(lock_spin_setting(NULL) == 0 && lock_spin_setting("") == 0);
    assert(lock_spin_setting("0") == 0 && lock_spin_setting("-2") == 0);
    assert(lock_spin_setting("50") == 50 && lock_spin_setting("201") == 200);
    assert(lock_spin_setting("auto") == -2 && lock_spin_setting("autoX") == 0);

    lock_spin_history h = {0}, other = {0};
    for (unsigned i = 1; i <= 31; ++i) {
        uint64_t ns = lock_spin_budget(&h);
        if (i == 1) assert(ns == 16000);
        if (i >= 4) assert(ns == 2000);
        lock_spin_sample(&h, 0, ns);
    }
    assert(lock_spin_budget(&h) == 50000);
    lock_spin_sample(&h, 1, 20000);
    assert(lock_spin_budget(&h) == 12000);
    assert(lock_spin_budget(&other) == 16000);
    h.attempts = UINT_MAX;
    assert(lock_spin_budget(&h) == 50000);
    for (int i = 0; i < 128; ++i) {
        lock_spin_sample(&h, 1, UINT64_MAX);
        assert(h.ns >= 2000 && h.ns <= 50000);
    }
    assert(h.ns > 49000);
    for (int i = 0; i < 128; ++i) lock_spin_sample(&h, 1, 1000);
    assert(h.ns == 4000);
}
