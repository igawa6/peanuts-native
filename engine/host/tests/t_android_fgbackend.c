// Frame generation backend choice (engine/gfx/vk_android/vka_fg_backend.h, used by vka_framegen.c load): DM_FG_BACKEND read as lsfg, zerofg or auto, the backends
// tried in order for each build, and a backend asked for by name never replaced by another.
#include <stdio.h>
#include <string.h>
#include "../../gfx/vk_android/vka_fg_backend.h"

static int fails;
#define CHECK(c, ...) do { if (!(c)) { fails++; printf("FAIL %s:%d: ", __FILE__, __LINE__); printf(__VA_ARGS__); printf("\n"); } } while (0)

// the order as a string ("lsfg,zerofg"), for readable checks
static const char *order_of(const char *env, int lsfg_built, int zerofg_built) {
    static char s[64];
    int built[VKA_FG_NBACKENDS] = {[VKA_FG_LSFG] = lsfg_built, [VKA_FG_ZEROFG] = zerofg_built}, order[VKA_FG_NBACKENDS];
    int n = vka_fg_backend_order(vka_fg_backend_ask(env), built, order);
    s[0] = 0;
    for (int i = 0; i < n; i++) { if (i) strcat(s, ","); strcat(s, vka_fg_backend_name(order[i])); }
    return s;
}

static void ask(void) {
    CHECK(vka_fg_backend_ask(NULL) == VKA_FG_ASK_AUTO, "unset is auto");
    CHECK(vka_fg_backend_ask("") == VKA_FG_ASK_AUTO, "empty is auto");
    CHECK(vka_fg_backend_ask("auto") == VKA_FG_ASK_AUTO, "auto");
    CHECK(vka_fg_backend_ask("lsfg") == VKA_FG_ASK_LSFG, "lsfg");
    CHECK(vka_fg_backend_ask("zerofg") == VKA_FG_ASK_ZEROFG, "zerofg");
    CHECK(vka_fg_backend_ask("ZeroFG") == VKA_FG_ASK_UNKNOWN, "names are lower case");
    CHECK(vka_fg_backend_ask("lossless") == VKA_FG_ASK_UNKNOWN, "anything else is unknown");
}

static void order(void) {
    // a build with LSFG only (today's): every value but zerofg tries LSFG, so nothing changes for it
    CHECK(!strcmp(order_of(NULL, 1, 0), "lsfg"), "%s", order_of(NULL, 1, 0));
    CHECK(!strcmp(order_of("auto", 1, 0), "lsfg"), "%s", order_of("auto", 1, 0));
    CHECK(!strcmp(order_of("lsfg", 1, 0), "lsfg"), "%s", order_of("lsfg", 1, 0));
    CHECK(!strcmp(order_of("bogus", 1, 0), "lsfg"), "an unknown value is auto");
    CHECK(!strcmp(order_of("zerofg", 1, 0), ""), "zerofg asked for in a build without it: nothing");
    // both: auto is LSFG when its Lossless.dll loads, else ZeroFG; a name is only that one
    CHECK(!strcmp(order_of(NULL, 1, 1), "lsfg,zerofg"), "%s", order_of(NULL, 1, 1));
    CHECK(!strcmp(order_of("auto", 1, 1), "lsfg,zerofg"), "%s", order_of("auto", 1, 1));
    CHECK(!strcmp(order_of("lsfg", 1, 1), "lsfg"), "lsfg asked for: never ZeroFG instead");
    CHECK(!strcmp(order_of("zerofg", 1, 1), "zerofg"), "zerofg asked for: never LSFG, no Lossless.dll read");
    // ZeroFG only
    CHECK(!strcmp(order_of(NULL, 0, 1), "zerofg"), "%s", order_of(NULL, 0, 1));
    CHECK(!strcmp(order_of("lsfg", 0, 1), ""), "lsfg asked for in a build without it: nothing");
    // neither (NX_LSFG off: vka_framegen.c reports "not in this build" before it asks)
    CHECK(!strcmp(order_of(NULL, 0, 0), ""), "%s", order_of(NULL, 0, 0));
}

int main(void) {
    ask();
    order();
    if (fails) { printf("t_android_fgbackend: %d failed\n", fails); return 1; }
    printf("t_android_fgbackend: ok\n");
    return 0;
}
