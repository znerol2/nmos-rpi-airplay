/* The PTP-clocked AES67 sender: resamples stereo audio from standard input to the PTP clock and
 * sends it as L24 RTP packets to a multicast group.
 *
 * Packet k is sent when CLOCK_REALTIME reaches start + k packet times. ptp4l steers
 * CLOCK_REALTIME, so the send times and the RTP timestamps follow PTP time whatever the audio
 * graph does. The input runs on another clock, so a FIFO and a resampler sit between them; see
 * fifo.h. An empty FIFO sends a packet of silence, counted as underflow.
 *
 * Input: raw or WAV-wrapped stereo S24_3LE at 48 kHz on standard input. The packet time is 1 ms
 * by default, or --ptime-us 125 for 8,000 packets a second.
 * Control: --control PATH opens a Unix socket for the NMOS adapter, see commands.c.
 *
 * Build, from the sender folder:
 *   cc -O2 -Wall -o aes67-sender *.c -lpthread -lm
 * Test without a network namespace: --dest 127.0.0.1 --bind 127.0.0.1 --no-sap
 */
#define _GNU_SOURCE
#include <signal.h>
#include <stdint.h>
#include <stdio.h>
#include <unistd.h>
#ifdef __linux__
#include <sched.h>
#define SCHED_POLICY() sched_getscheduler(0)
#else
#define SCHED_POLICY() (-1)
#endif

#include "control.h"
#include "clock.h"
#include "fifo.h"
#include "options.h"
#include "rtp.h"
#include "sap.h"
#include "start.h"

#define SAP_PERIOD_S 5.0
#define LOG_PERIOD_S 10.0
#define LATE_BOUND_S 0.002

struct sender {
    const struct sender_options *opt;
    int sock;
    char ip[32];
    struct fifo fifo;
    double start; /* when packet 0 is due */
    uint64_t k;   /* packets so far */
    uint16_t seq;
    uint64_t late;
    double max_late, next_sap, next_log;
};

/* What the send thread copies from the shared state for one packet. */
struct snapshot {
    struct sockaddr_in dest;
    int utc_offset;
    uint32_t ssrc;
    int sending;
    double fifo_ms;
    int input_ended;
};

static void announce_if_due(struct sender *s, double due) {
    if (s->opt->no_sap || due - s->start < s->next_sap)
        return;
    announce_sap(s->sock, s->opt, s->ip);
    s->next_sap += SAP_PERIOD_S;
}

static void wait_until_due(struct sender *s, double due) {
    sleep_until(due);
    double lag = now_rt() - due;
    if (lag > LATE_BOUND_S)
        s->late++;
    if (lag > s->max_late)
        s->max_late = lag;
}

/* Builds the payload and publishes the counters under one hold of the lock. */
static struct snapshot prepare_packet(struct sender *s, unsigned char *payload) {
    struct snapshot snap;
    pthread_mutex_lock(&sender_lock);
    snap.sending = shared.sending;
    fifo_next_packet(&s->fifo, snap.sending, payload);
    snap.dest = shared.dest;
    snap.utc_offset = shared.utc_offset;
    snap.ssrc = shared.ssrc;
    snap.fifo_ms = fifo_fill_ms(&s->fifo);
    snap.input_ended = input_ended;
    shared.packets = s->k + 1;
    shared.underflow = s->fifo.under;
    shared.overflow = s->fifo.over;
    shared.fifo_ms = snap.fifo_ms;
    shared.ratio_ppm = (s->fifo.ratio - 1.0) * 1e6;
    pthread_mutex_unlock(&sender_lock);
    return snap;
}

/* The RTP epoch is the start time on the PTP timescale, utc_offset seconds ahead of UTC. */
static uint32_t timestamp_of(const struct sender *s, int utc_offset) {
    uint64_t epoch = (uint64_t)llround((s->start + utc_offset) * 48000.0);
    return (uint32_t)((epoch + (uint64_t)s->fifo.fpp * s->k) & 0xFFFFFFFFu);
}

