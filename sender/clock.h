/* Reads CLOCK_REALTIME, which ptp4l steers, and sleeps until a point on it. */
#ifndef SENDER_CLOCK_H
#define SENDER_CLOCK_H

#include <errno.h>
#include <math.h>
#include <time.h>

static inline double now_rt(void) {
    struct timespec t;
    clock_gettime(CLOCK_REALTIME, &t);
    return t.tv_sec + t.tv_nsec * 1e-9;
}

static inline void sleep_until(double abs_s) {
#ifdef __APPLE__ /* workstation test build: no clock_nanosleep */
    double rest;
    while ((rest = abs_s - now_rt()) > 0) {
        struct timespec t = {0, (long)(rest * 1e9)};
        nanosleep(&t, NULL);
    }
#else
    struct timespec t = {(time_t)abs_s, (long)((abs_s - floor(abs_s)) * 1e9)};
    while (clock_nanosleep(CLOCK_REALTIME, TIMER_ABSTIME, &t, NULL) == EINTR) {
    }
#endif
}

#endif
