/* The receiver's PipeWire stream: sets it up, starts it and stops it. */
#include "stream.h"

#include <stdio.h>

#ifndef HAVE_PIPEWIRE

int stream_open(const struct options *o) {
    (void)o;
    fprintf(stderr, "--pw-node needs a build with -DHAVE_PIPEWIRE\n");
    return 2;
}

void stream_close(void) {}

#else

#include <errno.h>
#include <pipewire/pipewire.h>
#include <spa/param/audio/format-utils.h>
#include <spa/utils/result.h>
#include <stdlib.h>
#include <string.h>

#include "callback.h"
#include "ring.h"

static struct pw_thread_loop *pw_loop;
static struct pw_context *pw_ctx;
static struct pw_core *pw_core;
static struct pw_stream *pw_strm;
static struct spa_hook pw_stream_listener;

static void on_state(void *data, enum pw_stream_state old, enum pw_stream_state state,
                     const char *error) {
    (void)data;
    (void)old;
    fprintf(stderr, "pipewire stream state: %s%s%s\n", pw_stream_state_as_string(state),
            error ? " error: " : "", error ? error : "");
    if (state == PW_STREAM_STATE_PAUSED)
        pw_stream_set_active(pw_strm, true); /* always process, like PipeWire's rtp-source */
}

static const struct pw_stream_events stream_events = {
    PW_VERSION_STREAM_EVENTS, .process = callback_process, .state_changed = on_state};

static int connect_core(void) {
    pw_init(NULL, NULL);
    pw_loop = pw_thread_loop_new("rtp_rx-pw", NULL);
    if (!pw_loop) {
        fprintf(stderr, "cannot create the PipeWire loop: %s\n", strerror(errno));
        return -1;
    }
    pw_thread_loop_lock(pw_loop);
    pw_ctx = pw_context_new(pw_thread_loop_get_loop(pw_loop), NULL, 0);
    if (!pw_ctx) {
        fprintf(stderr, "cannot create the PipeWire context: %s\n", strerror(errno));
        return -1;
    }
    if (pw_thread_loop_start(pw_loop) < 0) {
        fprintf(stderr, "pw_thread_loop_start failed\n");
        return -1;
    }
    pw_core = pw_context_connect(pw_ctx, NULL, 0);
    if (!pw_core) {
        fprintf(stderr, "cannot connect to PipeWire: %s\n", strerror(errno));
        pw_thread_loop_unlock(pw_loop);
        return -1;
    }
    return 0;
}

/* The autoconnect flag makes PipeWire create the ports, as its own rtp-source module does. The
 * gateway has no policy manager, so its route script links the node. */
static int connect_stream(const char *node_name) {
    struct pw_properties *props = pw_properties_new(
        PW_KEY_NODE_NAME, node_name, PW_KEY_MEDIA_CLASS, "Audio/Source", PW_KEY_MEDIA_TYPE, "Audio",
        PW_KEY_MEDIA_CATEGORY, "Capture", PW_KEY_NODE_ALWAYS_PROCESS, "true", PW_KEY_NODE_VIRTUAL,
        "false", PW_KEY_NODE_DESCRIPTION, "AES67 receive", NULL);
    pw_strm = pw_stream_new(pw_core, node_name, props);
    if (!pw_strm) {
        fprintf(stderr, "cannot create the PipeWire stream: %s\n", strerror(errno));
        return -1;
    }
    callback_attach(pw_strm);
    pw_stream_add_listener(pw_strm, &pw_stream_listener, &stream_events, NULL);
    uint8_t pod_buf[1024];
    struct spa_pod_builder pb = SPA_POD_BUILDER_INIT(pod_buf, sizeof pod_buf);
    const struct spa_pod *params[1];
    params[0] = spa_format_audio_raw_build(
        &pb, SPA_PARAM_EnumFormat,
        &SPA_AUDIO_INFO_RAW_INIT(.format = SPA_AUDIO_FORMAT_S32, .rate = 48000, .channels = 2,
                                 .position = {SPA_AUDIO_CHANNEL_FL, SPA_AUDIO_CHANNEL_FR}));
    return pw_stream_connect(
        pw_strm, PW_DIRECTION_OUTPUT, PW_ID_ANY,
        PW_STREAM_FLAG_AUTOCONNECT | PW_STREAM_FLAG_MAP_BUFFERS | PW_STREAM_FLAG_RT_PROCESS, params,
        1);
}

static int start_pipewire(const char *node_name) {
    if (connect_core() < 0)
        return -1;
    int res = connect_stream(node_name);
    pw_thread_loop_unlock(pw_loop);
    if (res < 0) {
        fprintf(stderr, "pw_stream_connect: %s\n", spa_strerror(res));
        return -1;
    }
    return 0;
}

int stream_open(const struct options *o) {
    int rc = options_target_frames(o, &target_frames);
    if (rc != 0)
        return rc;
    ring = calloc(RING_FRAMES * 2, sizeof *ring);
    if (!ring) {
        fprintf(stderr, "cannot allocate the ring: %s\n", strerror(errno));
        return 1;
    }
    ring_enabled = 1;
    return start_pipewire(o->pw_node) < 0 ? 1 : 0;
}

void stream_close(void) {
    pw_thread_loop_lock(pw_loop);
    pw_stream_destroy(pw_strm);
    pw_core_disconnect(pw_core);
    pw_context_destroy(pw_ctx);
    pw_thread_loop_unlock(pw_loop);
    pw_thread_loop_stop(pw_loop);
    pw_thread_loop_destroy(pw_loop);
    pw_deinit();
}

#endif
