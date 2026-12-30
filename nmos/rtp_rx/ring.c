/* Writes received audio into the ring as S32 stereo frames. */
#include "ring.h"

int ring_enabled;
int32_t *ring;
_Atomic uint64_t ring_w, ring_r;
_Atomic uint64_t st_slip, st_slip_max, st_over, st_under, st_resync, st_fill_min = UINT64_MAX,
                                                                     st_fill_max, st_fill_now;
_Atomic int st_corr_ppm;
_Atomic uint64_t st_cyc_min = UINT64_MAX, st_cyc_max, st_pre_min = UINT64_MAX, st_pre_max;
uint32_t target_frames = 960;
uint32_t slip_frames = 240;

static inline int32_t sample_from_l24(const uint8_t *p) {
    return (int32_t)(((uint32_t)p[0] << 24) | ((uint32_t)p[1] << 16) | ((uint32_t)p[2] << 8));
}

void ring_push(const uint8_t *pay, int plen, int silence) {
    int frames = plen / 6;
    uint64_t w = atomic_load_explicit(&ring_w, memory_order_relaxed),
             r = atomic_load_explicit(&ring_r, memory_order_acquire);
    if (w - r + frames > RING_FRAMES) {
        atomic_fetch_add(&st_over, 1);
        return;
    }
    for (int i = 0; i < frames; i++) {
        int32_t left = 0, right = 0;
        if (!silence) {
            left = sample_from_l24(pay + i * 6);
            right = sample_from_l24(pay + i * 6 + 3);
        }
        ring[((w + i) & (RING_FRAMES - 1)) * 2] = left;
        ring[((w + i) & (RING_FRAMES - 1)) * 2 + 1] = right;
    }
    atomic_store_explicit(&ring_w, w + frames, memory_order_release);
}
