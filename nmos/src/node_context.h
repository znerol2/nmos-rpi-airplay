// The process-wide state that the node's callbacks share: the IDs, the media address, the adapter
// client and the model. nmos-cpp creates its callbacks before the node thread runs, so they reach
// this state through globals.
#ifndef AES67_NMOS_NODE_CONTEXT_H
#define AES67_NMOS_NODE_CONTEXT_H

#include <atomic>
#include <memory>
#include <string>
#include "adapter_client.h"
#include "nmos/model.h"
#include "nmos/slog.h"

namespace aes67
{
    namespace categories
    {
        inline const nmos::category node_implementation{"aes67_node"};
    }

    // The IS-04 IDs of the node's resources, derived from one seed so they stay stable.
    struct ids
    {
        nmos::id node, device, source, flow, sender, receiver;
        explicit ids(const nmos::id& seed);
    };

    struct node_state
    {
        ids id;
        std::string iface_ip;
        explicit node_state(const nmos::id& seed) : id(seed) {}
    };

    extern std::shared_ptr<node_state> g_node;
    extern std::shared_ptr<adapter_client> g_client;
    extern nmos::node_model* g_model;

    // While the adapter runs a change, its status shows the change half done: during a receiver
    // replacement it reports the receiver inactive for a second or more. The poller would mirror
    // that as a stop, so it skips a status that it read while one of the node's own changes ran.
    // patch_adapter() raises the generation for that.
    extern std::atomic<unsigned> activation_generation;

    // Every change that an activation asks of the adapter goes through here, in an nmos-cpp
    // callback that holds the model lock.
    adapter_result patch_adapter(const std::string& endpoint, const web::json::value& body,
                                 web::json::value& result);

    // Replaces a failed adapter call with an exception that the Connection API answers with 500.
    web::json::value patch_adapter_or_throw(const std::string& endpoint,
                                            const web::json::value& body);
}  // namespace aes67

#endif
