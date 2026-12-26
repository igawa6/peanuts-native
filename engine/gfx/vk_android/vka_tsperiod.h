// PEANUTS: the period of the GPU's timestamps, from a measurement when a driver's own value cannot be trusted (GitHub issue #760).
// A Vulkan driver says how long one tick of its timestamp queries is (limits.timestampPeriod). PurpleVK T30 (git-62ac221a33) says 33.11 ns on the Adreno 650 and on the
// Adreno 740, while its queries read KGSL's always-on counter, which runs at 19.2 MHz (52.08 ns a tick): every GPU time then read 1.57 times too low, in the log, the
// overlay, the GPU profiler and the timestamps a game's own reports get. The Adreno 650 was corrected by name after it was measured against CLOCK_MONOTONIC (PR #164);
// this is that measurement made by the host at device creation (vka_dev.c ts_period_init), so that it holds for any GPU and any build of the driver:
// two timestamps a known host time apart give the real period, and the driver's value is replaced only when the measurement contradicts it and agrees with the one
// other rate known here. A driver whose value is KGSL's already is not measured, so most devices pay nothing.
// Pure, so that the unit test (engine/gfx/tests/t_ts_period.c) checks the rules without a GPU
#pragma once
#include <stdint.h>

#define VKA_TS_KGSL_NS (1000000000.0 / 19200000.0)   // KGSL's always-on counter: 19.2 MHz, 52.08 ns a tick
#define VKA_TS_SPAN_NS 100000000ull                  // the host time between the probe's two timestamps
#define VKA_TS_SPAN_MIN_NS 50000000ull               // a shorter span measures nothing (the two host times are each off by the wake-up after the GPU finished)

enum { VKA_TS_KEEP = 0, VKA_TS_KGSL = 1, VKA_TS_UNKNOWN = 2 };   // what vka_ts_period decided

// Whether to measure at all: Turnip only (KGSL's counter is the one other rate known here; Qualcomm's own driver is not in question), and only a period that is not
// KGSL's already, to within 1 %
static inline int vka_ts_probe_wanted(int turnip, double reported) {
    if (!turnip || !(reported > 0)) return 0;
    double d = reported / VKA_TS_KGSL_NS - 1;
    return d > 0.01 || d < -0.01;
}

// The measured period in ns a tick: ticks t0 and t1 written at host times ns0 and ns1. 0 when nothing was measured: the counter did not advance (or wrapped), or the
// span is too short
static inline double vka_ts_measured(uint64_t t0, uint64_t ns0, uint64_t t1, uint64_t ns1) {
    if (t1 <= t0 || ns1 <= ns0 || ns1 - ns0 < VKA_TS_SPAN_MIN_NS) return 0;
    return (double)(ns1 - ns0) / (double)(t1 - t0);
}

// The period to use. The driver's own, unless the measurement is more than 20 % away from it and within 5 % of KGSL's counter: then KGSL's. A measurement that
// contradicts the driver and is not KGSL's either changes nothing (VKA_TS_UNKNOWN: the caller logs it). The two candidates here are 57 % apart and a 100 ms span is
// off by a few percent at most, so neither threshold is near a real case. *why (may be NULL): which of the three
static inline double vka_ts_period(double reported, double measured, int *why) {
    int w = VKA_TS_KEEP; double use = reported;
    if (measured > 0 && reported > 0) {
        double off = measured / reported - 1, kgsl = measured / VKA_TS_KGSL_NS - 1;
        if (off > 0.2 || off < -0.2) {
            if (kgsl < 0.05 && kgsl > -0.05) { w = VKA_TS_KGSL; use = VKA_TS_KGSL_NS; }
            else w = VKA_TS_UNKNOWN;
        }
    }
    if (why) *why = w;
    return use;
}
