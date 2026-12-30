/* Reads the sender's command line into a struct sender_options. */
#include "options.h"

#include <arpa/inet.h>
#include <errno.h>
#include <limits.h>
#include <math.h>
#include <stddef.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#include "shared.h"

#define MAX_FIFO_MS (RING_FRAMES / 48 * 3 / 4)

enum kind { FLAG, STRING, INT, DOUBLE };

struct spec {
    const char *name;
    enum kind kind;
    size_t offset;
};

#define SPEC(name, kind, field) {name, kind, offsetof(struct sender_options, field)}

static const struct spec specs[] = {
    SPEC("--group", STRING, group),
    SPEC("--port", INT, port),
    SPEC("--name", STRING, name),
    SPEC("--utc", INT, utc),
    SPEC("--stop-file", STRING, stop_file),
    SPEC("--locked-file", STRING, locked_file),
    SPEC("--target-ms", DOUBLE, target_ms),
    SPEC("--high-ms", DOUBLE, high_ms),
    SPEC("--seconds", DOUBLE, seconds),
    SPEC("--dest", STRING, dest),
    SPEC("--bind", STRING, bind_ip),
    SPEC("--gm", STRING, gm),
    SPEC("--ptime-us", INT, ptime_us),
    SPEC("--fifo", INT, fifo_prio),
    SPEC("--no-sap", FLAG, no_sap),
    SPEC("--control", STRING, control_path),
    SPEC("--idle", FLAG, idle),
};

static const struct spec *find_spec(const char *name) {
    for (size_t i = 0; i < sizeof specs / sizeof *specs; i++)
        if (!strcmp(name, specs[i].name))
            return &specs[i];
    return NULL;
}

static int parse_int(const char *text, int *out) {
    char *end;
    errno = 0;
    long v = strtol(text, &end, 10);
    if (end == text || *end || errno || v < INT_MIN || v > INT_MAX)
        return -1;
    *out = (int)v;
    return 0;
}

static int parse_double(const char *text, double *out) {
    char *end;
    errno = 0;
    double v = strtod(text, &end);
    if (end == text || *end || errno || !isfinite(v))
        return -1;
    *out = v;
    return 0;
}

static int store(const struct spec *spec, struct sender_options *opt, const char *value) {
    char *field = (char *)opt + spec->offset;
    switch (spec->kind) {
        case FLAG:
            *(int *)field = 1;
            return 0;
        case STRING:
            *(const char **)field = value;
            return 0;
        case INT:
            return parse_int(value, (int *)field);
        case DOUBLE:
            return parse_double(value, (double *)field);
    }
    return -1;
}

static int is_ipv4(const char *text) {
    struct in_addr addr;
    return inet_pton(AF_INET, text, &addr) == 1;
}

static int check_ranges(const struct sender_options *opt) {
    int p = opt->ptime_us;
    if (p != 1000 && p != 500 && p != 250 && p != 125)
        fprintf(stderr, "--ptime-us must be 1000, 500, 250 or 125\n");
    else if (opt->port < 1 || opt->port > 65535)
        fprintf(stderr, "--port must be 1..65535\n");
    else if (opt->utc < 0 || opt->utc > 255)
        fprintf(stderr, "--utc must be 0..255\n");
    else if (opt->fifo_prio < 0 || opt->fifo_prio > 20)
        fprintf(stderr, "--fifo must be 0..20\n");
    else if (opt->seconds < 0)
        fprintf(stderr, "--seconds must not be negative\n");
    else if (opt->target_ms <= 0 || opt->target_ms >= opt->high_ms)
        fprintf(stderr, "--target-ms must be above 0 and below --high-ms\n");
    else if (opt->high_ms > MAX_FIFO_MS)
        fprintf(stderr, "--high-ms must be at most %d\n", MAX_FIFO_MS);
    else
        return 0;
    return 2;
}

static int check_options(const struct sender_options *opt) {
    if (check_ranges(opt))
        return 2;
    if (!is_ipv4(opt->group) || (opt->dest && !is_ipv4(opt->dest))) {
        fprintf(stderr, "--group and --dest must be IPv4 addresses\n");
        return 2;
    }
    return 0;
}

int parse_options(int argc, char **argv, struct sender_options *opt) {
    *opt = (struct sender_options){.group = "239.69.150.243",
                                   .name = "Pi Airplay",
                                   .port = 5004,
                                   .utc = 37,
                                   .ptime_us = 1000,
                                   .target_ms = 50,
                                   .high_ms = 150};
    for (int i = 1; i < argc; i++) {
        const struct spec *spec = find_spec(argv[i]);
        if (!spec || (spec->kind != FLAG && i + 1 >= argc)) {
            fprintf(stderr, "unknown or incomplete option %s\n", argv[i]);
            return 2;
        }
        if (store(spec, opt, spec->kind == FLAG ? NULL : argv[i + 1])) {
            fprintf(stderr, "invalid value for %s: %s\n", argv[i], argv[i + 1]);
            return 2;
        }
        i += spec->kind != FLAG;
    }
    return check_options(opt);
}
