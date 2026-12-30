/* The definitions of the state that the sender's threads share. */
#include "shared.h"

pthread_mutex_t sender_lock = PTHREAD_MUTEX_INITIALIZER;
int32_t ring[RING_FRAMES][2];
uint64_t ring_written;
int input_ended;
struct sender_state shared;
