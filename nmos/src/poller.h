// Polls the adapter until the node stops.
#ifndef AES67_NMOS_POLLER_H
#define AES67_NMOS_POLLER_H

#include "cpprest/json_utils.h"
#include "nmos/model.h"
#include "nmos/slog.h"

namespace aes67
{
    // Polls the adapter until the node stops, mirrors its state into the resources and keeps the
    // state file up to date.
    void run_poller(nmos::node_model& model, const web::json::value& saved, slog::base_gate& gate);
}  // namespace aes67

#endif
