/* Drives the receiver's PipeWire callback without a PipeWire server.
 *
 * It includes callback.c, links ring.c and options.c, and replaces the three stream calls the
 * callback makes at link time (-Wl,--wrap), so each callback_process() call fills a fake buffer
 * from the ring. It prints one line per check, "name key=value ...", for test_callback.py to read.
 */
#include "callback.c"

#define LEVEL 0x400000 /* the 24-bit sample every pushed frame holds */

static int32_t block[4096 * 2];
static struct spa_chunk chunk;
static struct spa_data block_data = {.data = block, .maxsize = sizeof block, .chunk = &chunk};
static struct spa_buffer block_buffer = {.n_datas = 1, .datas = &block_data};
static struct pw_buffer stream_buffer = {.buffer = &block_buffer};

struct pw_buffer *__wrap_pw_stream_dequeue_buffer(struct pw_stream *stream) {
    (void)stream;
    return &stream_buffer;
}

int __wrap_pw_stream_queue_buffer(struct pw_stream *stream, struct pw_buffer *buffer) {
    (void)stream;
    (void)buffer;
    return 0;
}

int __wrap_pw_stream_set_rate(struct pw_stream *stream, double rate) {
    (void)stream;
    (void)rate;
    return 0;
}

static void push(int frames) {
    const uint8_t pay[6] = {LEVEL >> 16, 0, 0, LEVEL >> 16, 0, 0};
    for (int i = 0; i < frames; i++)
        ring_push(pay, sizeof pay, 0);
}

static void callback(uint32_t frames) {
    memset(block, 0x55, sizeof block);
    stream_buffer.requested = frames;
    callback_process(NULL);
}

/* The ring stores 24-bit samples in the top bits of 32. */
static double gain(uint32_t frame) {
    return block[frame * 2] / (LEVEL * 256.0);
}

static void start(uint32_t target) {
    atomic_store(&ring_w, 0);
    atomic_store(&ring_r, 0);
    atomic_store(&st_resync, 0);
    atomic_store(&st_slip, 0);
    primed = 0;
    fadein = 0;
    target_frames = target;
}

/* The ring holds far more than the target when a callback asks for block frames. Prints how far
 * the read ends past the write position: 0 or less means it read only written frames. */
static void check_resync(uint32_t target, uint32_t block_frames) {
    start(target);
    push(target);
    callback(block_frames); /* reaches the target: from now on the callback plays */
    push(1000);
    uint64_t written = atomic_load(&ring_w);
    callback(block_frames);
    int64_t past_write = (int64_t)(atomic_load(&ring_r) - written);
    printf("resync_%u resyncs=%llu past_write=%lld\n", block_frames,
           (unsigned long long)atomic_load(&st_resync), (long long)past_write);
}

/* A graph cycle that never ran leaves a block more than the target in the ring. A fill a little
 * above the target is arrival jitter. Prints the resyncs after each case and the fill that the
 * read after the missed cycle leaves. */
static void check_missed_cycle(void) {
    start(576);
    push(576);
    callback(480); /* reaches the target */
    callback(480); /* plays at the target and leaves 96 */
    push(960);     /* the frames of this cycle and of the one that never ran */
    callback(480);
    uint64_t left = atomic_load(&ring_w) - atomic_load(&ring_r);
    uint64_t missed = atomic_load(&st_resync);
    push(480 + 67); /* 1.4 ms above the target */
    callback(480);
    printf("missed_cycle resyncs=%llu left=%llu jitter_resyncs=%llu\n", (unsigned long long)missed,
           (unsigned long long)left, (unsigned long long)(atomic_load(&st_resync) - missed));
}

/* Two slips in a row. Prints the gain of the first and of the 48th frame the second one plays. */
static void check_two_slips(void) {
    start(720);
    push(720);
    callback(480); /* reaches the target */
    callback(480); /* plays 480 frames and leaves 240 */
    callback(480); /* first slip: 240 frames, then 240 of silence */
    push(300);
    callback(480); /* second slip: 300 frames, then 180 of silence */
    printf("second_slip slips=%llu first=%.3f frame48=%.3f\n",
           (unsigned long long)atomic_load(&st_slip), gain(0), gain(47));
}

int main(void) {
    ring = calloc(RING_FRAMES * 2, sizeof *ring);
    check_resync(240, 120);
    check_resync(240, 240);
    check_resync(240, 480);
    check_missed_cycle();
    check_two_slips();
    return 0;
}
