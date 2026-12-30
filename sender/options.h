/* The sender's command line: the options, their defaults and their checks. */
#ifndef SENDER_OPTIONS_H
#define SENDER_OPTIONS_H

struct sender_options {
    const char *group, *name, *stop_file, *locked_file, *dest, *bind_ip, *gm, *control_path;
    int port, utc, no_sap, ptime_us, fifo_prio, idle;
    double target_ms, high_ms, seconds;
};

/* Returns 0 on success, or the exit status to stop with after printing the reason. */
int parse_options(int argc, char **argv, struct sender_options *opt);

#endif
