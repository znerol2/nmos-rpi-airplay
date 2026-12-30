/* Wakes on a timer, or per packet, and drains the socket each time. */
#define _GNU_SOURCE
#include "loop.h"

#include <errno.h>
#include <poll.h>
#include <signal.h>
#include <string.h>

#include "report.h"
#include "sink.h"
#include "socket.h"

#define SECOND_NS 1000000000LL

static volatile sig_atomic_t stop_flag;

static void on_signal(int sig) {
    (void)sig;
    stop_flag = 1;
}

void loop_install_signals(void) {
    signal(SIGINT, on_signal);
    signal(SIGTERM, on_signal);
}

struct loop {
    const struct options *o;
    int fd;
    int64_t period_ns, due_ns, end_ns;
    struct stats s;
    struct reporter rep;
};

static void count_late(struct stats *s, int64_t late) {
    if (late > 100000)
        s->late_gt100++;
    if (late > 500000)
        s->late_gt500++;
    if (late > 2000000)
        s->late_gt2000++;
    if (late > 10000000)
        s->late_gt10000++;
}

/* Sleeps until the next multiple of the period on CLOCK_MONOTONIC. */
static void sleep_until_due(struct loop *l) {
    struct timespec ts = {.tv_sec = l->due_ns / SECOND_NS, .tv_nsec = l->due_ns % SECOND_NS};
    while (clock_nanosleep(CLOCK_MONOTONIC, TIMER_ABSTIME, &ts, NULL) == EINTR && !stop_flag) {
    }
    count_late(&l->s, now_ns() - l->due_ns);
    l->due_ns += l->period_ns;
    int64_t n = now_ns();
    if (l->due_ns < n)
        l->due_ns = n - n % l->period_ns + l->period_ns; /* after a long stall, skip missed ticks */
}

/* Returns 1 when there is something to drain. */
static int wait_for_work(struct loop *l) {
    if (l->period_ns) {
        sleep_until_due(l);
        return 1;
    }
    struct pollfd p = {.fd = l->fd, .events = POLLIN};
    return poll(&p, 1, 200) > 0;
}

/* Returns -1 when the socket fails. */
static int drain_once(struct loop *l) {
    struct stats *s = &l->s;
    s->wakes++;
    int64_t drain_start = now_ns();
    if (drain_start - s->last_drain_ns > s->svc_max_ns)
        s->svc_max_ns = drain_start - s->last_drain_ns;
    s->last_drain_ns = drain_start;
    int total = socket_drain(l->fd, l->o->batch, s, &l->o->want);
    if (total < 0)
        return -1;
    sink_flush(s);
    if ((uint64_t)total > s->batch_max)
        s->batch_max = total;
    s->batch_sum += total;
    return 0;
}

static void init_loop(struct loop *l, const struct options *o, int fd, int rcvbuf_got) {
    int64_t t0 = now_ns();
    memset(l, 0, sizeof *l);
    l->o = o;
    l->fd = fd;
    l->period_ns = (int64_t)o->wake_us * 1000;
    l->due_ns = t0 + l->period_ns;
    l->end_ns = o->seconds > 0 ? t0 + (int64_t)(o->seconds * 1e9) : 0;
    l->s.last_drain_ns = t0;
    report_init(&l->rep, t0, rcvbuf_got);
}

int loop_run(const struct options *o, int fd, int rcvbuf_got) {
    struct loop l;
    init_loop(&l, o, fd, rcvbuf_got);
    while (!stop_flag && (!l.end_ns || now_ns() < l.end_ns)) {
        if (wait_for_work(&l) && drain_once(&l) < 0)
            return 1;
        report_if_due(&l.rep, &l.s);
    }
    report_summary(&l.rep, &l.s);
    return 0;
}
