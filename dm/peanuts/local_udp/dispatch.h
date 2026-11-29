#pragma once
#include "socket.h"

/* Scoped to SDK socket hooks. A configured co-op node keeps its original
 * functions. Only an opted-in title without a node uses the private table. */
extern char pn_udp_tag;
static inline coop_node *pn_socket_backend(void) {
    coop_node *node = dm_coop_node();
    if (node || !pn_udp_enabled()) return node;
    return (coop_node *)&pn_udp_tag;
}
static inline int pn_socket_result(long result) {
    if (result >= 0) return (int)result;
    dm_sk_seterr((int)-result);
    return -1;
}
static inline int pn_socket_socket(coop_node *node, int family, int type, int protocol) {
    if (node == (coop_node *)&pn_udp_tag) return pn_udp_socket(family,type,protocol);
    return coop_vnet_socket(node,family,type,protocol);
}
static inline int pn_socket_is(coop_node *node, int fd) {
    if (node == (coop_node *)&pn_udp_tag) return pn_udp_valid(fd);
    return coop_vnet_is(node,fd);
}
static inline int pn_socket_bind(coop_node *node, int fd, const void *a, unsigned n) {
    if (node == (coop_node *)&pn_udp_tag) return pn_udp_bind(fd,a,n);
    return coop_vnet_bind(node,fd,a,n);
}
static inline int pn_socket_getsockname(coop_node *node, int fd, void *a, unsigned *n) {
    if (node == (coop_node *)&pn_udp_tag) return pn_udp_name(fd,a,n);
    return coop_vnet_getsockname(node,fd,a,n);
}
static inline int pn_socket_close(coop_node *node, int fd) {
    if (node == (coop_node *)&pn_udp_tag) return pn_udp_close(fd);
    return coop_vnet_close(node,fd);
}
static inline int pn_socket_fcntl(coop_node *node, int fd, int cmd, int arg) {
    if (node == (coop_node *)&pn_udp_tag) return pn_udp_fcntl(fd,cmd,arg);
    return coop_vnet_fcntl(node,fd,cmd,arg);
}
static inline long pn_socket_sendto(coop_node *node, int fd, const void *b, size_t n, int f, const void *a, unsigned al) {
    if (node == (coop_node *)&pn_udp_tag) return pn_udp_send(fd,b,n,f,a,al);
    return coop_vnet_sendto(node,fd,b,n,f,a,al);
}
static inline long pn_socket_recvfrom(coop_node *node, int fd, void *b, size_t n, int f, void *a, unsigned *al) {
    if (node == (coop_node *)&pn_udp_tag) return pn_udp_recv(fd,b,n,f,a,al);
    return coop_vnet_recvfrom(node,fd,b,n,f,a,al);
}
static inline int pn_socket_setsockopt(coop_node *node, int fd, int l, int o, const void *v, unsigned n) {
    if (node == (coop_node *)&pn_udp_tag) return pn_udp_option(fd,l,o,(void *)v,&n,1);
    return coop_vnet_setsockopt(node,fd,l,o,v,n);
}
static inline int pn_socket_getsockopt(coop_node *node, int fd, int l, int o, void *v, unsigned *n) {
    if (node == (coop_node *)&pn_udp_tag) return pn_udp_option(fd,l,o,v,n,0);
    return coop_vnet_getsockopt(node,fd,l,o,v,n);
}
static inline int pn_socket_poll(coop_node *node, coop_pollfd *fds, size_t n, int ms) {
    if (node == (coop_node *)&pn_udp_tag) return pn_udp_poll(fds,n);
    return coop_vnet_poll(node,fds,n,ms);
}
static inline int pn_socket_valid(int fd) {
    if (fd < COOP_FD_BASE) return 0;
    coop_node *node = pn_socket_backend();
    return node && pn_socket_is(node,fd);
}
#undef DM_COOP_FD_MAX
#if NX_COOP_VENDOR
#define DM_COOP_FD_MAX ((COOP_FD_MAX > PN_UDP_COUNT) ? COOP_FD_MAX : PN_UDP_COUNT)
#else
#define DM_COOP_FD_MAX PN_UDP_COUNT
#endif
#define dm_coop_node() pn_socket_backend()
#define dm_coop_vfd(fd) pn_socket_valid(fd)
#define dm_coop_ret(result) pn_socket_result(result)
#undef coop_vnet_socket
#define coop_vnet_socket pn_socket_socket
#undef coop_vnet_is
#define coop_vnet_is pn_socket_is
#undef coop_vnet_bind
#define coop_vnet_bind pn_socket_bind
#undef coop_vnet_getsockname
#define coop_vnet_getsockname pn_socket_getsockname
#undef coop_vnet_close
#define coop_vnet_close pn_socket_close
#undef coop_vnet_fcntl
#define coop_vnet_fcntl pn_socket_fcntl
#undef coop_vnet_sendto
#define coop_vnet_sendto pn_socket_sendto
#undef coop_vnet_recvfrom
#define coop_vnet_recvfrom pn_socket_recvfrom
#undef coop_vnet_setsockopt
#define coop_vnet_setsockopt pn_socket_setsockopt
#undef coop_vnet_getsockopt
#define coop_vnet_getsockopt pn_socket_getsockopt
#undef coop_vnet_poll
#define coop_vnet_poll pn_socket_poll
