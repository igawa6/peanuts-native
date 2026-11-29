#include "hle.h"
#include "hle_coop.h"
#include "socket.h"
#include <errno.h>
#include <pthread.h>
#include <poll.h>
#include <sys/socket.h>
#include <sys/uio.h>
#include <unistd.h>
#include <fcntl.h>
#include <strings.h>

/* Each guest UDP endpoint receives through an anonymous local datagram pair.
 * The port map belongs to this game process and has no network interface. */
struct local_endpoint {
    int used, rx, tx, flags, broadcast, reuse, sends;
    unsigned port;
};
static struct local_endpoint endpoints[PN_UDP_COUNT];
static pthread_mutex_t local_lock = PTHREAD_MUTEX_INITIALIZER;
static unsigned next_ephemeral = 49152;

int pn_udp_enabled(void) {
    static const struct { const char *title, *main; } builds[] = {
#ifdef PN_UDP_TEST_PROFILE
        {"0100000000000001","0123456789abcdef0123456789abcdef"},
#else
#include "local_udp_profiles.inc"
#endif
        {NULL,NULL}
    };
    for (size_t i=0; builds[i].title; ++i)
        if (!strcmp(DM_GAME_ID,builds[i].title) && !strncasecmp(dm_main_build(),builds[i].main,32)) return 1;
    return 0;
}
static struct local_endpoint *endpoint(int fd) {
    if (fd < COOP_FD_BASE || fd >= COOP_FD_BASE + PN_UDP_COUNT) return NULL;
    struct local_endpoint *p = endpoints + (fd - COOP_FD_BASE);
    return p->used ? p : NULL;
}
int pn_udp_valid(int fd) {
    pthread_mutex_lock(&local_lock);
    int valid = endpoint(fd) != NULL;
    pthread_mutex_unlock(&local_lock);
    return valid;
}
static int local_error(void) {
    switch (errno) {
    case EAGAIN: return -35;
    case EINTR: return -4;
    case ENOBUFS: return -55;
    case EMSGSIZE: return -40;
    case EBADF: return -9;
    case ENOMEM: return -12;
    case EMFILE: return -24;
    default: return -22;
    }
}
int pn_udp_socket(int family, int type, int proto) {
    LOG("in-process UDP socket family=%d type=%d proto=%d", family, type, proto);
    if (family != 2) return -47;
    if ((type & 255) != 2 || (proto != 0 && proto != 17)) return -43;
    pthread_mutex_lock(&local_lock);
    int result = -24;
    for (int i = 0; i < PN_UDP_COUNT; i++) {
        if (endpoints[i].used) continue;
        int pair[2];
        if (socketpair(AF_UNIX, SOCK_DGRAM | SOCK_CLOEXEC, 0, pair) < 0) {
            result = local_error(); break;
        }
        endpoints[i] = (struct local_endpoint){.used=1,.rx=pair[0],.tx=pair[1],
                                               .flags=(type & 0x20000000) ? 4 : 0};
        result = COOP_FD_BASE + i;
        break;
    }
    pthread_mutex_unlock(&local_lock);
    return result;
}
static struct local_endpoint *listener(unsigned port) {
    for (int i = 0; i < PN_UDP_COUNT; i++)
        if (endpoints[i].used && endpoints[i].port == port && port) return endpoints+i;
    return NULL;
}
static unsigned ephemeral(void) {
    for (;;) {
        unsigned port = next_ephemeral++;
        if (next_ephemeral > 65535) next_ephemeral = 49152;
        if (!listener(port)) return port;
    }
}
static int local_address(const unsigned char *a, unsigned n) {
    if (!a || n < 8 || a[1] != 2) return -47;
    if (a[4] != 127 && (a[4] | a[5] | a[6] | a[7]) != 0) return -51;
    return (a[2] << 8) | a[3];
}
static void write_address(void *address, unsigned *length, unsigned port) {
    unsigned char sa[16] = {16, 2, port >> 8, port & 255, 127, 0, 0, 1};
    unsigned n = *length < sizeof(sa) ? *length : sizeof(sa);
    memcpy(address, sa, n);
    *length = sizeof(sa);
}
int pn_udp_bind(int fd, const void *a, unsigned n) {
    int port = local_address(a,n);
    if (port < 0) return port;
    pthread_mutex_lock(&local_lock);
    struct local_endpoint *p = endpoint(fd);
    int result = !p ? -9 : p->port ? -22 : listener(port) ? -48 : 0;
    if (!result) {
        p->port = port ? (unsigned)port : ephemeral();
        LOG("in-process UDP bind fd=%d port=%u", fd,p->port);
    }
    pthread_mutex_unlock(&local_lock);
    return result;
}
int pn_udp_name(int fd, void *a, unsigned *n) {
    if (!a || !n) return -14;
    pthread_mutex_lock(&local_lock);
    struct local_endpoint *p = endpoint(fd);
    if (p) write_address(a,n,p->port);
    pthread_mutex_unlock(&local_lock);
    return p ? 0 : -9;
}
int pn_udp_close(int fd) {
    pthread_mutex_lock(&local_lock);
    struct local_endpoint *p = endpoint(fd);
    if (p) {
        shutdown(p->rx,SHUT_RDWR);
        close(p->rx); close(p->tx);
        *p = (struct local_endpoint){0};
    }
    pthread_mutex_unlock(&local_lock);
    return p ? 0 : -9;
}
int pn_udp_fcntl(int fd, int cmd, int arg) {
    pthread_mutex_lock(&local_lock);
    struct local_endpoint *p = endpoint(fd);
    int result = -9;
    if (p) {
        switch(cmd) {
        case 1: case 2: result=0; break;
        case 3: result=p->flags; break;
        case 4: p->flags=arg; result=0; break;
        default: result=-22;
        }
    }
    pthread_mutex_unlock(&local_lock);
    return result;
}
int pn_udp_option(int fd,int level,int opt,void *v,unsigned *len,int set) {
    if (!v || !len) return -14;
    pthread_mutex_lock(&local_lock);
    struct local_endpoint *p = endpoint(fd);
    int result = -9;
    if (p && level == 0xffff) {
        result = 0;
        int *value = opt == 0x20 ? &p->broadcast : opt == 4 ? &p->reuse : NULL;
        if (value) {
            if (*len < sizeof(int)) result=-22;
            else if (set) memcpy(value,v,sizeof(int));
            else { memcpy(v,value,sizeof(int)); *len=sizeof(int); }
        } else if (opt == 0x1007 || opt == 0x1008) {
            if (set || *len < sizeof(int)) result=-22;
            else { int val = opt == 0x1007 ? 0 : 2; memcpy(v,&val,sizeof(val)); *len=sizeof(val); }
        } else {
            int sysopt, native;
            switch(opt) {
            case 0x1001: sysopt=SO_SNDBUF; native=p->tx; break;
            case 0x1002: sysopt=SO_RCVBUF; native=p->rx; break;
            case 0x1005: sysopt=SO_SNDTIMEO; native=p->tx; break;
            case 0x1006: sysopt=SO_RCVTIMEO; native=p->rx; break;
            default: sysopt=0; native=-1; result=-42;
            }
            if (!result && (set ? setsockopt(native,SOL_SOCKET,sysopt,v,*len) :
                            getsockopt(native,SOL_SOCKET,sysopt,v,len)) < 0) result=local_error();
        }
    } else if (p) result=-42;
    pthread_mutex_unlock(&local_lock);
    return result;
}
long pn_udp_send(int fd,const void *buf,size_t n,int flags,const void *a,unsigned len) {
    if (n > 65507) return -40;
    if (!a) return -39;
    int port = local_address(a,len);
    if (port < 0) return port;
    pthread_mutex_lock(&local_lock);
    struct local_endpoint *p = endpoint(fd);
    long result = -9;
    if (p) {
        if (!p->port) p->port = ephemeral();
        struct local_endpoint *dest = listener(port);
        result = n;
        if (dest) {
            uint16_t from = p->port;
            struct iovec parts[] = {{&from,sizeof(from)},{(void *)buf,n}};
            struct msghdr msg = {.msg_iov=parts,.msg_iovlen=2};
            if (sendmsg(dest->tx,&msg,MSG_DONTWAIT | MSG_NOSIGNAL) < 0) result=local_error();
        }
        if (p->sends < 4) {
            LOG("in-process UDP datagram %u to %d, listener=%d bytes=%ld",p->port,port,!!dest,result);
            p->sends++;
        }
    }
    pthread_mutex_unlock(&local_lock);
    return result;
}
long pn_udp_recv(int fd,void *buf,size_t n,int flags,void *a,unsigned *len) {
    if (a && !len) return -14;
    pthread_mutex_lock(&local_lock);
    struct local_endpoint *p=endpoint(fd);
    int native=p ? fcntl(p->rx,F_DUPFD_CLOEXEC,0) : -1;
    int options=(flags & 2 ? MSG_PEEK : 0) |
        ((flags & 0x80) || (p && (p->flags & (4|0x800))) ? MSG_DONTWAIT : 0);
    int error = p ? local_error() : -9;
    pthread_mutex_unlock(&local_lock);
    if (native < 0) return error;
    uint16_t from=0;
    struct iovec parts[]={{&from,sizeof(from)},{buf,n}};
    struct msghdr msg={.msg_iov=parts,.msg_iovlen=2};
    long result=recvmsg(native,&msg,options | MSG_DONTWAIT);
    if (result < 0 && errno == EAGAIN && !(options & MSG_DONTWAIT)) {
        dm_thread_native_wait(1);
        result=recvmsg(native,&msg,options);
        int recv_error=errno;
        dm_thread_native_wait(0);
        errno=recv_error;
    }
    if (result < 0) result=local_error();
    else if (result >= (long)sizeof(from)) {
        result-=sizeof(from);
        if (a) write_address(a,len,from);
    } else result=0;
    close(native);
    return result;
}
int pn_udp_poll(coop_pollfd *fds,size_t count) {
    if (count>64) return -22;
    struct pollfd native[64];
    pthread_mutex_lock(&local_lock);
    for (size_t i=0;i<count;i++) {
        struct local_endpoint *p=endpoint(fds[i].fd);
        native[i]=(struct pollfd){.fd=p?p->rx:-1,.events=fds[i].events};
        fds[i].revents=!p && fds[i].fd>=0 ? POLLNVAL : 0;
    }
    int result=poll(native,count,0);
    if (result<0) result=local_error();
    else {
        result=0;
        for(size_t i=0;i<count;i++) {
            fds[i].revents |= native[i].revents;
            result += fds[i].revents != 0;
        }
    }
    pthread_mutex_unlock(&local_lock);
    return result;
}

_Alignas(max_align_t) char pn_udp_tag;
