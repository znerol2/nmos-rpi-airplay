// IS-05 activation of the sender: resolves "auto" and sends the change to the adapter.
#ifndef AES67_NMOS_SENDER_ACTIVATION_H
#define AES67_NMOS_SENDER_ACTIVATION_H

#include "nmos/resource.h"

namespace aes67
{
    // Throws when the adapter refuses, which leaves /active as it was.
    void resolve_sender(const nmos::resource& connection, web::json::value& transport_params);
}  // namespace aes67

#endif
