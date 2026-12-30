/* Holds early packets, plays the packets in sequence order, and gives up on missing ones. */
#include "reorder.h"

#include <string.h>

#include "sink.h"

#define SLOTS 64         /* a power of two; the longest wait, in packets, is below it */
#define BRIDGE_LIMIT 256 /* a larger jump means the sender restarted */

static struct {
    uint8_t data[SLOTS][PKT_MAX];
    int len[SLOTS];
    uint16_t seq[SLOTS];
    uint8_t valid[SLOTS];
    uint16_t next, hi;
    uint32_t ssrc;
    int have, hold, reorder_us;
} rb = {.reorder_us = 2000};

void reorder_init(int reorder_us) {
    rb.reorder_us = reorder_us;
}

static void play_held(unsigned slot) {
    sink_pkt(rb.data[slot], rb.len[slot]);
    rb.valid[slot] = 0;
}

static void drain_held(void) {
    for (;;) {
        unsigned i = rb.next & (SLOTS - 1);
        if (!rb.valid[i] || rb.seq[i] != rb.next)
            break;
        play_held(i);
        rb.next++;
    }
}

/* Starts the sequence history at the first packet of a sender. A new SSRC is a new sender or a
 * restarted one, and its sequence numbers say nothing about the old ones. */
static void start_sender(const struct rtp_packet *pkt) {
    memset(rb.valid, 0, sizeof rb.valid);
    rb.have = 1;
    rb.ssrc = pkt->ssrc;
    rb.next = pkt->seq;
    rb.hi = pkt->seq;
    int pkt_us = pkt->payload_len / 6 * 1000 / 48;
    if (pkt_us < 1)
        pkt_us = 1;
    rb.hold = rb.reorder_us / pkt_us;
    if (rb.hold < 1)
        rb.hold = 1;
    if (rb.hold > 48)
        rb.hold = 48;
}

/* Ahead of a gap: keep the packet, and give up on the missing one after rb.hold later packets. */
static void hold_ahead(struct stats *s, uint16_t seq, const uint8_t *pay, int plen) {
    unsigned i = seq & (SLOTS - 1);
    memcpy(rb.data[i], pay, plen);
    rb.len[i] = plen;
    rb.seq[i] = seq;
    rb.valid[i] = 1;
    if ((int16_t)(seq - rb.hi) > 0)
        rb.hi = seq;
    while ((int16_t)(rb.hi - rb.next) >= rb.hold) {
        s->lost++;
        sink_silence(plen);
        rb.next++;
        drain_held();
    }
}

/* A larger gap: play what is held, and silence for the rest. */
static void bridge_gap(struct stats *s, uint16_t seq, int plen) {
    for (; rb.next != seq; rb.next++) {
        unsigned i = rb.next & (SLOTS - 1);
        if (rb.valid[i] && rb.seq[i] == rb.next) {
            play_held(i);
        } else {
            s->lost++;
            sink_silence(plen);
        }
    }
}

static void play_in_order(const uint8_t *pay, int plen) {
    sink_pkt(pay, plen);
    rb.next++;
    drain_held();
}

/* The sender restarted or the stream jumped: go on from here. It counts under dup, not as lost
 * packets. */
static void jump_to(struct stats *s, uint16_t seq, const uint8_t *pay, int plen) {
    memset(rb.valid, 0, sizeof rb.valid);
    rb.next = seq;
    rb.hi = seq;
    s->dup++;
    sink_pkt(pay, plen);
    rb.next++;
}

/* In-order packets move next but not hi. After 32768 packets (4.1 s at 125 us) the signed 16-bit
 * difference hi - next would flip sign, and the next out-of-order packet would make the give-up
 * loop write up to 32 k packets of silence and drop the real packets that follow as late. */
static void keep_hi_ahead(void) {
    if ((int16_t)(rb.hi - rb.next) < 0)
        rb.hi = rb.next;
}

static void put(struct stats *s, uint16_t seq, const uint8_t *pay, int plen) {
    int16_t dist = (int16_t)(seq - rb.next);
    if (dist == 0) {
        if ((int16_t)(rb.hi - seq) > 0)
            s->reorder++; /* later packets wait: this one filled the hole they were held for */
        play_in_order(pay, plen);
    } else if (dist > 0 && dist < SLOTS) {
        hold_ahead(s, seq, pay, plen);
    } else if (dist >= SLOTS && dist < BRIDGE_LIMIT) {
        bridge_gap(s, seq, plen);
        play_in_order(pay, plen);
    } else if (dist >= BRIDGE_LIMIT) {
        jump_to(s, seq, pay, plen);
    } else {
        s->late++; /* behind the next expected packet: its hole was written, or a repeat */
    }
    keep_hi_ahead();
}

void reorder_accept(struct stats *s, const struct rtp_packet *pkt) {
    if (rb.have && pkt->ssrc != rb.ssrc)
        s->ssrc_change++; /* a restart, or a second sender on the same port */
    if (!rb.have || pkt->ssrc != rb.ssrc)
        start_sender(pkt);
    put(s, pkt->seq, pkt->payload, pkt->payload_len);
}
