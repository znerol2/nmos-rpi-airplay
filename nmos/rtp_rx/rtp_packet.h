/* RTP packet checks for the receiver: where the audio sits in a packet, and whether a packet belongs
 * to the stream the receiver was told to play.
 *
 * The fixed RTP header (RFC 3550) is 12 bytes, but a sender may add contributing sources (CSRC),
 * a header extension and padding. The audio starts after the first two and ends before the
 * padding, so the receiver reads those fields instead of assuming 12 bytes.
 */
#ifndef RTP_PACKET_H
#define RTP_PACKET_H

#include <netinet/in.h>
#include <stdint.h>

#define RTP_FIXED_HEADER 12

struct rtp_packet {
    uint16_t seq;
    uint8_t payload_type;
    uint32_t ssrc;
    const uint8_t *payload;
    int payload_len;
};

/* What the receiver plays: packets from this sender, of this payload type and payload size. */
struct stream_filter {
    struct in_addr source; /* INADDR_ANY: any sender */
    int payload_type;      /* -1: any type */
    int payload_bytes;     /* 0: any size */
};

/* Bytes before the payload, or -1 when the extension header runs past the end. */
static inline int rtp_header_len(const uint8_t *pkt, int len) {
    int csrc_count = pkt[0] & 0x0F;
    int header_len = RTP_FIXED_HEADER + 4 * csrc_count;
    int has_extension = pkt[0] & 0x10;
    if (!has_extension)
        return header_len;
    if (len < header_len + 4)
        return -1;
    int extension_words = (pkt[header_len + 2] << 8) | pkt[header_len + 3];
    return header_len + 4 + 4 * extension_words;
}

/* The last byte of a padded packet counts the padding bytes, itself included, so a count of 0
 * is malformed: it returns -1. */
static inline int rtp_padding_len(const uint8_t *pkt, int len) {
    if (!(pkt[0] & 0x20))
        return 0;
    return pkt[len - 1] ? pkt[len - 1] : -1;
}

/* Fills *out and returns 0, or returns -1 when the packet isn't RTP version 2 or its header
 * lengths don't fit in it. */
static inline int rtp_parse(const uint8_t *pkt, int len, struct rtp_packet *out) {
    if (len < RTP_FIXED_HEADER || (pkt[0] >> 6) != 2)
        return -1;
    int header_len = rtp_header_len(pkt, len);
    if (header_len < 0)
        return -1;
    int padding_len = rtp_padding_len(pkt, len);
    int payload_len = len - header_len - padding_len;
    if (padding_len < 0 || payload_len < 0)
        return -1;
    out->seq = (uint16_t)((pkt[2] << 8) | pkt[3]);
    out->payload_type = pkt[1] & 0x7F;
    out->ssrc =
        ((uint32_t)pkt[8] << 24) | ((uint32_t)pkt[9] << 16) | ((uint32_t)pkt[10] << 8) | pkt[11];
    out->payload = pkt + header_len;
    out->payload_len = payload_len;
    return 0;
}

/* INADDR_ANY accepts every sender. */
static inline int rtp_from_source(const struct sockaddr_in *from, struct in_addr source) {
    return source.s_addr == htonl(INADDR_ANY) || from->sin_addr.s_addr == source.s_addr;
}

/* A negative payload type accepts every type. */
static inline int rtp_payload_type_ok(const struct rtp_packet *pkt, int payload_type) {
    return payload_type < 0 || pkt->payload_type == payload_type;
}

#endif
