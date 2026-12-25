// The profile's live dynamic-resolution rows (game.tsv drs_api, DM_DRS_API_ROWS; app/build.gradle drsApiOf).
// One row names a main build, a provider kind and a spec:
//   <main build>,<kind>,<spec>,<name>
// kind "state" is the built-in declarative adapter for a native resolution controller whose
// scale field is a float reachable from a main-module pointer slot; other kinds name a C provider
// registered with PN_DRS_PROVIDER (pn_drs.h). Every row is validated here, before any memory
// is read or written. A malformed list disables all rows.
#ifndef PN_DRS_API_ROWS_H
#define PN_DRS_API_ROWS_H
#include <errno.h>
#include <stdint.h>
#include <stdlib.h>
#include <string.h>

#define DRS_API_MAX_ROWS 8
#define DRS_API_SPEC 512
#define DRS_API_WHAT 48
#define DRS_API_MAX_FIELDS 8
#define DRS_API_MAX_CHECKS 8
#define DRS_API_MAX_PATCHES 4
enum { DRS_API_U8 = 1, DRS_API_U16, DRS_API_U32, DRS_API_SCALE };
typedef struct {
  uint32_t off;
  uint8_t kind;   // DRS_API_U8/U16/U32: a constant to store; DRS_API_SCALE: the f32 scale field
  uint8_t pct;    // DRS_API_SCALE: 1 = percent (1..100), 0 = factor (0.01..1.0)
  uint32_t bits;  // constant value (width checked against kind)
} pn_drs_field_t;
typedef struct {
  uint32_t off;
  uint32_t want;
} pn_drs_check_t;
typedef struct {
  uint32_t off, from, to;
} pn_drs_patch_t;
typedef struct {
  char build[33];
  char kind[24];
  char spec[DRS_API_SPEC];
  char what[DRS_API_WHAT];
  uint32_t state_slot;   // kind state: main-relative offset of the state pointer (u64)
  pn_drs_field_t fields[DRS_API_MAX_FIELDS];
  unsigned nfields;
  pn_drs_check_t checks[DRS_API_MAX_CHECKS];
  unsigned nchecks;
  pn_drs_patch_t patches[DRS_API_MAX_PATCHES];
  unsigned npatches;
} pn_drs_api_row_t;

