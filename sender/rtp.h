/* The sender's RTP side: the media socket, the source address and the packet header. */
#ifndef SENDER_RTP_H
#define SENDER_RTP_H

#include <netinet/in.h>
#include <stddef.h>
#include <sys/socket.h>

#include "shared.h"

#define RTP_HEADER_BYTES 12
#define RTP_PAYLOAD_TYPE 97
#define MAX_FRAMES_PER_PKT 48
#define BYTES_PER_L24_FRAME 6

/* Copies the first link-local address of the host into out. Returns -1 if there is none. */
int find_link_local_ip(char *out, size_t n);

/* Binding to the interface address fixes the source address and port before the first packet.
 * An unbound socket, or one bound to 0.0.0.0, gets them from the kernel at the first send and can
 * report a wildcard. Returns the socket, or -1 after printing the reason. */
int open_media_socket(const char *ip, struct sockaddr_in *source);

static inline void rtp_write_header(unsigned char *pkt, uint16_t seq, uint32_t ts, uint32_t ssrc) {
    pkt[0] = 0x80;
    pkt[1] = RTP_PAYLOAD_TYPE;
    pkt[2] = (unsigned char)(seq >> 8);
    pkt[3] = (unsigned char)seq;
    pkt[4] = (unsigned char)(ts >> 24);
    pkt[5] = (unsigned char)(ts >> 16);
    pkt[6] = (unsigned char)(ts >> 8);
    pkt[7] = (unsigned char)ts;
    pkt[8] = (unsigned char)(ssrc >> 24);
    pkt[9] = (unsigned char)(ssrc >> 16);
    pkt[10] = (unsigned char)(ssrc >> 8);
    pkt[11] = (unsigned char)ssrc;
}

/* Sends the packet and counts the send as accepted or failed. */
static inline void send_rtp(int s, unsigned char *pkt, size_t size, const struct sockaddr_in *dst) {
    ssize_t result = sendto(s, pkt, size, 0, (const struct sockaddr *)dst, sizeof *dst);
    pthread_mutex_lock(&sender_lock);
    shared.send_attempts++;
    if (result < 0)
        shared.send_errors++;
    else
        shared.packets_sent++;
    pthread_mutex_unlock(&sender_lock);
}

#endif
