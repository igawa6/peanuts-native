#pragma once
#define PN_UDP_COUNT 32
int pn_udp_enabled(void);
int pn_udp_valid(int fd);
int pn_udp_socket(int domain, int type, int protocol);
int pn_udp_bind(int fd, const void *address, unsigned length);
int pn_udp_name(int fd, void *address, unsigned *length);
int pn_udp_close(int fd);
int pn_udp_fcntl(int fd, int cmd, int arg);
int pn_udp_option(int fd, int level, int opt, void *value, unsigned *len, int set);
long pn_udp_send(int fd, const void *buf, size_t n, int flags, const void *addr, unsigned len);
long pn_udp_recv(int fd, void *buf, size_t n, int flags, void *addr, unsigned *len);
int pn_udp_poll(coop_pollfd *fds, size_t count);
