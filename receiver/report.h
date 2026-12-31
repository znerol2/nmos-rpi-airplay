/* The once-a-second status line and the summary at exit. The adapter reads the status lines
 * (RX_REPORT in nmos/adapter.py): change both together. Counters:
 *   pkts, bad       packets received; not RTP or of the wrong size
 *   lost            packets given up on, played as silence of the same length
 *   reorder, late   holes that a late packet filled in time; packets that came too late, or twice
 *   dup             sender restarts and jumps in the sequence number
 *   src_drop, pt_drop, ssrc_change  another sender, another payload type, a new SSRC
 *   wakes, batch, calls  wake-ups; packets per drain (mean and max); recvmmsg calls
 *   lateN           wake-ups more than N microseconds late (timer mode only)
 *   out_B, out_drop_B  bytes written to the pipe; bytes dropped because it was full
 *   cpu, vcs, ics   percentage of one core; voluntary and involuntary context switches
 *   svc_max_us      the longest gap between two drains, in microseconds
 * With a PipeWire stream, a second line adds the ring: fill_ms (now), fill_min_ms and fill_max_ms
 * (since start), corr_ppm (rate correction), under, slip, over, resync, and the last second's graph
 * cycle and fill before each read (cyc_*, pre_*).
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
