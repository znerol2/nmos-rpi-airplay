/* The sender's start-up: the source address, the first shared state, the threads and the
 * scheduling class.
 */
#define _GNU_SOURCE
#include "start.h"

#include <arpa/inet.h>
#include <pthread.h>
#include <stdint.h>
#include <stdio.h>
#include <unistd.h>
#ifdef __linux__
#include <sched.h>
#endif

#include "clock.h"
#include "control.h"
#include "input.h"
#include "rtp.h"
#include "shared.h"

int pick_source_ip(const struct sender_options *opt, char *ip, size_t n) {
    if (opt->bind_ip) {
        snprintf(ip, n, "%s", opt->bind_ip);
        return 0;
    }
    if (find_link_local_ip(ip, n)) {
        fprintf(stderr, "no 169.254.x.x address\n");
        return -1;
    }
    return 0;
}

void init_shared(const struct sender_options *opt) {
    shared.dest.sin_family = AF_INET;
    shared.dest.sin_port = htons((uint16_t)opt->port);
    inet_pton(AF_INET, opt->dest ? opt->dest : opt->group, &shared.dest.sin_addr);
    shared.sending = !opt->idle;
    shared.ptime_us = opt->ptime_us;
    shared.default_utc_offset = opt->utc;
    shared.utc_offset = opt->utc;
    shared.clock_generation = -1;
    uint32_t micros = (uint32_t)((uint64_t)(now_rt() * 1e6) & 0xFFFFFFFFu);
    shared.ssrc = micros ^ (uint32_t)getpid() * 2654435761u;
}

void start_threads(int control_fd) {
    pthread_t input, control;
    pthread_create(&input, NULL, input_thread, NULL);
    if (control_fd >= 0)
        pthread_create(&control, NULL, control_thread, (void *)(intptr_t)control_fd);
}

void use_fifo_priority(int priority) {
#ifdef __linux__
    if (priority > 0) {
        struct sched_param sp = {.sched_priority = priority};
        if (sched_setscheduler(0, SCHED_FIFO, &sp))
            perror("SCHED_FIFO (continuing at normal priority)");
    }
#else
    (void)priority;
#endif
}
