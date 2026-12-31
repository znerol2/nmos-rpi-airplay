/* Parses and checks the command line; the options are listed in the table below. */
#include "options.h"

#include <arpa/inet.h>
#include <stddef.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#include "common.h"

enum option_kind { OPT_STRING, OPT_INT, OPT_DOUBLE };

struct option_spec {
    const char *name;
    enum option_kind kind;
    size_t offset;
};

#define OPTION(name, kind, field) {name, kind, offsetof(struct options, field)}

static const struct option_spec specs[] = {
    OPTION("--iface", OPT_STRING, iface),
    OPTION("--group", OPT_STRING, group),
    OPTION("--port", OPT_INT, port),
    OPTION("--source", OPT_STRING, source),
    OPTION("--pt", OPT_STRING, payload_type),
    OPTION("--ptime-us", OPT_INT, ptime_us),
    OPTION("--wake-us", OPT_INT, wake_us),
    OPTION("--batch", OPT_INT, batch),
    OPTION("--rcvbuf", OPT_INT, rcvbuf),
    OPTION("--fifo", OPT_INT, fifo),
    OPTION("--out", OPT_STRING, out_path),
    OPTION("--pw-node", OPT_STRING, pw_node),
    OPTION("--target-ms", OPT_INT, target_ms),
    OPTION("--target-us", OPT_INT, target_us),
    OPTION("--quantum", OPT_INT, quantum),
    OPTION("--slip-us", OPT_INT, slip_us),
    OPTION("--reorder-ms", OPT_INT, reorder_ms),
    OPTION("--pipe-size", OPT_INT, pipe_size),
    OPTION("--seconds", OPT_DOUBLE, seconds),
};

static int set_option(struct options *o, const char *name, const char *value) {
    for (size_t i = 0; i < sizeof specs / sizeof *specs; i++) {
        if (strcmp(name, specs[i].name) != 0)
            continue;
        void *field = (char *)o + specs[i].offset;
        if (specs[i].kind == OPT_STRING)
            *(const char **)field = value;
        else if (specs[i].kind == OPT_INT)
            *(int *)field = atoi(value);
        else
            *(double *)field = atof(value);
        return 0;
    }
    return -1;
}

static int parse_arguments(struct options *o, int argc, char **argv) {
    for (int i = 1; i < argc; i += 2) {
        if (i + 1 >= argc || set_option(o, argv[i], argv[i + 1]) < 0) {
            fprintf(stderr, "unknown or incomplete option %s\n", argv[i]);
            return 2;
        }
    }
    return 0;
}

static int check_ranges(const struct options *o) {
    if (!o->iface || o->port < 1024 || o->port > 65534) {
        fprintf(stderr, "need --iface and --port (1024..65534)\n");
        return 2;
    }
    if (o->ptime_us && o->ptime_us != 1000 && o->ptime_us != 125) {
        fprintf(stderr, "--ptime-us must be 1000 or 125\n");
        return 2;
    }
    if (o->wake_us < 0 || o->wake_us > 100000 || o->batch < 1 || o->batch > MAX_BATCH ||
        o->rcvbuf < 65536) {
        fprintf(stderr, "bad --wake-us, --batch or --rcvbuf\n");
        return 2;
    }
    if (o->reorder_ms < 0 || o->reorder_ms > 6) {
        fprintf(stderr, "--reorder-ms must be 0..6\n");
        return 2;
    }
    return 0;
}

static int parse_stream_filter(struct options *o) {
    o->want = (struct stream_filter){.source.s_addr = htonl(INADDR_ANY), .payload_type = -1};
    o->want.payload_bytes = o->ptime_us ? o->ptime_us * 48 / 1000 * 6 : 0;
    if (o->source && (inet_pton(AF_INET, o->source, &o->want.source) != 1 ||
                      o->want.source.s_addr == htonl(INADDR_ANY))) {
        fprintf(stderr, "--source must be the IPv4 address of one sender\n");
        return 2;
    }
    if (o->payload_type) {
        char *end;
        long pt = strtol(o->payload_type, &end, 10);
        if (end == o->payload_type || *end || pt < 0 || pt > 127) {
            fprintf(stderr, "--pt must be a number from 0 to 127\n");
            return 2;
        }
        o->want.payload_type = (int)pt;
    }
    return 0;
}

int options_parse(struct options *o, int argc, char **argv) {
    *o = (struct options){.wake_us = 1000,
                          .batch = 64,
                          .rcvbuf = 4 << 20,
                          .target_ms = 20,
                          .quantum = 480,
                          .slip_us = 5000,
                          .reorder_ms = 2};
    if (parse_arguments(o, argc, argv) != 0 || check_ranges(o) != 0)
        return 2;
    return parse_stream_filter(o);
}

int options_target_frames(const struct options *o, uint32_t *frames) {
    int target_us = o->target_us ? o->target_us : o->target_ms * 1000;
    if (target_us < 1000 || target_us > 100000) {
        fprintf(stderr, "--target-ms must be 1..100 (--target-us 1000..100000)\n");
        return 2;
    }
    /* The graph takes --quantum frames in one block, so a target below one block underruns by
     * design. --quantum 0 turns the check off for tests. */
    if (o->quantum > 0 && (int64_t)target_us * 48 / 1000 < o->quantum) {
        fprintf(stderr,
                "target %d us is below one graph cycle (%d frames = %d us); "
                "raise --target-ms or pass --quantum 0 to test it\n",
                target_us, o->quantum, o->quantum * 1000 / 48);
        return 2;
    }
    *frames = (uint32_t)((uint64_t)target_us * 48 / 1000);
    return 0;
}
