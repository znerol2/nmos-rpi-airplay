// The saved state: the connections and the route that the gateway restores after a restart.
#ifndef AES67_NMOS_SAVED_STATE_H
#define AES67_NMOS_SAVED_STATE_H

#include <atomic>
#include <string>
#include "cpprest/json_utils.h"
#include "nmos/model.h"

namespace aes67
{
    // A saved item is pending from start until its endpoint is activated with success, by the
    // replay or by an operator. While it is pending, the state file keeps the saved value, so a
    // replay that keeps failing can't replace it with what the gateway does now.
    struct pending_items
    {
        std::atomic<bool> sender{false}, receiver{false}, route{false};
    };
    extern pending_items g_pending;

    // The saved state, or null when there is no usable file.
    web::json::value read_state_file();

    // Whether the saved state wants the endpoint ("sender" or "receiver") active.
    bool saved_active(const web::json::value& saved, const char* endpoint);

    // "ap", "rx" or "none", or empty when the saved state holds no usable route.
    std::string saved_route(const web::json::value& saved);

    // Marks the items that the replay applies: the active connections, and the route when the
    // node offers IS-08.
    void mark_pending(const web::json::value& saved, const nmos::settings& settings);

    // Writes the state file when the state changed. The poller calls it with the model lock held.
    // Each item holds the saved value while it is pending, otherwise what the endpoint does now.
    void save_state(const nmos::node_model& model, const web::json::value& saved);
}  // namespace aes67

#endif
