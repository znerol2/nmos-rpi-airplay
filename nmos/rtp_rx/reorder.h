/* Puts packets of one sender back in sequence order and turns lost packets into silence. */
#ifndef RTP_RX_REORDER_H
#define RTP_RX_REORDER_H

#include "common.h"
#include "rtp_packet.h"

/* Packets that arrive ahead of a gap wait until the gap fills or reorder_us of later packets has
 * passed. */
void reorder_init(int reorder_us);

/* Plays a packet in order. A new SSRC starts a fresh sequence history. */
void reorder_accept(struct stats *s, const struct rtp_packet *pkt);

#endif
