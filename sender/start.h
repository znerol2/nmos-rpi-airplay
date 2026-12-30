/* The sender's start-up: the source address, the first shared state, the threads and the
 * scheduling class. main calls each once, before the send loop.
 */
#ifndef SENDER_START_H
#define SENDER_START_H

#include <stddef.h>

#include "options.h"

/* Writes the address to send from: --bind, or the link-local address. Returns -1 if none. */
int pick_source_ip(const struct sender_options *opt, char *ip, size_t n);
void init_shared(const struct sender_options *opt);
/* Starts the input thread, and the control thread when control_fd is open. */
void start_threads(int control_fd);
void use_fifo_priority(int priority);

#endif
