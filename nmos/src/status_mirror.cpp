// Mirrors the adapter's status into the node's IS-04, IS-05 and IS-08 resources.
#include "status_mirror.h"

#include "channel_map.h"
#include "nmos/connection_resources.h"
#include "nmos/transport.h"
#include "nmos/connection_api.h"
#include "nmos/node_resources.h"
#include "node_context.h"
#include "node_resources.h"
#include "transport_state.h"

namespace aes67
{
    namespace
    {
        void bump_version(nmos::resource& resource)
        {
            resource.data[nmos::fields::version] = web::json::value::string(nmos::make_version());
        }

        // The clocks and the source that refers to one of them. True when they changed.
        bool mirror_clocks(nmos::node_model& model, const status& s, std::string& last_clock_key)
        {
            const auto key = clock_key(s);
            if (key == last_clock_key)
                return false;
            const auto& id = g_node->id;
            modify_resource(model.node_resources, id.node,
                            [&](nmos::resource& node)
                            {
                                node.data[nmos::fields::clocks] = make_clocks(s);
                                bump_version(node);
                            });
            auto source = make_source(id, s, model.settings);
            modify_resource(model.node_resources, id.source,
                            [&](nmos::resource& r) { r.data = std::move(source.data); });
            last_clock_key = key;
            return true;
        }

        // Keeps the receiver_id that nmos-cpp recorded at the last activation: only the active
        // flag can change outside IS-05.
        void mirror_subscription(nmos::resource& sender, bool enabled)
        {
            const auto& subscription = sender.data[U("subscription")];
            const bool was_active =
                subscription.has_field(U("active")) && subscription.at(U("active")).as_bool();
            if (was_active == enabled)
                return;
            nmos::id receiver_id;
            if (enabled && subscription.has_field(U("receiver_id")) &&
                subscription.at(U("receiver_id")).is_string())
                receiver_id = subscription.at(U("receiver_id")).as_string();
            nmos::set_resource_subscription(sender, enabled, receiver_id, nmos::tai_now());
        }

        struct sender_change
        {
            bool state = false;
            bool file = false;
        };

        // Mirrors the adapter's sender into /active and the transport file.
        sender_change mirror_sender_connection(nmos::node_model& model, const status& s)
        {
            sender_change change;
            modify_resource(
                model.connection_resources, g_node->id.sender,
                [&](nmos::resource& connection)
                {
                    change.state = apply_sender_state(connection, s.sender, g_node->iface_ip);
                    if (s.sender.sdp.empty())
                        return;
                    const auto file = nmos::make_connection_rtp_sender_transportfile(
                        utility::conversions::to_string_t(s.sender.sdp));
                    set_if_changed(connection.data[nmos::fields::endpoint_transportfile], file,
                                   change.file);
                });
            return change;
        }

        // Mirrors the adapter's sender into the IS-04 sender. True when anything changed.
        bool mirror_sender(nmos::node_model& model, const status& s)
        {
            const auto change = mirror_sender_connection(model, s);
            if (!change.state && !change.file)
                return false;
            modify_resource(model.node_resources, g_node->id.sender,
                            [&](nmos::resource& sender)
                            {
                                // A controller that keeps a copy of the transport file learns
                                // from the new version that it should read the file again.
                                if (change.file)
                                    bump_version(sender);
                                mirror_subscription(sender, s.sender.enabled);
                            });
            return true;
        }

        // Mirrors only a receiver stop made outside NMOS: the adapter reports the receiver
        // inactive while /active says active. True when anything changed.
        bool mirror_receiver(nmos::node_model& model, const status& s)
        {
            const auto& id = g_node->id;
            bool changed = false;
            modify_resource(model.connection_resources, id.receiver,
                            [&](nmos::resource& connection)
                            {
                                const auto& active = nmos::fields::endpoint_active(connection.data);
                                changed =
                                    nmos::fields::master_enable(active) && !s.receiver.active &&
                                    apply_receiver_state(connection, s.receiver, g_node->iface_ip);
                            });
            if (changed)
                modify_resource(
                    model.node_resources, id.receiver, [&](nmos::resource& receiver)
                    { nmos::set_resource_subscription(receiver, false, {}, nmos::tai_now()); });
            return changed;
        }
    }  // namespace

    std::string clock_key(const status& s)
    {
        return make_clocks(s).serialize() + "|" + source_clock(s).name;
    }

    void mirror_status(nmos::node_model& model, const status& s, std::string& last_clock_key)
    {
        set_cache(s);
        bool notify = mirror_clocks(model, s, last_clock_key);
        notify |= mirror_sender(model, s);
        notify |= mirror_receiver(model, s);
        notify |= mirror_route(model, s);
        if (notify)
            model.notify();
    }
}  // namespace aes67
