/* The sender's input FIFO and resampler. A PI controller sets how many input frames each output
 * frame consumes, so that the FIFO fill stays at the target while the input runs on another
 * clock. The functions are inline because the send loop calls them for every packet, and they
 * run with sender_lock held.
 */
#ifndef SENDER_FIFO_H
#define SENDER_FIFO_H

#include <math.h>
#include <stdint.h>
#include <string.h>

#include "rtp.h"
#include "shared.h"

struct fifo {
    double target, high; /* frames */
    double step;         /* seconds per packet */
    int fpp;             /* frames per packet */
    double pos;          /* read position in the ring, in input frames */
    double integ;
    double ratio;
    double ffill; /* the fill, low-pass filtered with a time constant of 2 s */
    int primed;
    uint64_t under, over;
};

static inline void fifo_init(struct fifo *f, double target_ms, double high_ms, int ptime_us) {
    *f = (struct fifo){.target = target_ms * 48.0,
                       .high = high_ms * 48.0,
                       .step = ptime_us * 1e-6,
                       .fpp = ptime_us * 48 / 1000,
                       .ratio = 1.0};
}

static inline void fifo_follow_input(struct fifo *f) {
    f->pos = (double)ring_written - f->target;
}

/* Decides whether the packet carries audio, and keeps the read position between the marks. While
 * stopped it follows the input and sends nothing. A fill above the high mark jumps to the
 * target. */
static inline int fifo_admit(struct fifo *f, int sending, double *fill) {
    if (!f->primed && *fill >= f->target) {
        f->primed = 1;
        f->ffill = *fill;
    }
    int have_audio = sending && f->primed && *fill >= f->fpp * f->ratio + 2;
    if (!sending && f->primed) {
        fifo_follow_input(f);
        f->ffill = f->target;
        f->integ = 0;
        f->ratio = 1.0;
    }
    if (f->primed && *fill > f->high) {
        fifo_follow_input(f);
        *fill = f->target;
        f->ffill = f->target;
        f->over++;
    }
    return have_audio;
}

/* The ratio is clamped to +-3000 ppm, because the Pi 3 DAC clock runs about 600 ppm off PTP. */
static inline void fifo_update_ratio(struct fifo *f, double fill) {
    f->ffill += (fill - f->ffill) * (f->step / 2.0);
    double err = f->ffill - f->target; /* frames, positive: too full, consume faster */
    f->integ += err * f->step;
    if (f->integ > 1e6)
        f->integ = 1e6;
    if (f->integ < -1e6)
        f->integ = -1e6;
    f->ratio = 1.0 + 3.0e-6 * err + 1.3e-7 * f->integ;
    if (f->ratio > 1.003)
        f->ratio = 1.003;
    if (f->ratio < 0.997)
        f->ratio = 0.997;
}

/* L24 is big-endian (network byte order). */
static inline void write_l24(unsigned char *o, int32_t v) {
    if (v > 0x7FFFFF)
        v = 0x7FFFFF;
    if (v < -0x800000)
        v = -0x800000;
    o[0] = (unsigned char)((v >> 16) & 0xFF);
    o[1] = (unsigned char)((v >> 8) & 0xFF);
    o[2] = (unsigned char)(v & 0xFF);
}

/* Reads one packet of frames from the ring with linear interpolation. */
static inline void fifo_read_packet(struct fifo *f, unsigned char *payload) {
    for (int frame = 0; frame < f->fpp; frame++) {
        uint64_t i0 = (uint64_t)f->pos;
        double fraction = f->pos - (double)i0;
        for (int c = 0; c < 2; c++) {
            double a = ring[i0 % RING_FRAMES][c], b = ring[(i0 + 1) % RING_FRAMES][c];
            int32_t v = (int32_t)lrint(a + (b - a) * fraction);
            write_l24(payload + frame * BYTES_PER_L24_FRAME + c * 3, v);
        }
        f->pos += f->ratio;
    }
}

/* Fills the payload with audio, or with silence when the FIFO has none to give. */
static inline void fifo_next_packet(struct fifo *f, int sending, unsigned char *payload) {
    double fill = (double)ring_written - f->pos;
    if (fifo_admit(f, sending, &fill)) {
        fifo_update_ratio(f, fill);
        fifo_read_packet(f, payload);
        return;
    }
    memset(payload, 0, (size_t)f->fpp * BYTES_PER_L24_FRAME);
    if (f->primed && sending)
        f->under++;
}

/* The FIFO fill in milliseconds, for the status report. */
static inline double fifo_fill_ms(const struct fifo *f) {
    return (f->primed ? (double)ring_written - f->pos : 0.0) / 48.0;
}

#endif
