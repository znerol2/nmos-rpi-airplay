/* Formats the receiver's counters on standard output. */
#include "report.h"

#include <inttypes.h>
#include <stdio.h>

#include "ring.h"

#define SECOND_NS 1000000000LL

static int64_t cpu_time_us(void) {
    struct rusage ru;
    getrusage(RUSAGE_SELF, &ru);
    return ((int64_t)ru.ru_utime.tv_sec + ru.ru_stime.tv_sec) * 1000000 + ru.ru_utime.tv_usec +
           ru.ru_stime.tv_usec;
}

static double frames_to_ms(uint64_t frames) {
    return frames / 48.0;
}

/* A minimum that nothing has lowered yet is reported as 0. */
static double min_to_ms(uint64_t min_frames) {
    return min_frames == UINT64_MAX ? 0.0 : frames_to_ms(min_frames);
}

void report_init(struct reporter *r, int64_t t0_ns, int rcvbuf_got) {
    *r = (struct reporter){.t0_ns = t0_ns, .next_ns = t0_ns + SECOND_NS, .rcvbuf_got = rcvbuf_got};
    getrusage(RUSAGE_SELF, &r->start_usage);
}

static void print_second_counters(const struct reporter *r, const struct stats *s, int64_t t,
                                  double cpu_percent) {
    printf("t=%.0f pkts=%" PRIu64 " lost=%" PRIu64 " reorder=%" PRIu64 " late=%" PRIu64
           " dup=%" PRIu64 " bad=%" PRIu64,
           (t - r->t0_ns) / 1e9, s->pkts, s->lost, s->reorder, s->late, s->dup, s->bad);
    printf(" src_drop=%" PRIu64 " pt_drop=%" PRIu64 " ssrc_change=%" PRIu64 " wakes/s=%" PRIu64
           " batch_max=%" PRIu64 " late>500us=%" PRIu64 " cpu=%.1f%% svc_max_us=%" PRId64 "\n",
           s->src_drop, s->pt_drop, s->ssrc_change, s->wakes - r->wakes, s->batch_max,
           s->late_gt500, cpu_percent, s->svc_max_ns / 1000);
}

static void print_second_ring(void) {
    printf("   pw fill_ms=%.1f fill_min_ms=%.1f fill_max_ms=%.1f corr_ppm=%d under=%" PRIu64
           " slip=%" PRIu64 " slip_max_frames=%" PRIu64 " over=%" PRIu64 " resync=%" PRIu64,
           frames_to_ms(atomic_load(&st_fill_now)), min_to_ms(atomic_load(&st_fill_min)),
           frames_to_ms(atomic_load(&st_fill_max)), atomic_load(&st_corr_ppm),
           atomic_load(&st_under), atomic_load(&st_slip), atomic_load(&st_slip_max),
           atomic_load(&st_over), atomic_load(&st_resync));
    printf(" cyc_min_ms=%.2f cyc_max_ms=%.2f pre_min_ms=%.1f pre_max_ms=%.1f\n",
           atomic_load(&st_cyc_min) == UINT64_MAX ? 0.0 : atomic_load(&st_cyc_min) / 1e6,
           atomic_load(&st_cyc_max) / 1e6, min_to_ms(atomic_load(&st_pre_min)),
           frames_to_ms(atomic_load(&st_pre_max)));
    atomic_store(&st_cyc_min, UINT64_MAX);
    atomic_store(&st_cyc_max, 0);
    atomic_store(&st_pre_min, UINT64_MAX);
    atomic_store(&st_pre_max, 0);
}

void report_if_due(struct reporter *r, const struct stats *s) {
    int64_t t = now_ns();
    if (t < r->next_ns)
        return;
    int64_t cpu = cpu_time_us();
    print_second_counters(r, s, t, (cpu - r->cpu_us) / 10000.0);
    if (ring_enabled)
        print_second_ring();
    fflush(stdout);
    r->wakes = s->wakes;
    r->cpu_us = cpu;
    r->next_ns += SECOND_NS;
    if (r->next_ns < t)
        r->next_ns = t + SECOND_NS;
}

static void print_summary_counters(const struct stats *s, double secs) {
    printf("SUMMARY seconds=%.1f pkts=%" PRIu64 " pkts/s=%.0f lost=%" PRIu64 " reorder=%" PRIu64
           " late=%" PRIu64 " dup=%" PRIu64 " bad=%" PRIu64 " src_drop=%" PRIu64 " pt_drop=%" PRIu64
           " ssrc_change=%" PRIu64 " wakes=%" PRIu64 " wakes/s=%.0f",
           secs, s->pkts, s->pkts / secs, s->lost, s->reorder, s->late, s->dup, s->bad, s->src_drop,
           s->pt_drop, s->ssrc_change, s->wakes, s->wakes / secs);
    printf(" calls=%" PRIu64 " batch_mean=%.2f batch_max=%" PRIu64 " late>100us=%" PRIu64
           " late>500us=%" PRIu64 " late>2ms=%" PRIu64 " late>10ms=%" PRIu64,
           s->calls, s->wakes ? (double)s->batch_sum / s->wakes : 0.0, s->batch_max, s->late_gt100,
           s->late_gt500, s->late_gt2000, s->late_gt10000);
}

static void print_summary_process(const struct reporter *r, const struct stats *s, double secs) {
    struct rusage ru;
    getrusage(RUSAGE_SELF, &ru);
    double cpu_s = (ru.ru_utime.tv_sec + ru.ru_stime.tv_sec) +
                   (ru.ru_utime.tv_usec + ru.ru_stime.tv_usec) * 1e-6;
    printf(" out_B=%" PRIu64 " out_drop_B=%" PRIu64
           " cpu=%.2f%% vcs=%ld ics=%ld svc_max_us=%" PRId64 " rcvbuf=%d\n",
           s->out_bytes, s->out_drop, 100.0 * cpu_s / secs, ru.ru_nvcsw - r->start_usage.ru_nvcsw,
           ru.ru_nivcsw - r->start_usage.ru_nivcsw, s->svc_max_ns / 1000, r->rcvbuf_got);
}

void report_summary(const struct reporter *r, const struct stats *s) {
    double secs = (now_ns() - r->t0_ns) / 1e9;
    print_summary_counters(s, secs);
    print_summary_process(r, s, secs);
    if (!ring_enabled)
        return;
    printf("SUMMARY-PW under=%" PRIu64 " over=%" PRIu64 " resync=%" PRIu64
           " fill_min_ms=%.1f fill_max_ms=%.1f corr_ppm=%d\n",
           atomic_load(&st_under), atomic_load(&st_over), atomic_load(&st_resync),
           min_to_ms(atomic_load(&st_fill_min)), frames_to_ms(atomic_load(&st_fill_max)),
           atomic_load(&st_corr_ppm));
}
