/* Drops what is not the wanted stream, counts it, and passes the rest to the reorder buffer. */
#include "filter.h"

#include <stdio.h>

#include "reorder.h"

static void count_bad(struct stats *s, const uint8_t *d, int len, int payload_bytes) {
    s->bad++;
    if (s->bad_reported)
        return;
    if (len > 0)
        fprintf(stderr,
                "bad packet: %d bytes, first byte 0x%02x (expected payload: %d bytes, 0 = any)\n",
                len, d[0], payload_bytes);
    else
        fprintf(stderr, "bad packet: empty (expected payload: %d bytes, 0 = any)\n", payload_bytes);
    s->bad_reported = 1;
}

/* A datagram that did not fit the buffer would play as a cut packet, so it only counts as bad. */
void filter_truncated(struct stats *s, const uint8_t *d, int len,
                      const struct stream_filter *want) {
    s->pkts++;
    s->bytes += len;
    count_bad(s, d, len, want->payload_bytes);
}

void filter_datagram(struct stats *s, const uint8_t *d, int len, const struct sockaddr_in *from,
                     const struct stream_filter *want) {
    s->pkts++;
    s->bytes += len;
    if (!rtp_from_source(from, want->source)) {
        s->src_drop++;
        return;
    }
    struct rtp_packet pkt;
    if (rtp_parse(d, len, &pkt) < 0) {
        count_bad(s, d, len, want->payload_bytes);
        return;
    }
    /* The type comes before the size: another type may well have another size. */
    if (!rtp_payload_type_ok(&pkt, want->payload_type)) {
        s->pt_drop++;
        return;
    }
    if (pkt.payload_len < 6 || (want->payload_bytes && pkt.payload_len != want->payload_bytes)) {
        count_bad(s, d, len, want->payload_bytes);
        return;
    }
    reorder_accept(s, &pkt);
}
