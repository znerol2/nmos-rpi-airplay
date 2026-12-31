/* AES67 receiver of the gateway: reads L24 stereo RTP from a UDP port, in batches, and plays it
 * into a named pipe, a PipeWire stream, or nowhere (it then only counts and measures).
 *
 * The stock PipeWire rtp-source module wakes once per packet, 8,000 times a second at 125 us. This
 * program wakes on a timer instead (--wake-us, default 1000) and drains everything that arrived
 * with recvmmsg, so one wake-up covers 8 packets at 125 us. The socket buffer holds the packets
 * that arrive between wake-ups.
 *
 * Compile every .c file of this folder together. Without PipeWire the receiver counts and writes
 * to a pipe. For the PipeWire stream, add -DHAVE_PIPEWIRE and the flags of libpipewire-0.3
 * (pkg-config --cflags --libs libpipewire-0.3) and -lm. scripts/build-rtp-rx.sh does this for the
 * release.
 */
#define _GNU_SOURCE
#include <errno.h>
#include <sched.h>
#include <stdio.h>
#include <string.h>
#include <sys/prctl.h>

#include "loop.h"
#include "options.h"
#include "reorder.h"
#include "ring.h"
#include "sink.h"
#include "socket.h"
#include "stream.h"

/* The priority must stay below the PipeWire data loops (88 and 87 on the gateway). It needs the
 * RTPRIO limit or cap_sys_nice. A failure is reported and the receiver goes on. */
static void set_fifo_priority(int priority) {
    if (priority <= 0)
        return;
    struct sched_param sp = {.sched_priority = priority};
    if (sched_setscheduler(0, SCHED_FIFO, &sp) < 0)
        fprintf(stderr, "SCHED_FIFO %d failed: %s (continuing at normal priority)\n", priority,
                strerror(errno));
    else
        fprintf(stderr, "SCHED_FIFO %d\n", priority);
}

static int open_outputs(const struct options *o) {
    if (sink_open_pipe(o->out_path, o->pipe_size) < 0)
        return 1;
    return o->pw_node ? stream_open(o) : 0;
}

int main(int argc, char **argv) {
    struct options o;
    if (options_parse(&o, argc, argv) != 0)
        return 2;
    reorder_init(o.reorder_ms * 1000);
    slip_frames = (uint32_t)((int64_t)o.slip_us * 48 / 1000);
    loop_install_signals();
    int rcvbuf_got;
    int fd = socket_open(&o, &rcvbuf_got);
    if (fd < 0)
        return 1;
    int rc = open_outputs(&o);
    if (rc != 0)
        return rc;
    prctl(PR_SET_TIMERSLACK, 1UL);
    set_fifo_priority(o.fifo);
    rc = loop_run(&o, fd, rcvbuf_got);
    if (rc == 0 && ring_enabled)
        stream_close();
    return rc;
}
