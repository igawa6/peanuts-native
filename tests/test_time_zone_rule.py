"""Time zone rules a game loads by name (GitHub issue #2621). nn::time::LoadTimeZoneRule ignored the name, so Pokémon: Let's Go and Pokémon Violet, which name GMT, got the
phone's zone from every conversion with that rule. engine/host/hle_time.c is compiled as it is, over a small stand-in for hle.h, and run as a phone in India, Brazil and London
(TZ as a POSIX string, so no time zone database is needed). A rule loaded by a name of UTC converts in UTC, also when the game copies it; the name the host gave the game as
the device's own, another zone's name and a rule never loaded convert in the phone's zone; a name is logged once, not at every load."""
from pathlib import Path
import os
import re
import shutil
import subprocess
import tempfile
import unittest

HOST = Path(__file__).resolve().parents[1] / 'engine/host'

HLE_H = r'''
#include <pthread.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>
typedef uint32_t Result;
#define RES_OK 0u
#define RES_FAIL 0x2A2u
#define LOG(fmt, ...) ((void)fprintf(stderr, "[dm] " fmt "\n", ##__VA_ARGS__))
#define HLE_FORCE(mangled, why, ret, cname, ...) static ret cname(__VA_ARGS__); static ret cname(__VA_ARGS__)
#define HLE_FORCE_BIG HLE_FORCE
#ifdef __linux__   /* Bionic has strlcpy, glibc only since 2.38 */
static size_t own_strlcpy(char *d, const char *s, size_t n) { size_t l = strlen(s); if (n) { size_t c = l < n ? l : n - 1; memcpy(d, s, c); d[c] = 0; } return l; }
#define strlcpy own_strlcpy
#endif
static uint64_t plat_clock_ns(clockid_t c) { struct timespec t; clock_gettime(c, &t); return (uint64_t)t.tv_sec * 1000000000u + (uint64_t)t.tv_nsec; }
static uint64_t guest_ns(void) { return plat_clock_ns(CLOCK_MONOTONIC); }
'''

# One run of a game: its arguments are the calls it makes, in order
HARNESS = r'''
#include "hle_time.c"
static uint8_t rule[0x4000], other[0x4000];   /* TimeZoneRule on Horizon */
static char dev[0x24];
static void load(const char *s) { char name[0x24] = {0}; strncpy(name, s, sizeof name - 1); if (h_time_LoadRule(rule, name)) puts("load failed"); }
/* the calendar of t with the rule, its additional information, and how far off the way back comes out */
static void show(int64_t t) {
    CalendarTime ct; CalendarAdditionalInfo ai; int64_t back = 0; int n = -1;
    h_time_ToCalendarTimeRule(&ct, &ai, &t, rule); h_time_ToPosixTimeRule(&n, &back, 1, &ct, rule);
    printf("%04d-%02d-%02d %02d:%02d %s %d dst=%u n=%d %+lld\n", ct.year, ct.month, ct.day, ct.hour, ct.minute, ai.tzname, ai.offset, ai.dst, n, (long long)(back - t));
}
int main(int argc, char **argv) {
    for (int i = 1; i < argc; i++) {
        const char *a = argv[i];
        if (!strncmp(a, "load=", 5)) load(a + 5);
        else if (!strcmp(a, "load-device")) load(dev);
        else if (!strcmp(a, "device")) { h_time_LocName(dev); printf("device %s\n", dev); }
        else if (!strcmp(a, "snapshot")) { uint8_t s[0xd0]; h_time_Snapshot(s); printf("snapshot %s\n", (char *)s + 0xa8); }
        else if (!strcmp(a, "swap")) { memcpy(other, rule, sizeof rule); memset(rule, 0, sizeof rule); }
        else if (!strcmp(a, "swap-back")) memcpy(rule, other, sizeof rule);
        else if (!strcmp(a, "summer")) show(1782907200);   /* 2026-07-01 12:00 UTC */
        else if (!strcmp(a, "winter")) show(1768478400);   /* 2026-01-15 12:00 UTC */
        else if (!strcmp(a, "local-by-rule")) {   /* the phone's calendar, read back with the rule */
            CalendarTime ct; int64_t t = 1782907200, out = 0; int n; h_time_ToCalendarTime(&ct, NULL, &t); h_time_ToPosixTimeRule(&n, &out, 1, &ct, rule);
            printf("%+lld\n", (long long)(out - t));
        } else return 2;
    }
    return 0;
}
'''

INDIA, BRAZIL, LONDON = 'IST-5:30', '<-03>3', 'GMT0BST,M3.5.0/1,M10.5.0'
GMT = '2026-07-01 12:00 GMT 0 dst=0 n=1 +0'
GMT_NAMES = ('GMT', 'GMT0', 'GMT+0', 'GMT-0', 'Greenwich', 'Etc/GMT', 'Etc/GMT0', 'Etc/GMT+0', 'Etc/GMT-0', 'Etc/Greenwich')
UTC_NAMES = ('UTC', 'UCT', 'Universal', 'Zulu', 'Etc/UTC', 'Etc/UCT', 'Etc/Universal', 'Etc/Zulu')


