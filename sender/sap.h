/* The SAP announcement of the stream's SDP. */
#ifndef SENDER_SAP_H
#define SENDER_SAP_H

#include "options.h"

/* Returns 0 if the longest SDP, the one that names the clock, fits in one announcement. Prints
 * the reason and returns -1 if not. */
int check_sdp(const struct sender_options *opt, const char *ip);

/* Announces the stream on the SAP group. The SDP names the PTP clock only while the
 * --locked-file file exists and --gm names the grandmaster. */
void announce_sap(int sock, const struct sender_options *opt, const char *ip);

#endif
