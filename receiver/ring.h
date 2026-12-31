/* The ring of frames between the receive thread and PipeWire's data loop, and its counters. */
#ifndef RTP_RX_RING_H
#define RTP_RX_RING_H

#include <stdatomic.h>
#include <stdint.h>

#define RING_FRAMES 16384u /* 341 ms at 48 kHz; a power of two */

extern int ring_enabled;
extern int32_t *ring; /* RING_FRAMES stereo S32 frames */
/* Single producer: the receive thread. Single consumer: PipeWire's data loop. */
extern _Atomic uint64_t ring_w, ring_r;
extern _Atomic uint64_t st_slip, st_slip_max, st_over, st_under, st_resync, st_fill_min,
    st_fill_max, st_fill_now;
extern _Atomic int st_corr_ppm;
/* Graph cycle interval (ns) and ring fill before the read (frames). The report resets them every
 * second. */
extern _Atomic uint64_t st_cyc_min, st_cyc_max, st_pre_min, st_pre_max;
extern uint32_t target_frames;
/* A shortage up to this many frames is bridged with a short gap instead of an underrun. 0 turns
 * the bridge off. */
extern uint32_t slip_frames;

/* Appends the frames of an RTP payload of L24 stereo, or the same length of silence. A full ring
 * drops the new packet. */
void ring_push(const uint8_t *pay, int plen, int silence);

#endif
