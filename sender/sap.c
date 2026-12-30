/* Builds the stream's SDP and sends it as a SAP packet. */
#include "sap.h"

#include <arpa/inet.h>
#include <stdio.h>
#include <string.h>
#include <sys/socket.h>
#include <unistd.h>

#define SAP_GROUP "239.255.255.255"
#define SAP_PORT 9875
#define SAP_HEADER_BYTES 24
#define SDP_BYTES 1024

/* Returns the SDP's length, or -1 if it does not fit in size bytes. */
static int build_sdp(char *sdp, size_t size, const struct sender_options *opt, const char *ip,
                     int locked) {
    int n = snprintf(sdp, size,
                     "v=0\r\no=- 1796393001 1796393001 IN IP4 %s\r\ns=%s\r\ni=2 channels: L, R\r\n"
                     "c=IN IP4 %s/32\r\nt=0 0\r\n"
                     "m=audio %d RTP/AVP 97\r\na=rtpmap:97 L24/48000/2\r\na=ptime:%g\r\n"
                     "a=sendonly\r\na=source-filter: incl IN IP4 %s %s\r\n",
                     ip, opt->name, opt->group, opt->port, opt->ptime_us / 1000.0, opt->group, ip);
    if (n < 0 || (size_t)n >= size)
        return -1;
    if (locked && opt->gm) {
        int m = snprintf(sdp + n, size - (size_t)n,
                         "a=ts-refclk:ptp=IEEE1588-2008:%s\r\na=mediaclk:direct=0\r\n", opt->gm);
        if (m < 0 || (size_t)m >= size - (size_t)n)
            return -1;
        n += m;
    }
    return n;
}

int check_sdp(const struct sender_options *opt, const char *ip) {
    char sdp[SDP_BYTES];
    if (build_sdp(sdp, sizeof sdp, opt, ip, 1) >= 0)
        return 0;
    fprintf(stderr, "--name, --group and --gm together are too long for the SDP\n");
    return -1;
}

void announce_sap(int sock, const struct sender_options *opt, const char *ip) {
    struct sockaddr_in to = {.sin_family = AF_INET, .sin_port = htons(SAP_PORT)};
    inet_pton(AF_INET, SAP_GROUP, &to.sin_addr);
    int locked = opt->locked_file && access(opt->locked_file, F_OK) == 0;
    char sdp[SDP_BYTES];
    int n = build_sdp(sdp, sizeof sdp, opt, ip, locked);
    unsigned char sap[SAP_HEADER_BYTES + SDP_BYTES] = {0x20, 0, 0x43, 0x43};
    if (n < 0)
        return;
    inet_pton(AF_INET, ip, sap + 4);
    memcpy(sap + 8, "application/sdp\0", 16);
    memcpy(sap + SAP_HEADER_BYTES, sdp, (size_t)n);
    sendto(sock, sap, SAP_HEADER_BYTES + (size_t)n, 0, (struct sockaddr *)&to, sizeof to);
}
