/* The receive loop: wait for the next wake-up, drain the socket, report. */
#ifndef RTP_RX_LOOP_H
#define RTP_RX_LOOP_H

#include "options.h"

/* Makes SIGINT and SIGTERM end the loop. */
void loop_install_signals(void);

/* Runs until a signal, o->seconds or an error. Returns the exit status, after the summary. */
int loop_run(const struct options *o, int fd, int rcvbuf_got);

#endif
