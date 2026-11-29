/* Android generic-host test. Link this file with local_udp/socket.c using the
 * generic host's generated headers and NX_COOP_VENDOR=0. */
#include "dm.h"
#include "hle_coop.h"
#include "dispatch.h"
#include <assert.h>
#include <sys/time.h>

__thread _Atomic int dm_host_work;
dm_game_profile_t g_profile;
static module_t main_module;
module_t *g_mod = &main_module;
int g_nmod = 1;
static int last_error;
static int native_wait_depth, native_wait_calls;
void dm_thread_native_wait(int entering) {
    assert(entering ? native_wait_depth == 0 : native_wait_depth == 1);
    native_wait_depth += entering ? 1 : -1;
    native_wait_calls++;
}
void dm_sk_seterr(int error) { last_error = error; }
int dm_sk_geterr(void) { return last_error; }

int main(void) {
    static const struct { const char *title, *main; } profiles[] = {
#ifdef PN_UDP_TEST_PROFILE
        {"0100000000000001","0123456789abcdef0123456789abcdef"},
#else
#include "local_udp_profiles.inc"
#endif
    };
    assert(sizeof(profiles) / sizeof(profiles[0]) > 0);
    strcpy(main_module.name, "main");
    strcpy(main_module.build_id, profiles[0].main);
    strcpy(g_profile.id, "0000000000000000");
    assert(!pn_socket_backend());
    strcpy(g_profile.id, profiles[0].title);
    strcpy(main_module.build_id, "00000000000000000000000000000000");
    assert(!pn_socket_backend());
    strcpy(main_module.build_id, profiles[0].main);
    coop_node *node = pn_socket_backend();
    assert(node);
    int server = pn_socket_socket(node,2,2,17);
    int client = pn_socket_socket(node,2,2,0);
    assert(server >= 0 && client >= 0 && server != client);
    unsigned char address[16] = {16,2}, sender[16] = {0};
    unsigned length = sizeof(address);
    assert(pn_socket_bind(node,server,address,length) == 0);
    assert(pn_socket_getsockname(node,server,address,&length) == 0);
    assert(address[2] || address[3]);
    char buf[16] = {0};
    assert(pn_socket_fcntl(node,server,4,4) == 0);
    assert(pn_socket_recvfrom(node,server,buf,sizeof(buf),0,NULL,NULL) == -35);
    assert(pn_socket_sendto(node,client,"story",5,0,address,length) == 5);
    coop_pollfd fd = {.fd=server,.events=1};
    assert(pn_socket_poll(node,&fd,1,0) == 1 && (fd.revents & 1));
    assert(pn_socket_recvfrom(node,server,buf,sizeof(buf),0,sender,&length) == 5);
    assert(!memcmp(buf,"story",5) && sender[4] == 127);
    assert(pn_socket_sendto(node,server,"ready",5,0,sender,length) == 5);
    assert(pn_socket_recvfrom(node,client,buf,sizeof(buf),0,NULL,NULL) == 5);
    assert(!memcmp(buf,"ready",5));
    assert(native_wait_calls == 0);
    const struct timeval timeout = {0, 10000};
    assert(pn_socket_setsockopt(node,server,0xffff,0x1006,&timeout,sizeof(timeout)) == 0);
    assert(pn_socket_fcntl(node,server,4,0) == 0);
    assert(pn_socket_recvfrom(node,server,buf,sizeof(buf),0,NULL,NULL) == -35);
    assert(native_wait_calls == 2 && native_wait_depth == 0);
    address[4] = 192;
    assert(pn_socket_sendto(node,client,"x",1,0,address,length) < 0);
    assert(pn_socket_close(node,client) == 0 && !pn_socket_valid(client));
    assert(pn_socket_close(node,server) == 0 && !pn_socket_valid(server));
    puts("Passed: matching title and build, two exclusions, local round-trip, poll, blocking wait, close");
}
