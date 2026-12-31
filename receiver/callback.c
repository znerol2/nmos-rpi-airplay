/* The PipeWire stream's process callback: plays frames from the ring and steers the stream rate. */
#ifdef HAVE_PIPEWIRE
#include "callback.h"

#include <pipewire/pipewire.h>
#include <spa/utils/dll.h>
#include <string.h>

#include "common.h"
#include "ring.h"

#define FRAME_BYTES 8 /* stereo S32 */
#define SLIP_FADE 48  /* frames of fade at each edge of a bridged gap */

static struct pw_stream *pw_strm;
static struct spa_dll dll;
static int primed;
static uint32_t fadein; /* frames still to fade in after a bridged gap */

/* Ramps up the start of a block after a bridged gap. A block shorter than the ramp leaves the
 * rest of the ramp to the next block. */
static void fade_in(int32_t *out, uint32_t frames) {
    uint32_t m = fadein < frames ? fadein : frames;
    for (uint32_t i = 0; i < m; i++) {
        double g = (double)(SLIP_FADE - fadein + i + 1) / SLIP_FADE;
        out[i * 2] = (int32_t)(out[i * 2] * g);
        out[i * 2 + 1] = (int32_t)(out[i * 2 + 1] * g);
    }
    fadein -= m;
}

static inline void copy_frames(int32_t *out, uint32_t n, uint64_t r) {
    for (uint32_t i = 0; i < n; i++) {
        uint64_t k = ((r + i) & (RING_FRAMES - 1)) * 2;
        out[i * 2] = ring[k];
        out[i * 2 + 1] = ring[k + 1];
    }
}

static inline void fade_out_tail(int32_t *out, uint32_t fill) {
    uint32_t fd = fill < SLIP_FADE ? fill : SLIP_FADE;
    for (uint32_t i = 0; i < fd; i++) {
        double g = (double)(fd - 1 - i) / fd;
        out[(fill - fd + i) * 2] = (int32_t)(out[(fill - fd + i) * 2] * g);
        out[(fill - fd + i) * 2 + 1] = (int32_t)(out[(fill - fd + i) * 2 + 1] * g);
    }
}

/* Slip: the ring is a little short (the graph cycle came early). Play the fill frames that are
 * there with a short fade, pad the rest of the n frames with silence, and stay primed. The gap is
 * n - fill frames (at most --slip-us) instead of an underrun's silence plus a refill to the
 * target. */
static void play_slip(int32_t *out, uint32_t n, uint64_t r, uint32_t fill) {
    copy_frames(out, fill, r);
    fade_in(out, fill); /* a slip can follow a slip */
    fade_out_tail(out, fill);
    memset(out + (size_t)fill * 2, 0, (size_t)(n - fill) * 2 * sizeof *out);
    atomic_store_explicit(&ring_r, r + fill, memory_order_release);
    atomic_fetch_add(&st_slip, 1);
    if (n - fill > atomic_load(&st_slip_max))
        atomic_store(&st_slip_max, n - fill);
    fadein = SLIP_FADE;
    if (atomic_load(&st_fill_min) > 0)
        atomic_store(&st_fill_min, 0);
}

/* Cuts an overfull ring back to the target and returns the new read position. The fill it keeps
 * never drops below the n frames about to be read, so the read stays inside the written frames. */
static uint64_t resync(uint64_t w, uint32_t n) {
    uint64_t keep = n > target_frames ? n : target_frames;
    atomic_fetch_add(&st_resync, 1);
    return w - keep;
}

/* A graph cycle that never ran leaves a whole block of extra frames in the ring. Otherwise the
 * fill before a read stays within about 1.5 ms of the target, so half a block above it means a
 * missed cycle. */
static int overfull(uint64_t fill, uint32_t n) {
    return fill > (uint64_t)target_frames + n / 2;
}

static inline uint32_t block_frames(const struct pw_buffer *b, const struct spa_data *d) {
    uint32_t n = b->requested ? (uint32_t)b->requested : d->maxsize / FRAME_BYTES;
    if (n * FRAME_BYTES > d->maxsize)
        n = d->maxsize / FRAME_BYTES;
    return n;
}

