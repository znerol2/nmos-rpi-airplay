// IS-05 activation: hands "auto" resolution to the sender and receiver, and publishes the
// sender's transport file.
#include "auto_resolver.h"

#include "json_access.h"
#include "nmos/connection_resources.h"
#include "nmos/sdp_utils.h"
#include "node_context.h"
#include "receiver_activation.h"
#include "sender_activation.h"

namespace aes67
{
    nmos::connection_resource_auto_resolver make_auto_resolver()
    {
        return [](const nmos::resource&, const nmos::resource& connection,
                  web::json::value& transport_params)
        {
            if (!g_node || !g_client)
                throw std::logic_error("node not ready");
            const bool is_sender = nmos::types::sender == connection.type;
            if (connection.id != (is_sender ? g_node->id.sender : g_node->id.receiver))
                throw std::logic_error("unknown resource");
            if (is_sender)
                resolve_sender(connection, transport_params);
            else
                resolve_receiver(connection, transport_params);
        };
    }

    nmos::connection_sender_transportfile_setter make_transportfile_setter()
    {
        return [](const nmos::resource&, const nmos::resource& connection_sender,
                  web::json::value& endpoint_transportfile)
        {
            if (!g_node || connection_sender.id != g_node->id.sender)
                return;
            web::json::value status;
            if (!g_client->get_status(status).ok)
                return;
            const auto sdp = str_or(sub(status, "sender"), "sdp", "");
            if (!sdp.empty())
                endpoint_transportfile = nmos::make_connection_rtp_sender_transportfile(
                    utility::conversions::to_string_t(sdp));
        };
    }
}  // namespace aes67
