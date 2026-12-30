/* The control commands of the sender, one line each:
 *   status       state, counters and the RTP socket's own address and port
 *   set IP PORT  the destination, applied at once, also while sending
 *   start [U G]  send RTP, with the UTC offset U for the timestamps and the adapter's clock
 *                generation G; a plain start uses --utc and no generation
 *   stop         stop sending; the timing loop keeps running, so a start sends fresh audio
 */
#include <arpa/inet.h>
#include <stdio.h>
#include <string.h>

#include "control.h"

static void set_destination(const char *args, struct sender_state *st, char *out, size_t n) {
    char ip[32];
    int port;
    struct in_addr addr;
    if (sscanf(args, "%31s %d", ip, &port) != 2 || inet_pton(AF_INET, ip, &addr) != 1 ||
        port < 1024 || port > 65534) {
        snprintf(out, n, "{\"ok\":false,\"error\":\"bad destination\"}");
        return;
    }
    st->dest.sin_addr = addr;
    st->dest.sin_port = htons((uint16_t)port);
    snprintf(out, n, "{\"ok\":true}");
}

/* JSON for the clock generation: null when the last start gave none. */
static const char *generation_json(long long generation, char *buf, size_t n) {
    if (generation < 0)
        return "null";
    snprintf(buf, n, "%lld", generation);
    return buf;
}

/* "start" takes the --utc offset and no generation. "start U G" takes the UTC offset U in
 * seconds and the adapter's clock generation G. U is 37 today and grows by one second per leap
 * second, so a value above 255 is a mistake. Returns 0 if the line is well formed. */
static int parse_start(const char *line, const struct sender_state *st, long long *utc_offset,
                       long long *generation) {
    char extra;
    *utc_offset = st->default_utc_offset;
    *generation = -1;
    if (strcmp(line, "start") == 0)
        return 0;
    if (sscanf(line, "start %lld %lld %c", utc_offset, generation, &extra) != 2)
        return -1;
    return *utc_offset < 0 || *utc_offset > 255 || *generation < 0 ? -1 : 0;
}

/* A running stream keeps its offset: a new one needs a stop first. After a stop, another offset
 * moves every timestamp. A receiver ties the timestamps to the SSRC, so the stream after the
 * jump gets a new one (RFC 3550 section 8). */
static void start_sending(const char *line, struct sender_state *st, char *out, size_t n) {
    long long utc_offset, generation;
    if (parse_start(line, st, &utc_offset, &generation)) {
        snprintf(out, n,
                 "{\"ok\":false,\"error\":\"use start, or start U G with U 0..255, G >= 0\"}");
        return;
    }
    if (st->sending && utc_offset != st->utc_offset) {
        snprintf(out, n, "{\"ok\":false,\"error\":\"stop before a start with another offset\"}");
        return;
    }
    if (utc_offset != st->utc_offset)
        st->ssrc = st->ssrc * 1664525u + 1013904223u;
    st->utc_offset = (int)utc_offset;
    st->clock_generation = generation;
    st->sending = 1;
    char buf[24];
    snprintf(out, n, "{\"ok\":true,\"utc_offset\":%lld,\"clock_generation\":%s}", utc_offset,
             generation_json(generation, buf, sizeof buf));
}

void format_status(const struct sender_state *st, char *out, size_t n) {
    char dest[INET_ADDRSTRLEN], source[INET_ADDRSTRLEN], buf[24];
    inet_ntop(AF_INET, &st->dest.sin_addr, dest, sizeof dest);
    inet_ntop(AF_INET, &st->source.sin_addr, source, sizeof source);
    snprintf(out, n,
             "{\"ok\":true,\"sending\":%s,\"destination\":\"%s\",\"port\":%d,"
             "\"src_ip\":\"%s\",\"src_port\":%d,\"packets_sent\":%llu,\"send_attempts\":%llu,"
             "\"send_errors\":%llu,\"packets_total\":%llu,\"ptime_us\":%d,\"underflow\":%llu,"
             "\"overflow\":%llu,\"fifo_ms\":%.1f,\"ratio_ppm\":%.1f,\"utc_offset\":%d,"
             "\"clock_generation\":%s,\"ssrc\":%u}",
             st->sending ? "true" : "false", dest, ntohs(st->dest.sin_port), source,
             ntohs(st->source.sin_port), (unsigned long long)st->packets_sent,
             (unsigned long long)st->send_attempts, (unsigned long long)st->send_errors,
             (unsigned long long)st->packets, st->ptime_us, (unsigned long long)st->underflow,
             (unsigned long long)st->overflow, st->fifo_ms, st->ratio_ppm, st->utc_offset,
             generation_json(st->clock_generation, buf, sizeof buf), st->ssrc);
}

void handle_command(const char *line, struct sender_state *st, char *out, size_t n) {
    if (!strncmp(line, "set ", 4)) {
        set_destination(line + 4, st, out, n);
    } else if (!strcmp(line, "start") || !strncmp(line, "start ", 6)) {
        start_sending(line, st, out, n);
    } else if (!strcmp(line, "stop")) {
        st->sending = 0;
        snprintf(out, n, "{\"ok\":true}");
    } else {
        snprintf(out, n, "{\"ok\":false,\"error\":\"unknown command\"}");
    }
}
