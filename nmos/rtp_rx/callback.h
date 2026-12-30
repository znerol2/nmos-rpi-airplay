/* The process callback of the receiver's PipeWire stream. */
#ifndef RTP_RX_CALLBACK_H
#define RTP_RX_CALLBACK_H

#ifdef HAVE_PIPEWIRE
#include <pipewire/pipewire.h>

/* Sets the stream the callback dequeues from and steers. Call it before the stream connects. */
void callback_attach(struct pw_stream *stream);

/* Fills one buffer from the ring. */
void callback_process(void *data);
#endif

#endif
