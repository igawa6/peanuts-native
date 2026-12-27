// pn_ocw.c's parts without the host: the config, the image, the handshake.
//   clang -O1 -g -Wall -Wextra -fsanitize=address,undefined -DPN_OCW_TEST -o t pn_ocw_test.c ../pn_ocw.c && ./t
#include "../pn_ocw.h"
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
static int fails, checks;
#define CHECK(c) do { checks++; if (!(c)) { fails++; printf("FAIL %d: %s\n", __LINE__, #c); } } while (0)
#define TOK "abcdefghijklmnopqrstuv"
static const char *conf(const char *s, struct ocw_conf *c) { size_t n = strlen(s); char *h = malloc(n ? n : 1); memcpy(h, s, n); const char *r = pn_ocw_conf_parse(h, n, c); free(h); return r; }   // no terminator: a read past the end is caught
int main(void) {
    struct ocw_conf c;
    CHECK(!conf("{\"domain\":\"server.opencourse.world\",\"token\":\"" TOK "\"}", &c) && !strcmp(c.host, "server.opencourse.world") && !strcmp(c.token, TOK));
    CHECK(!conf(" {\n \"token\" : \"" TOK "\",\n \"x\": 1, \"domain\" : \"a.b\" }\n", &c) && !strcmp(c.host, "a.b"));
    CHECK(!conf("{\"name\":\"domain\",\"domain\":\"a.b\",\"token\":\"" TOK "\"}", &c) && !strcmp(c.host, "a.b"));   // a value that reads as the key
    const char *bad[] = {"", "[]", "{", "{}", "{\"domain\":\"a.b\"}", "{\"token\":\"" TOK "\"}", "{\"domain\":\"\",\"token\":\"" TOK "\"}", "{\"domain\":\"a b\",\"token\":\"" TOK "\"}",
        "{\"domain\":\"a%s.b\",\"token\":\"" TOK "\"}", "{\"domain\":\"a.b\",\"token\":\"short\"}", "{\"domain\":\"a.b\",\"token\":\"" TOK "x\"}", "{\"domain\":\"a.b\",\"token\":\"abcdefghij\r\nlmnopqrstuv\"}",
        "{\"domain\":\"a.b\",\"token\":5}", "{\"domain\":\"a.b\",\"token\":\"abc", "{\"domain\":\"a.b\",\"token\":\"\\u0041bcdefghijklmnopq\"}", "{\"domain\":\"012345678901234567890123456789\",\"token\":\"" TOK "\"}"};
    for (unsigned i = 0; i < sizeof bad / sizeof *bad; i++) { const char *w = conf(bad[i], &c); if (!w) printf("accepted: %s\n", bad[i]); CHECK(w && !c.token[0] && !c.host[0]); }

    uint64_t size = 0x22cc307 + 30; uint8_t *m = calloc(1, size), *was = malloc(size);
    static const uint8_t w1[] = {0xff, 0xc3, 0x03, 0xd1, 0xea, 0x3b, 0x00, 0xfd}, w2[] = {0xff, 0x83, 0x06, 0xd1, 0xfc, 0x6f, 0x14, 0xa9};
    memcpy(m + 0x22cc307, "g%08x-%%.s.n.srv.nintendo.net", 30); memcpy(m + 0xfcab10, w1, 8); memcpy(m + 0x17b8020, w2, 8);
    m[0x17b8020] ^= 1; memcpy(was, m, size); CHECK(pn_ocw_image_apply(m, size, "a.b") == -1 && !memcmp(m, was, size)); m[0x17b8020] ^= 1;   // one place differs: nothing is written
    memcpy(was, m, size); CHECK(pn_ocw_image_apply(m, size - 1, "a.b") == -1 && pn_ocw_image_apply(m, size, "") == -1 && !memcmp(m, was, size));
    CHECK(!pn_ocw_image_apply(m, size, "server.opencourse.world") && !strcmp((char *)m + 0x22cc307, "server.opencourse.world"));
    CHECK(!memcmp(m + 0xfcab10, "\x00\x00\x80\x52\xc0\x03\x5f\xd6", 8) && !memcmp(m + 0x17b8020, "\x20\x00\x80\x52\xc0\x03\x5f\xd6", 8));
    CHECK(pn_ocw_image_apply(m, size, "a.b") == -1);   // not twice
    free(m); free(was);

#define HEAD "GET / HTTP/1.1\r\nHost: h\r\nUpgrade: websocket\r\nConnection: upgrade\r\nSec-WebSocket-Key: k\r\nSec-WebSocket-Version: 13\r\n"
    char *b = malloc(1024); strcpy(b, HEAD "Sec-WebSocket-Protocol: NEX\r\n\r\n");
    int n = pn_ocw_header_apply(b, 1024, TOK);
    CHECK(n == (int)strlen(b) && !strcmp(b, HEAD "NEX: " TOK "\r\nMod-Version: 0.3\r\nGame-Version: 3.0.3\r\n\r\n"));
    CHECK(pn_ocw_header_apply(b, 1024, TOK) == -1 && !strstr(b, TOK "\r\n" TOK));   // already done
    strcpy(b, HEAD "\r\n"); CHECK(pn_ocw_header_apply(b, 1024, TOK) == -1 && !strcmp(b, HEAD "\r\n"));
    strcpy(b, HEAD "Sec-WebSocket-Protocol: \r\n\r\n"); CHECK(pn_ocw_header_apply(b, 1024, TOK) == -1);
    strcpy(b, HEAD "Sec-WebSocket-Protocol: NEX\r\nX: y\r\n\r\n"); CHECK(pn_ocw_header_apply(b, 1024, TOK) == -1);   // a line more than 3.0.3 writes: left alone, not dropped
    memset(b, 'a', 1024); CHECK(pn_ocw_header_apply(b, 1024, TOK) == -1);
    memset(b, 'a', 960); strcpy(b + 960, "Sec-WebSocket-Protocol: NEX\r\n\r\n"); CHECK(pn_ocw_header_apply(b, 1024, TOK) == -1 && strlen(b) == 960 + 31);   // no room
    free(b);
    printf("%d checks, %d failed\n", checks, fails);
    return fails != 0;
}
