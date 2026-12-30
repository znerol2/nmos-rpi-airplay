// IS-05 activation: fills in "auto" transport parameters and sends the change to the adapter.
#ifndef AES67_NMOS_AUTO_RESOLVER_H
#define AES67_NMOS_AUTO_RESOLVER_H

#include "nmos/connection_activation.h"
#include "nmos/connection_api.h"

namespace aes67
{
    // Resolves "auto", then sends the change to the adapter before /active changes. A throw leaves
    // /active as it was, and the Connection API answers 500.
    nmos::connection_resource_auto_resolver make_auto_resolver();

    // Publishes the sender's SDP as its transport file. When the adapter doesn't answer, the
    // previous file stays, and the poller refreshes it as soon as the adapter answers.
    nmos::connection_sender_transportfile_setter make_transportfile_setter();
}  // namespace aes67

#endif
