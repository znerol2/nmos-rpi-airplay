/* Opens the multicast or unicast socket and reads from it with recvmmsg. */
#define _GNU_SOURCE
#include "socket.h"

#include <arpa/inet.h>
#include <errno.h>
#include <stdio.h>
#include <sys/socket.h>
#include <sys/uio.h>

#include "filter.h"

/* Joins the group on the interface. With a source, it joins for that sender only, so the kernel
 * drops the others. */
static int join_group(int fd, const char *group, const char *iface, struct in_addr source) {
    if (source.s_addr == htonl(INADDR_ANY)) {
        struct ip_mreq m = {.imr_multiaddr.s_addr = inet_addr(group),
                            .imr_interface.s_addr = inet_addr(iface)};
        if (setsockopt(fd, IPPROTO_IP, IP_ADD_MEMBERSHIP, &m, sizeof m) == 0)
            return 0;
        perror("IP_ADD_MEMBERSHIP");
        return -1;
    }
    struct ip_mreq_source ms = {.imr_multiaddr.s_addr = inet_addr(group),
                                .imr_interface.s_addr = inet_addr(iface),
                                .imr_sourceaddr = source};
    if (setsockopt(fd, IPPROTO_IP, IP_ADD_SOURCE_MEMBERSHIP, &ms, sizeof ms) == 0)
        return 0;
    perror("IP_ADD_SOURCE_MEMBERSHIP");
    return -1;
}

static int set_receive_buffer(int fd, int rcvbuf) {
    if (setsockopt(fd, SOL_SOCKET, SO_RCVBUFFORCE, &rcvbuf, sizeof rcvbuf) < 0 &&
        setsockopt(fd, SOL_SOCKET, SO_RCVBUF, &rcvbuf, sizeof rcvbuf) < 0)
        perror("SO_RCVBUF");
    int got = 0;
    socklen_t len = sizeof got;
    getsockopt(fd, SOL_SOCKET, SO_RCVBUF, &got, &len);
    if (got < rcvbuf)
        fprintf(stderr,
                "socket buffer is %d bytes (asked %d; the kernel caps it at net.core.rmem_max)\n",
                got, rcvbuf);
    return got;
}

/* Binding to the group keeps other multicast out of this socket. */
static int bind_input(int fd, const char *group, int port) {
    struct sockaddr_in a = {.sin_family = AF_INET, .sin_port = htons(port)};
    a.sin_addr.s_addr = group ? inet_addr(group) : htonl(INADDR_ANY);
    if (bind(fd, (struct sockaddr *)&a, sizeof a) < 0) {
        perror("bind");
        return -1;
    }
    return 0;
}

static uint8_t buf[MAX_BATCH][PKT_MAX];
static struct sockaddr_in from[MAX_BATCH];
static struct iovec iov[MAX_BATCH];
static struct mmsghdr msgs[MAX_BATCH];

static void prepare_messages(void) {
    for (int i = 0; i < MAX_BATCH; i++) {
        iov[i].iov_base = buf[i];
        iov[i].iov_len = PKT_MAX;
        msgs[i].msg_hdr = (struct msghdr){.msg_name = &from[i],
                                          .msg_namelen = sizeof from[i],
                                          .msg_iov = &iov[i],
                                          .msg_iovlen = 1};
    }
}

int socket_open(const struct options *o, int *rcvbuf_got) {
    int fd = socket(AF_INET, SOCK_DGRAM, 0);
    if (fd < 0) {
        perror("socket");
        return -1;
    }
    int one = 1;
    setsockopt(fd, SOL_SOCKET, SO_REUSEADDR, &one, sizeof one);
    prepare_messages();
    *rcvbuf_got = set_receive_buffer(fd, o->rcvbuf);
    if (bind_input(fd, o->group, o->port) < 0)
        return -1;
    if (o->group && IN_MULTICAST(ntohl(inet_addr(o->group))) &&
        join_group(fd, o->group, o->iface, o->want.source) < 0)
        return -1;
    return fd;
}

static void filter_message(struct stats *s, int i, const struct stream_filter *want) {
    int len = (int)msgs[i].msg_len;
    if (msgs[i].msg_hdr.msg_flags & MSG_TRUNC)
        filter_truncated(s, buf[i], len, want);
    else
        filter_datagram(s, buf[i], len, &from[i], want);
}

int socket_drain(int fd, int batch, struct stats *s, const struct stream_filter *want) {
    int total = 0;
    for (;;) {
        int n = recvmmsg(fd, msgs, batch, MSG_DONTWAIT, NULL);
        if (n < 0) {
            if (errno == EAGAIN || errno == EWOULDBLOCK || errno == EINTR)
                break;
            perror("recvmmsg");
            return -1;
        }
        if (n == 0)
            break;
        s->calls++;
        for (int i = 0; i < n; i++)
            filter_message(s, i, want);
        total += n;
        if (n < batch)
            break;
    }
    return total;
}
