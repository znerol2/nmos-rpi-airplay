/* Checks each received datagram against the stream filter and passes the packets that match. */
#ifndef RTP_RX_FILTER_H
#define RTP_RX_FILTER_H

#include <netinet/in.h>

#include "common.h"
#include "rtp_packet.h"

/* Counts the datagram, and plays it unless it is from another sender, of another payload type or
 * malformed. */
void filter_datagram(struct stats *s, const uint8_t *d, int len, const struct sockaddr_in *from,
                     const struct stream_filter *want);

/* Counts a datagram that did not fit the receive buffer as bad, without parsing it. */
void filter_truncated(struct stats *s, const uint8_t *d, int len, const struct stream_filter *want);

#endif
