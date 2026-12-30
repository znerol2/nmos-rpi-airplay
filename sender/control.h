/* The control side of the sender: a Unix socket thread and the commands it answers. The caller
 * holds sender_lock around handle_command, and passes format_status a copy of the state taken
 * under it.
 */
#ifndef SENDER_CONTROL_H
#define SENDER_CONTROL_H

#include <stddef.h>

#include "shared.h"

/* Binds the control socket at path, replacing an old socket there. Returns the listening
 * descriptor, or -1 after printing the reason. */
int open_control_socket(const char *path);

/* Serves the listening descriptor in arg, one line in and one JSON line out per connection. */
void *control_thread(void *arg);

void handle_command(const char *line, struct sender_state *st, char *out, size_t n);
void format_status(const struct sender_state *st, char *out, size_t n);

#endif
