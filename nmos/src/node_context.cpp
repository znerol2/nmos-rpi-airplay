// The process-wide state that the node's callbacks share, and the one way to change the adapter.
#include "node_context.h"

#include "nmos/random.h"

namespace aes67
{
    std::shared_ptr<node_state> g_node;
    std::shared_ptr<adapter_client> g_client;
    nmos::node_model* g_model = nullptr;
    std::atomic<unsigned> activation_generation{0};

    namespace
    {
        nmos::id make_id(const nmos::id& seed, const std::string& name)
        {
            return nmos::make_repeatable_id(seed, U("/x-nmos/node/") + name);
        }
    }  // namespace

    ids::ids(const nmos::id& seed)
        : node(make_id(seed, "self")),
          device(make_id(seed, "device/0")),
          source(make_id(seed, "source/audio")),
          flow(make_id(seed, "flow/audio")),
          sender(make_id(seed, "sender/audio")),
          receiver(make_id(seed, "receiver/audio"))
    {
    }

    adapter_result patch_adapter(const std::string& endpoint, const web::json::value& body,
                                 web::json::value& result)
    {
        ++activation_generation;
        return g_client->patch(endpoint, body, result);
    }

    web::json::value patch_adapter_or_throw(const std::string& endpoint,
                                            const web::json::value& body)
    {
        web::json::value result;
        const auto r = patch_adapter(endpoint, body, result);
        if (!r.ok)
            throw std::runtime_error("adapter PATCH /" + endpoint + " failed: " + r.error);
        return result;
    }
}  // namespace aes67