static inline int pn_drs_hex(const char *s, uint64_t *v) {
  if (!s || strncmp(s, "0x", 2) || !s[2]) return 0;
  for (const char *p = s + 2; *p; p++)
    if (!strchr("0123456789abcdefABCDEF", *p)) return 0;
  errno = 0; char *end = NULL; *v = strtoull(s, &end, 16);
  return !errno && end && !*end;
}
static inline int pn_drs_word(const char *s, uint32_t *v) {   // exactly eight hex digits, as the profile's reviewed code words
  if (!s || strlen(s) != 8 || s[strspn(s, "0123456789abcdef")]) return 0;
  char b[9]; memcpy(b, s, 8); b[8] = 0;
  *v = (uint32_t)strtoul(b, NULL, 16); return 1;
}
static inline int pn_drs_off(const char *s, uint32_t *off, uint32_t align, uint32_t max, int nonzero) {
  uint64_t v = 0;
  if (!s || *s != '@' || !pn_drs_hex(s + 1, &v) || v > max || (v & (align - 1)) || (nonzero && !v)) return 0;
  *off = (uint32_t)v; return 1;
}
static inline int pn_drs_parse_state(pn_drs_api_row_t *r) {
  char buf[DRS_API_SPEC]; strcpy(buf, r->spec);
  int have_state = 0, have_fields = 0, have_check = 0, have_patch = 0, scale = 0;
  char *save = NULL;
  for (char *tok = strtok_r(buf, "&", &save); tok; tok = strtok_r(NULL, "&", &save)) {
    char *eq = strchr(tok, '='); if (!eq) return 0;
    *eq = 0; const char *key = tok, *val = eq + 1;
    if (!strcmp(key, "state")) {
      if (have_state || !pn_drs_off(val, &r->state_slot, 8, UINT32_MAX, 1)) return 0;
      have_state = 1;
    } else if (!strcmp(key, "fields")) {
      if (have_fields || !*val) return 0;
      have_fields = 1;
      char *fsave = NULL;
      for (char *f = strtok_r((char *)val, "|", &fsave); f; f = strtok_r(NULL, "|", &fsave)) {
        if (r->nfields == DRS_API_MAX_FIELDS) return 0;
        char *p[4] = {0}; int np = 0; char *q = f;
        for (;;) { if (np == 4) return 0; p[np++] = q; char *c = strchr(q, ':'); if (!c) break; *c = 0; q = c + 1; }
        pn_drs_field_t x = {0};
        if (!*p[0] || !*p[1]) return 0;
        if (!strcmp(p[1], "u8")) {
          uint64_t v; if (np != 3 || !pn_drs_off(p[0], &x.off, 1, 0xffff, 0) || !pn_drs_hex(p[2], &v) || v > 0xff) return 0;
          x.kind = DRS_API_U8; x.bits = (uint32_t)v;
        } else if (!strcmp(p[1], "u16")) {
          uint64_t v; if (np != 3 || !pn_drs_off(p[0], &x.off, 2, 0xffff, 0) || !pn_drs_hex(p[2], &v) || v > 0xffff) return 0;
          x.kind = DRS_API_U16; x.bits = (uint32_t)v;
        } else if (!strcmp(p[1], "u32")) {
          uint64_t v; if (np != 3 || !pn_drs_off(p[0], &x.off, 4, 0xffff, 0) || !pn_drs_hex(p[2], &v) || v > 0xffffffffull) return 0;
          x.kind = DRS_API_U32; x.bits = (uint32_t)v;
        } else if (!strcmp(p[1], "f32")) {
          if (np == 2) x.pct = 0;
          else if (np == 3 && !strcmp(p[2], "pct")) x.pct = 1;
          else return 0;
          if (!pn_drs_off(p[0], &x.off, 4, 0xffff, 0)) return 0;
          x.kind = DRS_API_SCALE; scale++;
        } else return 0;
        for (unsigned i = 0; i < r->nfields; i++) if (r->fields[i].off == x.off) return 0;
        r->fields[r->nfields++] = x;
      }
    } else if (!strcmp(key, "check")) {
      if (have_check || !*val) return 0;
      have_check = 1;
      char *p[DRS_API_MAX_CHECKS + 1] = {0}; int np = 0; char *q = (char *)val;
      for (;;) { if (np > DRS_API_MAX_CHECKS) return 0; p[np++] = q; char *c = strchr(q, ':'); if (!c) break; *c = 0; q = c + 1; }
      uint32_t off = 0, w = 0;
      if (np < 2 || !pn_drs_off(p[0], &off, 4, UINT32_MAX, 1)) return 0;
      for (int i = 1; i < np; i++) {
        if (r->nchecks == DRS_API_MAX_CHECKS || !pn_drs_word(p[i], &w)) return 0;
        uint64_t a = (uint64_t)off + (uint64_t)(i - 1) * 4;
        if (a > UINT32_MAX) return 0;
        r->checks[r->nchecks++] = (pn_drs_check_t){(uint32_t)a, w};
      }
    } else if (!strcmp(key, "patch")) {
      if (have_patch || !*val) return 0;
      have_patch = 1;
      char *psave = NULL;
      for (char *e = strtok_r((char *)val, "|", &psave); e; e = strtok_r(NULL, "|", &psave)) {
        if (r->npatches == DRS_API_MAX_PATCHES) return 0;
        char *c1 = strchr(e, ':'); if (!c1) return 0; *c1 = 0;
        char *c2 = strchr(c1 + 1, ':'); if (!c2) return 0; *c2 = 0;
        if (strchr(c2 + 1, ':')) return 0;
        pn_drs_patch_t x = {0};
        if (!pn_drs_off(e, &x.off, 4, UINT32_MAX, 1) || !pn_drs_word(c1 + 1, &x.from) || !pn_drs_word(c2 + 1, &x.to) || x.from == x.to) return 0;
        r->patches[r->npatches++] = x;
      }
    } else return 0;
  }
  return have_state && have_fields && scale == 1;
}
// Parse a DM_DRS_API_ROWS string for one main build ID. Returns 1 with *out filled, 0 when no row names build, -1 when the list is malformed.
static inline int pn_drs_api_parse(const char *list, const char *build, pn_drs_api_row_t *out) {
  pn_drs_api_row_t found; memset(&found, 0, sizeof found);
  int have = 0;
  if (!list || !*list) { memset(out, 0, sizeof *out); return 0; }
  char buf[8192];
  if (strlen(list) >= sizeof buf || strlen(list) > DRS_API_MAX_ROWS * (DRS_API_SPEC + 160)) { memset(out, 0, sizeof *out); return -1; }
  strcpy(buf, list);
  char seen[DRS_API_MAX_ROWS][33]; unsigned nseen = 0;
  char *save = NULL;
  for (char *row = strtok_r(buf, ";", &save); row; row = strtok_r(NULL, ";", &save)) {
    char *f[4], *p = row;
    for (unsigned i = 0; i < 4; i++) {
      f[i] = p;
      char *comma = strchr(p, ',');
      if (i < 3) { if (!comma) return -1; *comma = 0; p = comma + 1; }
      else if (comma) return -1;
    }
    size_t bn = strlen(f[0]);
    if (bn != 32 || f[0][strspn(f[0], "0123456789abcdef")]) return -1;
    for (unsigned i = 0; i < nseen; i++) if (!strcmp(seen[i], f[0])) return -1;
    if (nseen == DRS_API_MAX_ROWS) return -1;
    strcpy(seen[nseen++], f[0]);
    pn_drs_api_row_t r; memset(&r, 0, sizeof r);
    memcpy(r.build, f[0], bn + 1);
    size_t kn = strlen(f[1]);
    if (!kn || kn >= sizeof r.kind || f[1][strspn(f[1], "abcdefghijklmnopqrstuvwxyz0123456789_")]) return -1;
    memcpy(r.kind, f[1], kn + 1);
    size_t sn = strlen(f[2]);
    if (!sn || sn >= sizeof r.spec || f[2][strspn(f[2], "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789@_.:=+-|&/")]) return -1;
    memcpy(r.spec, f[2], sn + 1);
    size_t wn = strlen(f[3]);
    if (!wn || wn >= sizeof r.what || f[3][strspn(f[3], "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789 ._/()'+:-")]) return -1;
    memcpy(r.what, f[3], wn + 1);
    if (!strcmp(r.kind, "state") && !pn_drs_parse_state(&r)) return -1;
    if (build && !strcmp(r.build, build)) { found = r; have = 1; }
  }
  *out = found;
  return have;
}
#endif
