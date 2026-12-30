// The IS-04 capabilities of the sender and the receiver: stereo, 48 kHz, L24.
#ifndef AES67_NMOS_CAPABILITIES_H
#define AES67_NMOS_CAPABILITIES_H

#include "cpprest/json_utils.h"

namespace aes67
{
    // BCP-004-02: stereo, 48 kHz, L24, one packet time. Nothing else is enabled.
    web::json::value make_sender_caps();

    // BCP-004-01: one labelled constraint set per packet time. A stream matches when it satisfies
    // any one set.
    web::json::value make_receiver_caps();
}  // namespace aes67

#endif
