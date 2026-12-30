/* The PipeWire stream that plays the ring. */
#ifndef RTP_RX_STREAM_H
#define RTP_RX_STREAM_H

#include "options.h"

/* Allocates the ring, creates the stream called o->pw_node and starts it. Returns 0, or the exit
 * status for the receiver after it printed what is wrong. Without -DHAVE_PIPEWIRE it always
 * fails. */
int stream_open(const struct options *o);

/* Destroys the stream. */
void stream_close(void);

#endif
