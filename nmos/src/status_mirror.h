// Mirrors the adapter's status into the node's IS-04, IS-05 and IS-08 resources.
#ifndef AES67_NMOS_STATUS_MIRROR_H
#define AES67_NMOS_STATUS_MIRROR_H

#include <string>
#include "adapter_status.h"
#include "nmos/model.h"

namespace aes67
{
    // Tells when the clock list or the source clock changes.
    std::string clock_key(const status& s);

    // Caches the status, updates the resources that differ and tells the model's listeners. The
    // caller holds the write lock.
    void mirror_status(nmos::node_model& model, const status& s, std::string& last_clock_key);
}  // namespace aes67

#endif
