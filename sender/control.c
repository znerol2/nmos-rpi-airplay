/* Serves the sender's control socket: one command line in, one JSON line out per connection. */
#include <errno.h>
#include <stdint.h>
#include <string.h>
#include <sys/socket.h>
#include <sys/time.h>
#include <sys/stat.h>
#include <sys/un.h>
#include <unistd.h>
#include <stdio.h>

#include "control.h"

/* Status is formatted from a copy, so the lock is held only to copy or change the state. */
static void answer_command(const char *line, char *out, size_t n) {
    if (!strcmp(line, "status")) {
        pthread_mutex_lock(&sender_lock);
        struct sender_state snapshot = shared;
        pthread_mutex_unlock(&sender_lock);
        format_status(&snapshot, out, n);
        return;
    }
    pthread_mutex_lock(&sender_lock);
    handle_command(line, &shared, out, n);
    pthread_mutex_unlock(&sender_lock);
}

/* Removes what an earlier run left at the path, but only if it is a socket. */
static int clear_old_socket(const char *path) {
    struct stat st;
    if (lstat(path, &st))
        return errno == ENOENT ? 0 : -1;
    if (!S_ISSOCK(st.st_mode)) {
        fprintf(stderr, "--control: %s exists and is not a socket\n", path);
        return -1;
    }
    return unlink(path);
}

int open_control_socket(const char *path) {
    struct sockaddr_un addr = {.sun_family = AF_UNIX};
    if (strlen(path) >= sizeof addr.sun_path) {
        fprintf(stderr, "--control path is too long for a Unix socket\n");
        return -1;
    }
    strcpy(addr.sun_path, path);
    if (clear_old_socket(path)) {
        perror("--control");
        return -1;
    }
    int fd = socket(AF_UNIX, SOCK_STREAM, 0);
    if (fd < 0 || bind(fd, (struct sockaddr *)&addr, sizeof addr) || listen(fd, 4) ||
        chmod(path, 0600)) {
        perror("--control");
        if (fd >= 0)
            close(fd);
        return -1;
    }
    return fd;
}

/* Reads up to a newline or the end of the input. A client that stalls or sends too much is
 * dropped. */
static int read_line(int conn, char *line, size_t size) {
    size_t have = 0;
    while (have < size - 1 && !memchr(line, '\n', have)) {
        ssize_t n = read(conn, line + have, size - 1 - have);
        if (n < 0)
            return -1;
        if (n == 0)
            break;
        have += (size_t)n;
    }
    line[have] = 0;
    char *newline = strchr(line, '\n');
    if (newline)
        *newline = 0;
    else if (have == size - 1)
        return -1;
    return 0;
}

static void serve_connection(int conn) {
    struct timeval timeout = {.tv_sec = 1};
    setsockopt(conn, SOL_SOCKET, SO_RCVTIMEO, &timeout, sizeof timeout);
    char line[128], out[1024];
    if (read_line(conn, line, sizeof line) == 0) {
        answer_command(line, out, sizeof out - 1); /* room for the newline */
        strcat(out, "\n");
        if (write(conn, out, strlen(out)) < 0) {
        }
    }
    close(conn);
}

void *control_thread(void *arg) {
    int listener = (int)(intptr_t)arg;
    for (;;) {
        int conn = accept(listener, NULL, NULL);
        if (conn >= 0)
            serve_connection(conn);
    }
}
