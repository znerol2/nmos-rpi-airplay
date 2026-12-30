// IS-05 staging validation: refuses at staging what the adapter would refuse.
#ifndef AES67_NMOS_PATCH_VALIDATOR_H
#define AES67_NMOS_PATCH_VALIDATOR_H

#include "nmos/connection_api.h"

namespace aes67
{
    // Checks the addresses and ports of a staged request, so that a refused request leaves
    // /staged alone.
    nmos::details::connection_resource_patch_validator make_patch_validator();
}  // namespace aes67

#endif
