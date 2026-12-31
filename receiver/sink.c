/* Hands payloads to the pipe buffer and the ring. */
#define _GNU_SOURCE
#include "sink.h"

#include <errno.h>
#include <fcntl.h>
#include <stdio.h>
#include <string.h>
#include <unistd.h>

#include "ring.h"

static int out_fd = -1;
static uint8_t out_buf[512 * PKT_MAX];
static size_t out_len;
static const uint8_t zeros[PKT_MAX] = {0};

int sink_open_pipe(const char *path, int pipe_size) {
    if (!path)
        return 0;
    out_fd = open(path, O_RDWR | O_NONBLOCK);
    if (out_fd < 0) {
        fprintf(stderr, "open %s: %s\n", path, strerror(errno));
        return -1;
    }
    if (pipe_size > 0 && fcntl(out_fd, F_SETPIPE_SZ, pipe_size) < 0)
        fprintf(stderr, "F_SETPIPE_SZ %d: %s\n", pipe_size, strerror(errno));
    return 0;
}

/* A drain never exceeds the buffer in practice. If it does, the oldest audio is dropped. */
static void out_put(const uint8_t *p, size_t n) {
    while (n) {
        size_t k = n < sizeof out_buf - out_len ? n : sizeof out_buf - out_len;
        memcpy(out_buf + out_len, p, k);
        out_len += k;
        p += k;
        n -= k;
        if (out_len == sizeof out_buf)
            out_len = 0;
    }
}

void sink_pkt(const uint8_t *pay, int plen) {
    if (out_fd >= 0)
        out_put(pay, plen);
    if (ring_enabled)
        ring_push(pay, plen, 0);
}

void sink_silence(int plen) {
    if (out_fd >= 0)
        out_put(zeros, plen);
    if (ring_enabled)
        ring_push(zeros, plen, 1);
}

void sink_flush(struct stats *s) {
    if (out_fd < 0 || !out_len) {
        out_len = 0;
        return;
    }
    ssize_t w = write(out_fd, out_buf, out_len);
    if (w < 0)
        w = 0;
    s->out_bytes += w;
    s->out_drop += out_len - w;
    out_len = 0;
}
