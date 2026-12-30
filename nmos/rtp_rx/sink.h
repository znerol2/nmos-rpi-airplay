/* Where the played audio goes: a named pipe, the ring, or both. */
#ifndef RTP_RX_SINK_H
#define RTP_RX_SINK_H

#include <stdint.h>

#include "common.h"

/* Opens an existing FIFO for reading and writing, so that it never blocks on open. Does nothing
 * when path is NULL. Returns 0, or -1 after it printed why not. */
int sink_open_pipe(const char *path, int pipe_size);

/* Plays one packet's payload, or the same length of silence for a lost packet. */
void sink_pkt(const uint8_t *pay, int plen);
void sink_silence(int plen);

/* Writes what the sinks collected during one drain to the pipe. A full pipe drops the audio and
 * counts it. */
void sink_flush(struct stats *s);

#endif
