// IS-05 activation of the receiver: resolves "auto" and sends the change to the adapter.
#ifndef AES67_NMOS_RECEIVER_ACTIVATION_H
#define AES67_NMOS_RECEIVER_ACTIVATION_H

#include "nmos/resource.h"

namespace aes67
{
    // Throws when the adapter refuses, which leaves /active as it was.
    void resolve_receiver(const nmos::resource& connection, web::json::value& transport_params);
}  // namespace aes67

#endif
