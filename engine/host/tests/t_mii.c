// The Mii service and editor take-overs (hle_mii.c): a game that asks the Mii editor for a new Mii (AppendMii) gets success with a
// deterministic default Mii named "Player" added to the host's database, at the index it is given; ShowMiiEdit succeeds without
// changing the database. The real take-over registrations are looked up by their mangled names, so a missing or misspelled entry fails.
#include "../hle.h"
#undef HLE_FORCE_BIG
#define HLE_FORCE_BIG HLE_FORCE   // call the implementations directly; the arm64 big-stack trampoline is t_bigstack's job
#include "../hle_mii.c"
#include <sys/wait.h>
#include <unistd.h>

static int checks, fails, applet_opens, applet_closes, entropy_calls;
#define CHECK(c, msg) do { checks++; if (!(c)) { fails++; fprintf(stderr, "FAIL: %s (line %d)\n", msg, __LINE__); } } while (0)

void dm_applet_enter(const char *name) { (void)name; applet_opens++; }
void dm_applet_leave(void) { applet_closes++; }
uint64_t dm_entropy64(void) { entropy_calls++; return 0x0123456789abcdefull; }

// The 11 UTF-16-unit nickname is exactly s followed by NULs
static int has_name(const mii_charinfo *c, const char *s) {
    size_t n = strlen(s);
    if (n > 10) return 0;
    for (size_t i = 0; i < 11; i++) if (c->nickname[i] != (i < n ? (uint16_t)s[i] : 0)) return 0;
    return 1;
}

// DM_MII_DB is read once per process (pthread_once), so this case runs in its own process before this one calls mii_db()
static int dm_mii_db_case(void) {
    const char *tmp = getenv("TMPDIR"); if (!tmp || !*tmp) tmp = "/tmp";
    char dir[1024], path[1100];
    snprintf(dir, sizeof dir, "%s/t_mii.XXXXXX", tmp);
    int ok = mkdtemp(dir) != NULL;
    CHECK(ok, "the DM_MII_DB case makes a temporary folder");
    if (!ok) return fails;
    snprintf(path, sizeof path, "%s/dm_mii_db.bin", dir);
    mii_charinfo c[2]; mii_default(&c[0], 0, 0); mii_default(&c[1], 1, 1);
    uint32_t n = 2;
    FILE *f = fopen(path, "wb");
    ok = f && fwrite("PNMII1\0\0", 1, 8, f) == 8 && fwrite(&n, sizeof n, 1, f) == 1 && fwrite(c, sizeof c, 1, f) == 1;
    if (f && fclose(f)) ok = 0;
    CHECK(ok, "the DM_MII_DB file is written");
    if (ok) {
        setenv("DM_MII_DB", path, 1);
        CHECK(h_mii_Count(NULL, MII_SRC_DATABASE) == 2, "DM_MII_DB loads the player's two Miis");
        mii_charinfo got[2]; int got_n = -1;
        CHECK(h_mii_Get(NULL, &got_n, got, 2, MII_SRC_DATABASE) == RES_OK && got_n == 2 && !memcmp(got, c, sizeof c),
              "Get returns the two Miis from DM_MII_DB");
        int idx = -1;
        Result r = ((Result (*)(int *))hle_force_h_mii_Append.fn)(&idx);
        CHECK(r == RES_OK && idx == 2, "AppendMii after DM_MII_DB returns index 2");
        CHECK(h_mii_Count(NULL, MII_SRC_DATABASE) == 3, "the database holds DM_MII_DB's Miis and the appended one");
    }
    unlink(path); rmdir(dir);
    return fails;
}

