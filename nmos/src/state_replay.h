// Replays the saved state at start, through the node's own APIs.
#ifndef AES67_NMOS_STATE_REPLAY_H
#define AES67_NMOS_STATE_REPLAY_H

#include "cpprest/json_utils.h"
#include "nmos/model.h"
#include "nmos/slog.h"

namespace aes67
{
    // Applies the saved connections and route with the same validation, activation and
    // registration as a controller's request. The route is applied even when the adapter reports
    // it already, because that value can be left over from the run before the restart. Each item
    // is tried every 5 s until it is no longer pending or the node stops, because a sender start
    // waits for a valid clock and the adapter refuses it until then.
    void resume_saved_state(const web::json::value& saved, nmos::node_model& model,
                            slog::base_gate& gate);
}  // namespace aes67

#endif
