/* Constants, counters and the clock that the receiver's modules share. */
#ifndef RTP_RX_COMMON_H
#define RTP_RX_COMMON_H

#include <stdint.h>
#include <time.h>

#define MAX_BATCH 512
#define PKT_MAX 1500

struct stats {
    uint64_t out_bytes, out_drop;
    uint64_t late, pkts, bytes, lost, reorder, dup, bad, wakes, calls, batch_max, batch_sum;
    uint64_t late_gt100, late_gt500, late_gt2000, late_gt10000;
    uint64_t src_drop, pt_drop; /* packets from another sender, or of another payload type */
    uint64_t ssrc_change;
    int64_t svc_max_ns, last_drain_ns;
    int bad_reported;
};

static inline int64_t now_ns(void) {
    struct timespec t;
    clock_gettime(CLOCK_MONOTONIC, &t);
    return (int64_t)t.tv_sec * 1000000000LL + t.tv_nsec;
}

#endif