static void log_progress(struct sender *s, const struct snapshot *snap) {
    if (s->k * s->fifo.step < s->next_log)
        return;
    fprintf(stderr,
            "t=%llus packets=%llu fifo_ms=%.1f ratio_ppm=%.1f underflow=%llu overflow=%llu "
            "late_gt2ms=%llu max_late_ms=%.2f eof=%d\n",
            (unsigned long long)(s->k * s->fifo.step), (unsigned long long)s->k, snap->fifo_ms,
            (s->fifo.ratio - 1.0) * 1e6, (unsigned long long)s->fifo.under,
            (unsigned long long)s->fifo.over, (unsigned long long)s->late, s->max_late * 1000.0,
            snap->input_ended);
    s->next_log += LOG_PERIOD_S;
}

static int should_stop(const struct sender *s) {
    const struct sender_options *opt = s->opt;
    if (opt->stop_file && access(opt->stop_file, F_OK) == 0)
        return 1;
    return opt->seconds > 0 && s->k * s->fifo.step >= opt->seconds;
}

static void send_loop(struct sender *s) {
    while (!should_stop(s)) {
        double due = s->start + s->k * s->fifo.step;
        announce_if_due(s, due);
        wait_until_due(s, due);
        unsigned char pkt[RTP_HEADER_BYTES + MAX_FRAMES_PER_PKT * BYTES_PER_L24_FRAME];
        struct snapshot snap = prepare_packet(s, pkt + RTP_HEADER_BYTES);
        if (snap.sending) {
            rtp_write_header(pkt, s->seq++, timestamp_of(s, snap.utc_offset), snap.ssrc);
            send_rtp(s->sock, pkt, RTP_HEADER_BYTES + (size_t)s->fifo.fpp * BYTES_PER_L24_FRAME,
                     &snap.dest);
        }
        s->k++;
        log_progress(s, &snap);
    }
}

static void print_start(const struct sender *s, uint32_t ssrc) {
    fprintf(stderr,
            "start %.3f src %s ssrc %u target_ms %.0f ptime_us %d frames_per_packet %d policy %d\n",
            s->start, s->ip, ssrc, s->opt->target_ms, s->opt->ptime_us, s->fifo.fpp,
            SCHED_POLICY());
}

static void print_end(const struct sender *s) {
    fprintf(stderr,
            "end packets %llu underflow %llu overflow %llu late_gt2ms %llu max_late_ms %.2f\n",
            (unsigned long long)s->k, (unsigned long long)s->fifo.under,
            (unsigned long long)s->fifo.over, (unsigned long long)s->late, s->max_late * 1000.0);
}

int main(int argc, char **argv) {
    struct sender_options opt;
    struct sender s = {.opt = &opt};
    int status = parse_options(argc, argv, &opt);
    if (status || pick_source_ip(&opt, s.ip, sizeof s.ip) || check_sdp(&opt, s.ip))
        return 2;
    int control_fd = opt.control_path ? open_control_socket(opt.control_path) : -1;
    if (opt.control_path && control_fd < 0)
        return 2;
    signal(SIGPIPE, SIG_IGN);
    s.sock = open_media_socket(s.ip, &shared.source);
    if (s.sock < 0)
        return 2;
    init_shared(&opt);
    uint32_t first_ssrc = shared.ssrc; /* the control thread may change shared.ssrc */
    start_threads(control_fd);
    use_fifo_priority(opt.fifo_prio);
    fifo_init(&s.fifo, opt.target_ms, opt.high_ms, opt.ptime_us);
    s.start = floor(now_rt() * 1000.0) / 1000.0 + 0.3;
    s.next_log = LOG_PERIOD_S;
    print_start(&s, first_ssrc);
    send_loop(&s);
    print_end(&s);
    return 0;
}