@unittest.skipUnless(shutil.which('cc'), 'a C compiler required')
class TimeZoneRule(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        tmp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(tmp.cleanup)
        d = Path(tmp.name)
        shutil.copy(HOST / 'hle_time.c', d)
        (d / 'hle.h').write_text(HLE_H, encoding='utf-8')
        (d / 'h.c').write_text(HARNESS, encoding='utf-8')
        cls.exe = d / 'h'
        r = subprocess.run(['cc', '-std=gnu11', '-D_GNU_SOURCE', '-O1', '-w', '-pthread', '-o', str(cls.exe), str(d / 'h.c')], capture_output=True, text=True)
        if r.returncode:
            raise AssertionError(r.stderr)

    def game(self, tz, *calls):
        """What a game that makes these calls sees on a phone in time zone tz, and the host's log lines about rules"""
        env = {k: v for k, v in os.environ.items() if not k.startswith('DM_')}
        r = subprocess.run([str(self.exe), *calls], env={**env, 'TZ': tz}, capture_output=True, text=True, encoding='utf-8', timeout=60)
        self.assertEqual(r.returncode, 0, r.stderr)
        return r.stdout.splitlines(), [line for line in r.stderr.splitlines() if 'LoadTimeZoneRule' in line]

    def test_names_of_utc(self):
        for tz in (INDIA, BRAZIL, LONDON):
            for names, zone in ((GMT_NAMES, 'GMT'), (UTC_NAMES, 'UTC')):
                for name in names:
                    with self.subTest(tz=tz, name=name):
                        self.assertEqual(self.game(tz, f'load={name}', 'summer')[0], [GMT.replace('GMT', zone)])

    def test_local_calendar_read_as_gmt(self):
        # The phone's calendar converted back with the GMT rule gives its local time in seconds, not UTC's. Pokémon Scarlet calls these two equally often
        self.assertEqual(self.game(INDIA, 'load=GMT', 'local-by-rule')[0], ['+19800'])
        self.assertEqual(self.game(BRAZIL, 'load=GMT', 'local-by-rule')[0], ['-10800'])

    def test_the_rule_buffer_carries_the_zone(self):
        ist = '2026-07-01 17:30 IST 19800 dst=0 n=1 +0'
        # never loaded; loaded; loaded again with the device's name; a copy of the first rule; that buffer loaded with GMT again
        out, _ = self.game(INDIA, 'summer', 'load=GMT', 'summer', 'swap', 'device', 'load-device', 'summer', 'swap-back', 'summer', 'load=IST', 'summer', 'load=GMT', 'summer')
        self.assertEqual(out, [ist, GMT, 'device IST', ist, GMT, ist, GMT])

    def test_another_zone_is_the_phones(self):
        out, log = self.game(BRAZIL, 'load=Asia/Tokyo', 'summer', 'load=Etc/GMT+3', 'summer')
        self.assertEqual(out, ['2026-07-01 09:00 -03 -10800 dst=0 n=1 +0'] * 2)
        self.assertEqual(log, [f'[dm] [RED] time::LoadTimeZoneRule {n}: the host has no rule for this zone, the device\'s (-03) is used instead' for n in ('Asia/Tokyo', 'Etc/GMT+3')])

    def test_london(self):
        bst, winter = '2026-07-01 13:00 BST 3600 dst=1 n=1 +0', '2026-01-15 12:00 GMT 0 dst=0 n=1 +0'
        # a game that names GMT itself; a clock snapshot holds the device's name too, and does not change that
        self.assertEqual(self.game(LONDON, 'load=GMT', 'summer', 'snapshot', 'load=GMT', 'summer')[0], [GMT, 'snapshot GMT', GMT])
        # a game that loads the name it was given for the device: the phone's zone with its summer time
        self.assertEqual(self.game(LONDON, 'device', 'load-device', 'summer', 'winter', 'load=Etc/GMT', 'summer')[0], ['device GMT', bst, winter, GMT])

    def test_one_line_per_name(self):
        _, log = self.game(INDIA, *['load=GMT', 'load=IST'] * 500)
        self.assertEqual(log, ['[dm] time::LoadTimeZoneRule GMT: UTC', "[dm] time::LoadTimeZoneRule IST: the device's time zone"])

    def test_each_call_is_taken_over_once(self):
        src = ''.join(p.read_text(encoding='utf-8') for p in sorted(HOST.glob('*.c')))
        for name in ('21GetDeviceLocationNameEPNS0_12LocationNameE', '16LoadTimeZoneRuleEPNS0_12TimeZoneRuleERKNS0_12LocationNameE'):
            self.assertEqual(len(re.findall(rf'HLE_FORCE\("_ZN2nn4time{name}"', src)), 1, name)


if __name__ == '__main__':
    unittest.main()
