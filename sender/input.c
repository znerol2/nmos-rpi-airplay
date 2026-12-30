/* Reads raw or WAV-wrapped stereo S24_3LE from standard input into the shared ring. */
#include "input.h"

#include <string.h>
#include <unistd.h>

#include "shared.h"

#define BYTES_PER_FRAME 6

static ssize_t read_full(int fd, void *buf, size_t n) {
    size_t got = 0;
    while (got < n) {
        ssize_t r = read(fd, (char *)buf + got, n - got);
        if (r <= 0)
            return got ? (ssize_t)got : r;
        got += (size_t)r;
    }
    return (ssize_t)got;
}

static int skip_bytes(int fd, uint32_t size) {
    unsigned char junk[256];
    while (size > 0) {
        size_t n = size > sizeof junk ? sizeof junk : size;
        if (read_full(fd, junk, n) != (ssize_t)n)
            return -1;
        size -= (uint32_t)n;
    }
    return 0;
}

/* Skips a WAV header if the stream starts with one, since pw-cat writes WAV to a pipe. Any other
 * start is kept in carry. Returns -1 if the input ends first. */
static int skip_wav_header(int fd, unsigned char *carry, size_t *ncarry) {
    unsigned char head[12];
    if (read_full(fd, head, 12) != 12)
        return -1;
    if (memcmp(head, "RIFF", 4) != 0) {
        memcpy(carry, head, 12);
        *ncarry = 12;
        return 0;
    }
    for (;;) {
        unsigned char chunk[8];
        if (read_full(fd, chunk, 8) != 8)
            return -1;
        if (memcmp(chunk, "data", 4) == 0)
            return 0;
        uint32_t size = chunk[4] | chunk[5] << 8 | chunk[6] << 16 | (uint32_t)chunk[7] << 24;
        if (skip_bytes(fd, size) || ((size & 1) && skip_bytes(fd, 1)))
            return -1;
    }
}

static int32_t sign_extend_24(const unsigned char *p) {
    int32_t v = p[0] | p[1] << 8 | p[2] << 16;
    return (v & 0x800000) ? v | ~0xFFFFFF : v;
}

static void store_frames(const unsigned char *buf, size_t frames) {
    pthread_mutex_lock(&sender_lock);
    for (size_t i = 0; i < frames; i++) {
        for (int c = 0; c < 2; c++)
            ring[(ring_written + i) % RING_FRAMES][c] =
                sign_extend_24(buf + i * BYTES_PER_FRAME + c * 3);
    }
    ring_written += frames;
    pthread_mutex_unlock(&sender_lock);
}

void *input_thread(void *arg) {
    (void)arg;
    unsigned char buf[BYTES_PER_FRAME * 512 + 8], carry[16];
    size_t have = 0;
    int failed = skip_wav_header(0, carry, &have) != 0;
    memcpy(buf, carry, have);
    while (!failed) {
        ssize_t r = read(0, buf + have, sizeof buf - have);
        if (r <= 0)
            break;
        have += (size_t)r;
        size_t frames = have / BYTES_PER_FRAME;
        store_frames(buf, frames);
        have -= frames * BYTES_PER_FRAME;
        memmove(buf, buf + frames * BYTES_PER_FRAME, have);
    }
    pthread_mutex_lock(&sender_lock);
    input_ended = 1;
    pthread_mutex_unlock(&sender_lock);
    return NULL;
}
