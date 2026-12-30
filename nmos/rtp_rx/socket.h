/* The receiver's UDP socket, and reading datagrams from it in batches. */
#ifndef RTP_RX_SOCKET_H
#define RTP_RX_SOCKET_H

#include "common.h"
#include "options.h"

/* Opens the socket, binds it and joins the group. Sets *rcvbuf_got to the buffer size the kernel
 * granted. Returns the descriptor, or -1 after it printed why not. */
int socket_open(const struct options *o, int *rcvbuf_got);

/* Reads every datagram that waits, up to batch per call, and filters each one. Returns how many
 * it read, or -1 after it printed why not. */
int socket_drain(int fd, int batch, struct stats *s, const struct stream_filter *want);

#endif
