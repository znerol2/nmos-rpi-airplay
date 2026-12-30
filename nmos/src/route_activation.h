// IS-08 activation: sends a route change that a controller made to the adapter.
#ifndef AES67_NMOS_ROUTE_ACTIVATION_H
#define AES67_NMOS_ROUTE_ACTIVATION_H

#include "nmos/channelmapping_activation.h"
#include "nmos/slog.h"

namespace aes67
{
    // Called by nmos-cpp with the model lock held, after the active map has changed. It cannot
    // fail the request: if the adapter refuses, the map is put back.
    nmos::channelmapping_activation_handler make_channelmapping_activation_handler(
        slog::base_gate& gate);
}  // namespace aes67

#endif
