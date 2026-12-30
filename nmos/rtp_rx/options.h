/* The receiver's command line: its options and their checks. */
#ifndef RTP_RX_OPTIONS_H
#define RTP_RX_OPTIONS_H

#include <stdint.h>

#include "rtp_packet.h"

struct options {
    const char *iface, *group, *out_path, *pw_node, *source, *payload_type;
    int port, ptime_us, wake_us, batch, rcvbuf, fifo, pipe_size;
    int target_ms, target_us, quantum, slip_us, reorder_ms;
    double seconds;
    struct stream_filter want;
};

/* Fills *o from the command line. Returns 0, or 2 after it printed what is wrong. */
int options_parse(struct options *o, int argc, char **argv);

/* Sets *frames to the ring fill the PipeWire stream aims for. Returns 0, or 2 after it printed
 * what is wrong. */
int options_target_frames(const struct options *o, uint32_t *frames);

#endif
