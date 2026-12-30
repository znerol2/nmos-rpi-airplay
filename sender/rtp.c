/* Opens the sender's RTP socket and finds the address to send from. */
#include "rtp.h"

#include <arpa/inet.h>
#include <ifaddrs.h>
#include <stdio.h>
#include <string.h>
#include <unistd.h>

int find_link_local_ip(char *out, size_t n) {
    struct ifaddrs *list, *p;
    if (getifaddrs(&list))
        return -1;
    for (p = list; p; p = p->ifa_next) {
        if (!p->ifa_addr || p->ifa_addr->sa_family != AF_INET)
            continue;
        char ip[32];
        inet_ntop(AF_INET, &((struct sockaddr_in *)p->ifa_addr)->sin_addr, ip, sizeof ip);
        if (strncmp(ip, "169.254.", 8) == 0) {
            snprintf(out, n, "%s", ip);
            freeifaddrs(list);
            return 0;
        }
    }
    freeifaddrs(list);
    return -1;
}

int open_media_socket(const char *ip, struct sockaddr_in *source) {
    struct sockaddr_in local = {.sin_family = AF_INET};
    if (inet_pton(AF_INET, ip, &local.sin_addr) != 1 ||
        local.sin_addr.s_addr == htonl(INADDR_ANY)) {
        fprintf(stderr, "bad interface address %s: give the address of one interface\n", ip);
        return -1;
    }
    int s = socket(AF_INET, SOCK_DGRAM, 0);
    if (s < 0) {
        perror("RTP socket");
        return -1;
    }
    int ttl = 16, tos = 34 << 2, loop = 0;
    setsockopt(s, IPPROTO_IP, IP_MULTICAST_TTL, &ttl, sizeof ttl);
    setsockopt(s, IPPROTO_IP, IP_MULTICAST_LOOP, &loop, sizeof loop);
    setsockopt(s, IPPROTO_IP, IP_MULTICAST_IF, &local.sin_addr, sizeof local.sin_addr);
    setsockopt(s, IPPROTO_IP, IP_TOS, &tos, sizeof tos);
    socklen_t size = sizeof *source;
    if (bind(s, (struct sockaddr *)&local, sizeof local) ||
        getsockname(s, (struct sockaddr *)source, &size)) {
        perror("RTP socket on the interface address");
        close(s);
        return -1;
    }
    return s;
}
