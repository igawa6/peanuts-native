// The GPU timestamp period, measured (vka_tsperiod.h, GitHub issue #760): when the probe runs, what two timestamps give, and which period is used.
#include "../vk_android/vka_tsperiod.h"
#include <math.h>
#include <stdio.h>

static int checks, fails;
#define CHECK(c, why) do { checks++; if (!(c)) { fails++; fprintf(stderr, "FAIL: %s\n", why); } } while (0)
#define NEAR(a, b) (fabs((a) - (b)) < 1e-6 * fabs(b))

// Two timestamps of a counter that really ticks every real_ns, span_ns apart on the host clock, the second host time late by late_ns (the wake-up after the GPU finished)
static double measure(double real_ns, uint64_t span_ns, int64_t late_ns) {
    uint64_t t0 = 123456789012ull, ns0 = 5000000000ull, t1 = t0 + (uint64_t)((double)span_ns / real_ns), ns1 = ns0 + span_ns + (uint64_t)late_ns;
    return vka_ts_measured(t0, ns0, t1, ns1);
}

int main(void) {
    const double T30 = 33.112583160, KGSL = VKA_TS_KGSL_NS;   // PurpleVK T30's reported period, and the counter its queries read
    int why = -1;
    CHECK(NEAR(KGSL, 52.083333333), "19.2 MHz is 52.08 ns a tick");

    // when the probe runs: Turnip, a period, and not KGSL's already
    CHECK(vka_ts_probe_wanted(1, T30) == 1, "Turnip saying 33.11 ns is measured");
    CHECK(vka_ts_probe_wanted(1, KGSL) == 0, "Turnip saying KGSL's period is not measured: nothing to pay");
    CHECK(vka_ts_probe_wanted(1, 1000000000.0f / 19200000.0f) == 0, "the float the Adreno 650 correction writes counts as KGSL's");
    CHECK(vka_ts_probe_wanted(1, KGSL * 1.005) == 0 && vka_ts_probe_wanted(1, KGSL * 1.02) == 1, "within 1 % is KGSL's, 2 % is not");
    CHECK(vka_ts_probe_wanted(0, T30) == 0 && vka_ts_probe_wanted(0, 1.0) == 0, "another driver is not measured");
    CHECK(vka_ts_probe_wanted(1, 0) == 0 && vka_ts_probe_wanted(1, -1) == 0, "no period: no timestamps to measure");

    // what two timestamps give
    CHECK(fabs(measure(KGSL, VKA_TS_SPAN_NS, 0) / KGSL - 1) < 1e-4, "a 19.2 MHz counter over 100 ms measures 52.08 ns");
    CHECK(fabs(measure(T30, VKA_TS_SPAN_NS, 0) / T30 - 1) < 1e-4, "a 30.2 MHz counter over 100 ms measures 33.11 ns");
    CHECK(vka_ts_measured(100, 0, 100, VKA_TS_SPAN_NS) == 0 && vka_ts_measured(100, 0, 99, VKA_TS_SPAN_NS) == 0, "a counter that stood still or wrapped measures nothing");
    CHECK(vka_ts_measured(0, 0, 1000, VKA_TS_SPAN_MIN_NS - 1) == 0 && vka_ts_measured(0, 0, 1000, VKA_TS_SPAN_MIN_NS) > 0, "a span under 50 ms measures nothing");
    CHECK(vka_ts_measured(0, 10, 1000, 10) == 0 && vka_ts_measured(0, 10, 1000, 5) == 0, "host time that did not advance measures nothing");

    // the period used: issue #760's case, the driver says 33.11 ns and the counter is KGSL's
    CHECK(NEAR(vka_ts_period(T30, measure(KGSL, VKA_TS_SPAN_NS, 0), &why), KGSL) && why == VKA_TS_KGSL, "33.11 reported, 52.08 measured: KGSL's");
    CHECK(NEAR(vka_ts_period(T30, measure(KGSL, VKA_TS_SPAN_NS, 2000000), &why), KGSL) && why == VKA_TS_KGSL, "the same with the second host time 2 ms late (+2 %)");
    CHECK(NEAR(vka_ts_period(T30, measure(KGSL, VKA_TS_SPAN_NS, -2000000), &why), KGSL) && why == VKA_TS_KGSL, "and 2 ms early (-2 %)");
    // a driver that tells the truth keeps its period, however rough the measurement
    CHECK(vka_ts_period(T30, measure(T30, VKA_TS_SPAN_NS, 0), &why) == T30 && why == VKA_TS_KEEP, "33.11 reported and measured: the driver's");
    CHECK(vka_ts_period(T30, measure(T30, VKA_TS_SPAN_NS, 15000000), &why) == T30 && why == VKA_TS_KEEP, "33.11 reported, measured 15 % high: still the driver's");
    CHECK(vka_ts_period(1.0, measure(1.0, VKA_TS_SPAN_NS, 3000000), &why) == 1.0 && why == VKA_TS_KEEP, "a 1 ns counter that is one");
    // a measurement that contradicts the driver and is not KGSL's changes nothing
    CHECK(vka_ts_period(T30, 80.0, &why) == T30 && why == VKA_TS_UNKNOWN, "33.11 reported, 80 measured: unknown, the driver's kept");
    CHECK(vka_ts_period(T30, KGSL * 1.06, &why) == T30 && why == VKA_TS_UNKNOWN, "6 % off KGSL's is not KGSL's");
    CHECK(NEAR(vka_ts_period(T30, KGSL * 1.04, &why), KGSL) && why == VKA_TS_KGSL, "4 % off is");
    // nothing measured, or nothing reported: the driver's value as it is
    CHECK(vka_ts_period(T30, 0, &why) == T30 && why == VKA_TS_KEEP, "no measurement: the driver's");
    CHECK(vka_ts_period(0, KGSL, &why) == 0 && why == VKA_TS_KEEP, "no period reported: left alone");
    CHECK(vka_ts_period(T30, KGSL, NULL) > 52, "why may be NULL");

    printf("ts period: %d checks, %d failed\n", checks, fails);
    return fails != 0;
}
