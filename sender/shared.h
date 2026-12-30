/* The state that the sender's input, control and send threads share, and the lock that guards it. */
#ifndef SENDER_SHARED_H
#define SENDER_SHARED_H

#include <netinet/in.h>
#include <pthread.h>
#include <stdint.h>

#define RING_FRAMES (1 << 17) /* 131072 frames, 2.7 s */

struct sender_state {
    int sending;
    int ptime_us;
    struct sockaddr_in dest;
    struct sockaddr_in source;  /* the RTP socket's own address and port */
    int default_utc_offset;     /* --utc, used by a plain start */
    int utc_offset;             /* seconds from UTC to PTP time, part of the RTP epoch */
    long long clock_generation; /* the adapter's clock generation, or -1 if it gave none */
    uint32_t ssrc;              /* changes with the RTP epoch, see start_sending */
    uint64_t packets;           /* packet times since the start, sent or not */
    uint64_t send_attempts;
    uint64_t packets_sent; /* sendto() accepted the packet, so the kernel has it */
    uint64_t send_errors;
    uint64_t underflow;
    uint64_t overflow;
    double fifo_ms;
    double ratio_ppm;
};

/* sender_lock guards the ring, ring_written, input_ended and shared. */
extern pthread_mutex_t sender_lock;
extern int32_t ring[RING_FRAMES][2];
extern uint64_t ring_written; /* frames written */
extern int input_ended;
extern struct sender_state shared;

#endif