int main(void) {
    unsetenv("DM_MII_DB");
    int pfd[2] = {-1, -1}; pid_t child = -1;
    if (pipe(pfd) == 0) { child = fork(); if (child < 0) { close(pfd[0]); close(pfd[1]); } }
    if (child == 0) {
        close(pfd[0]);
        dm_mii_db_case();
        int res[2] = {checks, fails};
        ssize_t wr = write(pfd[1], res, sizeof res); (void)wr;
        close(pfd[1]);
        _exit(fails != 0);
    }
    int child_res[2] = {0, 0}, child_status = -1; ssize_t child_got = -1;
    if (child > 0) {
        close(pfd[1]);
        child_got = read(pfd[0], child_res, sizeof child_res);
        close(pfd[0]);
        waitpid(child, &child_status, 0);
    }
    if (child > 0 && child_got == (ssize_t)sizeof child_res) { checks += child_res[0]; fails += child_res[1]; }
    else { checks++; fails++; fprintf(stderr, "FAIL: the DM_MII_DB child case did not complete (line %d)\n", __LINE__); }
    CHECK(!strcmp(hle_force_h_mii_Append.name, "_ZN2nn3mii9AppendMiiEPi") && hle_force_h_mii_Append.why && hle_force_h_mii_Append.why[0],
          "AppendMii is a registered take-over with a reason");
    CHECK(!strcmp(hle_force_h_mii_Edit.name, "_ZN2nn3mii11ShowMiiEditEv") && hle_force_h_mii_Edit.why && hle_force_h_mii_Edit.why[0],
          "ShowMiiEdit is a registered take-over with a reason");
    Result (*append_mii)(int *) = (Result (*)(int *))hle_force_h_mii_Append.fn;
    Result (*show_edit)(void) = (Result (*)(void))hle_force_h_mii_Edit.fn;

    // Before the editor is used: the six default Miis and an empty host database, as before
    mii_charinfo defs[MII_DEFAULTS]; int n = -1;
    CHECK(h_mii_Count(NULL, MII_SRC_DATABASE) == 0, "the host database starts empty");
    CHECK(h_mii_Count(NULL, MII_SRC_DEFAULT) == MII_DEFAULTS, "the host has the six default Miis");
    CHECK(h_mii_Get(NULL, &n, defs, MII_DEFAULTS, MII_SRC_DEFAULT) == RES_OK && n == MII_DEFAULTS, "Get returns the six default Miis");
    for (int i = 0; i < MII_DEFAULTS; i++) CHECK(mii_ok(&defs[i]), "each default Mii passes the host CharInfo validator");

    // AppendMii: success, index 0, one more Mii in the database, deterministic default Mii named Player
    int index = -1;
    Result r = append_mii(&index);
    CHECK(r == RES_OK, "AppendMii succeeds instead of cancelling");
    CHECK(index == 0, "AppendMii returns the new Mii's database index");
    CHECK(h_mii_Count(NULL, MII_SRC_DATABASE) == 1, "the host database count rises by one");
    CHECK(entropy_calls == 0, "AppendMii uses no entropy");
    CHECK(applet_opens == 1 && applet_closes == 1, "AppendMii opens and closes the Mii editor applet");

    mii_charinfo got; memset(&got, 0x5a, sizeof got); int got_n = -1;
    CHECK(h_mii_Get(NULL, &got_n, &got, 1, MII_SRC_DATABASE) == RES_OK && got_n == 1, "Get sees the appended Mii");
    CHECK(mii_ok(&got), "the appended Mii passes the host CharInfo validator");
    CHECK((got.create_id[6] & 0xf0) == 0x40 && (got.create_id[8] & 0xc0) == 0x80, "the appended Mii's create ID is a UUID version 4");
    CHECK(has_name(&got, "Player"), "the appended Mii is named Player");
    int find = -1;
    CHECK(h_mii_Index(NULL, &find, &got) == RES_OK && find == index, "GetIndex finds the appended Mii at the returned index");
    mii_charinfo latest = got; latest.height ^= 0x40; latest.nickname[0] = 'Z';
    CHECK(h_mii_Latest(NULL, &latest, MII_SRC_DATABASE) == RES_OK && !memcmp(&latest, &got, sizeof got), "UpdateLatest returns the stored Mii unchanged");

    // A second append adds a distinct valid Player Mii; the first is unchanged
    int index2 = -1;
    CHECK(append_mii(&index2) == RES_OK && index2 == 1 && h_mii_Count(NULL, MII_SRC_DATABASE) == 2, "a second AppendMii adds another Mii at the next index");
    mii_charinfo two[2]; int n2 = -1;
    CHECK(h_mii_Get(NULL, &n2, two, 2, MII_SRC_DATABASE) == RES_OK && n2 == 2, "Get returns both appended Miis");
    CHECK(mii_ok(&two[1]) && has_name(&two[1], "Player"), "the second appended Mii is a valid Player Mii");
    CHECK(memcmp(&two[0], &got, sizeof got) == 0, "the first appended Mii is unchanged");
    CHECK(memcmp(two[0].create_id, two[1].create_id, 16) != 0, "appended Miis have distinct create IDs");
    CHECK(entropy_calls == 0, "the second AppendMii uses no entropy either");

    // ShowMiiEdit: success, applet opened and closed, existing Miis unchanged
    mii_charinfo before[2]; memcpy(before, two, sizeof before); int opens = applet_opens;
    r = show_edit();
    CHECK(r == RES_OK, "ShowMiiEdit succeeds");
    CHECK(applet_opens == opens + 1 && applet_closes == opens + 1, "ShowMiiEdit opens and closes the Mii editor applet");
    CHECK(h_mii_Count(NULL, MII_SRC_DATABASE) == 2, "ShowMiiEdit leaves the database count unchanged");
    mii_charinfo after[2]; int n3 = -1;
    CHECK(h_mii_Get(NULL, &n3, after, 2, MII_SRC_DATABASE) == RES_OK && n3 == 2 && !memcmp(before, after, sizeof before), "ShowMiiEdit leaves existing Miis unchanged");

    // The default Miis and BuildDefault are unchanged by the editor
    mii_charinfo defs_after[MII_DEFAULTS]; int nd = -1;
    CHECK(h_mii_Get(NULL, &nd, defs_after, MII_DEFAULTS, MII_SRC_DEFAULT) == RES_OK && nd == MII_DEFAULTS && !memcmp(defs, defs_after, sizeof defs),
          "the six default Miis are unchanged");
    mii_charinfo def;
    CHECK(h_mii_Default(NULL, &def, 3) == RES_OK && !memcmp(&def, &defs[3], sizeof def), "BuildDefault is unchanged");
    CHECK(h_mii_Count(NULL, MII_SRC_DATABASE | MII_SRC_DEFAULT) == 2 + MII_DEFAULTS, "both sources count the database and the defaults");

    // IsFullDatabase: 0 below 100 Miis, 1 at 100; AppendMii at 100 fails and leaves the index untouched
    int (*is_full)(const void *) = (int (*)(const void *))hle_force_h_mii_Full.fn;
    CHECK(is_full(NULL) == 0, "IsFullDatabase is 0 below 100 Miis");
    // Format is a test-mode call: the host leaves the database as it is
    CHECK(h_mii_Format(NULL) == RES_OK && h_mii_Count(NULL, MII_SRC_DATABASE) == 2, "Format succeeds and leaves the database as it is");
    int filled = 1;
    for (int i = 2; i < MII_DB_MAX; i++) {
        int at = -1;
        if (append_mii(&at) != RES_OK || at != i) filled = 0;
    }
    CHECK(filled && h_mii_Count(NULL, MII_SRC_DATABASE) == MII_DB_MAX, "AppendMii fills the database to 100 Miis");
    CHECK(is_full(NULL) == 1, "IsFullDatabase is 1 at 100 Miis");
    int full_index = 12345;
    CHECK(append_mii(&full_index) == RES_FAIL && full_index == 12345 && h_mii_Count(NULL, MII_SRC_DATABASE) == MII_DB_MAX,
          "AppendMii on a full database returns RES_FAIL and leaves the index untouched");

    printf("t_mii: %d checks, %d failed\n", checks, fails);
    return fails != 0;
}
