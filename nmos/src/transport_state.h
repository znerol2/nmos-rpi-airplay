// Copies the adapter's sender and receiver state into the IS-05 /active resources.
#ifndef AES67_NMOS_TRANSPORT_STATE_H
#define AES67_NMOS_TRANSPORT_STATE_H

#include <string>
#include "adapter_status.h"
#include "nmos/resource.h"

namespace aes67
{
    // Sets target to v and raises changed when they differ.
    void set_if_changed(web::json::value& target, const web::json::value& v, bool& changed);

    // True when the connection resource changed.
    bool apply_sender_state(nmos::resource& cr, const sender_state& st,
                            const std::string& iface_ip);

    // A change made outside NMOS (the adapter stopped the receiver) must reach /active, but a
    // stream the adapter keeps must not be dropped. True when the connection resource changed.
    bool apply_receiver_state(nmos::resource& cr, const receiver_state& st,
                              const std::string& iface_ip);
}  // namespace aes67

#endif