/* Records the graph cycle interval, and the fill before the read once the stream plays. */
static inline void note_cycle(uint64_t fill) {
    static uint64_t last_ns;
    struct timespec ts;
    clock_gettime(CLOCK_MONOTONIC, &ts);
    uint64_t now = (uint64_t)ts.tv_sec * 1000000000ull + ts.tv_nsec;
    if (last_ns) {
        uint64_t dt = now - last_ns;
        if (dt < atomic_load(&st_cyc_min))
            atomic_store(&st_cyc_min, dt);
        if (dt > atomic_load(&st_cyc_max))
            atomic_store(&st_cyc_max, dt);
    }
    last_ns = now;
    if (primed) {
        if (fill < atomic_load(&st_pre_min))
            atomic_store(&st_pre_min, fill);
        if (fill > atomic_load(&st_pre_max))
            atomic_store(&st_pre_max, fill);
    }
}

/* Plays silence until the fill reaches the target, then starts the rate loop. */
static inline void play_until_primed(int32_t *out, uint32_t n, uint64_t fill) {
    memset(out, 0, (size_t)n * FRAME_BYTES);
    if (fill >= target_frames) {
        primed = 1;
        spa_dll_init(&dll);
        spa_dll_set_bw(&dll, SPA_DLL_BW_MIN, 256.f, 48000);
        atomic_store(&st_corr_ppm, 0);
    }
}

/* Plays silence, then refills to the target. */
static inline void play_underrun(int32_t *out, uint32_t n) {
    memset(out, 0, (size_t)n * FRAME_BYTES);
    atomic_fetch_add(&st_under, 1);
    primed = 0;
}

/* Feeds the fill error to the delay-locked loop and sets the stream rate from it. */
static inline void steer_rate(uint64_t fill) {
    double err = (double)target_frames - (double)fill;
    if (err > target_frames)
        err = target_frames;
    else if (err < -(double)target_frames)
        err = -(double)target_frames;
    double corr = spa_dll_update(&dll, err);
    pw_stream_set_rate(pw_strm, 1.0 / corr);
    atomic_store(&st_corr_ppm, (int)((corr - 1.0) * 1e6));
}

static inline void note_fill_after_read(uint64_t f) {
    if (f < atomic_load(&st_fill_min))
        atomic_store(&st_fill_min, f);
    if (f > atomic_load(&st_fill_max))
        atomic_store(&st_fill_max, f);
}

static inline void play_block(int32_t *out, uint32_t n, uint64_t r, uint64_t w, uint64_t fill) {
    if (overfull(fill, n)) {
        r = resync(w, n);
        fill = w - r;
    }
    copy_frames(out, n, r);
    fade_in(out, n);
    atomic_store_explicit(&ring_r, r + n, memory_order_release);
    steer_rate(fill);
    note_fill_after_read(fill - n);
}

void callback_process(void *data) {
    (void)data;
    struct pw_buffer *b = pw_stream_dequeue_buffer(pw_strm);
    if (!b)
        return;
    struct spa_data *d = &b->buffer->datas[0];
    uint32_t n = block_frames(b, d);
    int32_t *out = d->data;
    uint64_t w = atomic_load_explicit(&ring_w, memory_order_acquire),
             r = atomic_load_explicit(&ring_r, memory_order_relaxed);
    uint64_t fill = w - r;
    atomic_store(&st_fill_now, fill);
    note_cycle(fill);
    if (!primed)
        play_until_primed(out, n, fill);
    else if (fill < n && slip_frames && fill + slip_frames >= n)
        play_slip(out, n, r, (uint32_t)fill);
    else if (fill < n)
        play_underrun(out, n);
    else
        play_block(out, n, r, w, fill);
    d->chunk->offset = 0;
    d->chunk->size = n * FRAME_BYTES;
    d->chunk->stride = FRAME_BYTES;
    pw_stream_queue_buffer(pw_strm, b);
}

void callback_attach(struct pw_stream *stream) {
    pw_strm = stream;
}

#endif
