/* The once-a-second status line and the summary at exit.
 *
 * The adapter reads the status lines (RX_REPORT in nmos/adapter.py): change both together. Counters:
 *   pkts       packets received
 *   lost       packets given up on: holes written into the audio as silence of the same length
 *   reorder    holes that a late packet filled in time: the packets behind it were held and put
 *              back in order, so the audio has no hole
 *   late       packets that arrived after the receiver gave up on them, and repeated packets;
 *              dropped
 *   dup        a sender restart or a jump in the sequence number
 *   bad        packets that are not RTP, or of the wrong size
 *   src_drop, pt_drop  packets from another sender, or of another payload type
 *   ssrc_change  packets whose SSRC differs from the packet before
 *   wakes      wake-ups; batch = packets per drain (mean and max); calls = recvmmsg calls
 *   lateN      wake-ups later than the due time by more than N microseconds (timer mode only)
 *   out_B, out_drop_B  bytes written to the pipe, and bytes dropped because it was full
 *   cpu        user plus system time as a percentage of one core; vcs, ics = voluntary and
 *              involuntary context switches
 *   svc_max_us the longest gap between two drains, in microseconds
 * With a PipeWire stream, a second line adds the ring: fill_ms (now), fill_min_ms and fill_max_ms
 * (since start), corr_ppm (rate correction), under, slip, over, resync, and the graph cycle and
 * the fill before each read (cyc_*, pre_*; they cover the last second).
 */
#ifndef RTP_RX_REPORT_H
#define RTP_RX_REPORT_H

#include <sys/resource.h>

#include "common.h"

struct reporter {
    int64_t t0_ns, next_ns, cpu_us;
    uint64_t wakes;
    struct rusage start_usage;
    int rcvbuf_got;
};

void report_init(struct reporter *r, int64_t t0_ns, int rcvbuf_got);

/* Prints the status line when a second has passed since the last one. */
void report_if_due(struct reporter *r, const struct stats *s);

void report_summary(const struct reporter *r, const struct stats *s);

#endif
