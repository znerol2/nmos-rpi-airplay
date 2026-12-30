// Builds the IS-04 and IS-05 resources of the node: node, device, source, flow, sender, receiver.
#include "node_resources.h"

#include <algorithm>
#include "capabilities.h"
#include "cpprest/host_utils.h"
#include "channel_map.h"
#include "gateway_settings.h"
#include "nmos/capabilities.h"
#include "nmos/channels.h"
#include "nmos/connection_api.h"
#include "nmos/connection_resources.h"
#include "nmos/transport.h"
#include "nmos/format.h"
#include "nmos/group_hint.h"
#include "nmos/media_type.h"
#include "nmos/node_interfaces.h"
#include "nmos/node_resource.h"
#include "nmos/node_resources.h"
#include "resource_text.h"
#include "transport_state.h"

namespace aes67
{
    namespace
    {
        using web::json::value;

        void require_interface(const std::vector<web::hosts::experimental::host_interface>& all,
                               slog::base_gate& gate)
        {
            const auto& wanted = config().interface_name;
            const auto found = std::find_if(all.begin(), all.end(),
                                            [&](const web::hosts::experimental::host_interface& i)
                                            { return i.name == wanted; });
            if (all.end() != found)
                return;
            slog::log<slog::severities::severe>(gate, SLOG_FLF)
                << "comp=nmos event=error msg=\"interface " << wanted
                << " not found among host interfaces\"";
            throw init_failure();
        }

        void insert_node_and_device(nmos::node_model& model, const status& s, slog::base_gate& gate)
        {
            const auto& id = g_node->id;
            const auto interfaces =
                nmos::experimental::node_interfaces(nmos::get_host_interfaces(model.settings));
            auto node = nmos::make_node(id.node, make_clocks(s),
                                        nmos::make_node_interfaces(interfaces), model.settings);
            decorate(node, resource_label("AirPlay to AES67 gateway", ""),
                     "AirPlay receiver with one stereo AES67 sender and one stereo AES67 receiver");
            insert_asset_tags(node, "");
            insert_checked(model.node_resources, std::move(node), gate);
            auto device =
                nmos::make_device(id.device, id.node, {id.sender}, {id.receiver}, model.settings);
            decorate(device, resource_label("AirPlay to AES67 gateway device", ""),
                     "One stereo sender and one stereo receiver");
            insert_asset_tags(device, "device0");
            insert_checked(model.node_resources, std::move(device), gate);
        }

        void stamp_version(nmos::resource& resource)
        {
            resource.data[nmos::fields::version] =
                resource.data[nmos::fields::caps][nmos::fields::version] =
                    value(nmos::make_version());
        }

        nmos::resource make_sender(const status& s, const nmos::settings& settings)
        {
            const auto& id = g_node->id;
            const auto manifest_href =
                nmos::experimental::make_manifest_api_manifest(id.sender, settings);
            auto sender =
                nmos::make_sender(id.sender, id.flow, nmos::transports::rtp, id.device,
                                  manifest_href.to_string(), {config().interface_name}, settings);
            decorate(sender, resource_label("AirPlay audio sender", "sender"),
                     "ST 2110-30 / AES67 linear PCM, 2 channels, " +
                         ptime_label(config().sender_ptime_us));
            sender.data[nmos::fields::caps] = make_sender_caps();
            stamp_version(sender);
            insert_asset_tags(sender, "sender");
            web::json::push_back(sender.data[nmos::fields::tags][nmos::fields::group_hint],
                                 nmos::make_group_hint({group_name(), U("Sender")}));
            nmos::set_resource_subscription(sender, s.sender.enabled, {}, nmos::tai_now());
            return sender;
        }

        nmos::resource make_sender_connection(const status& s)
        {
            auto connection = nmos::make_connection_rtp_sender(g_node->id.sender, false);
            auto& constraints = nmos::fields::endpoint_constraints(connection.data)[0];
            constraints[nmos::fields::source_ip] =
                web::json::value_of({{nmos::fields::constraint_enum,
                                      web::json::value_of({value::string(g_node->iface_ip)})}});
            constraints[nmos::fields::destination_port] =
                web::json::value_of({{nmos::fields::constraint_minimum, 1024},
                                     {nmos::fields::constraint_maximum, 65534}});
            auto sender_state = s.sender;
            if (sender_state.src_ip.empty())
                sender_state.src_ip = g_node->iface_ip;
            apply_sender_state(connection, sender_state, g_node->iface_ip);
            connection.data[nmos::fields::endpoint_transportfile] =
                nmos::make_connection_rtp_sender_transportfile(
                    utility::conversions::to_string_t(std::string("")));
            return connection;
        }

        void insert_sender(nmos::node_model& model, const status& s, slog::base_gate& gate)
        {
            insert_checked(model.node_resources, make_sender(s, model.settings), gate);
            insert_checked(model.connection_resources, make_sender_connection(s), gate);
        }

        // The receiver offers L24 stereo at 48 kHz. L16 stays out because the adapter has not
        // shown it to work.
        nmos::resource make_receiver(const nmos::settings& settings)
        {
            const auto& id = g_node->id;
            auto receiver = nmos::make_audio_receiver(id.receiver, id.device, nmos::transports::rtp,
                                                      {config().interface_name}, 24, settings);
            receiver.data[nmos::fields::caps][nmos::fields::constraint_sets] = make_receiver_caps();
            stamp_version(receiver);
            decorate(receiver, resource_label("AES67 audio receiver", "receiver"),
                     "Plays one AES67 stereo stream on the analog output");
            insert_asset_tags(receiver, "receiver");
            web::json::push_back(receiver.data[nmos::fields::tags][nmos::fields::group_hint],
                                 nmos::make_group_hint({group_name(), U("Receiver")}));
            return receiver;
        }

        nmos::resource make_receiver_connection(const status& s)
        {
            auto connection = nmos::make_connection_rtp_receiver(g_node->id.receiver, false);
            nmos::fields::endpoint_constraints(connection.data)[0][nmos::fields::interface_ip] =
                web::json::value_of({{nmos::fields::constraint_enum,
                                      web::json::value_from_elements(std::vector<web::json::value>{
                                          value::string(g_node->iface_ip)})}});
            apply_receiver_state(connection, s.receiver, g_node->iface_ip);
            return connection;
        }

        void insert_receiver(nmos::node_model& model, const status& s, slog::base_gate& gate)
        {
            insert_checked(model.node_resources, make_receiver(model.settings), gate);
            insert_checked(model.connection_resources, make_receiver_connection(s), gate);
        }
    }  // namespace

    web::json::value make_clocks(const status& s)
    {
        auto clocks = web::json::value_of({nmos::make_internal_clock(nmos::clock_names::clk0)});
        if (!s.ptp.gmid.empty())
            web::json::push_back(
                clocks, nmos::make_ptp_clock(nmos::clock_names::clk(1), s.ptp.traceable, s.ptp.gmid,
                                             s.ptp.locked));
        return clocks;
    }

    nmos::clock_name source_clock(const status& s)
    {
        const bool own_clock = s.ptp.gmid.empty() || "internal" == s.sender.clock;
        return own_clock ? nmos::clock_names::clk0 : nmos::clock_names::clk(1);
    }

    nmos::resource make_source(const ids& id, const status& s, const nmos::settings& settings)
    {
        auto source = nmos::make_audio_source(
            id.source, id.device, source_clock(s), nmos::rational(48000, 1),
            {{U("Left"), nmos::channel_symbols::L}, {U("Right"), nmos::channel_symbols::R}},
            settings);
        decorate(source, resource_label("AirPlay audio source", "source"),
                 "Stereo audio received over AirPlay");
        return source;
    }

    void insert_checked(nmos::resources& resources, nmos::resource&& resource,
                        slog::base_gate& gate)
    {
        const std::pair<nmos::id, nmos::type> id_type{resource.id, resource.type};
        if (insert_resource(resources, std::move(resource)).second)
            return;
        slog::log<slog::severities::severe>(gate, SLOG_FLF)
            << "comp=nmos event=error msg=\"model update error\" resource=" << id_type;
        throw init_failure();
    }

    void insert_node_resources(nmos::node_model& model, const status& s, slog::base_gate& gate)
    {
        auto lock = model.write_lock();
        const auto& id = g_node->id;
        require_interface(nmos::get_host_interfaces(model.settings), gate);
        insert_node_and_device(model, s, gate);
        insert_checked(model.node_resources, make_source(id, s, model.settings), gate);
        auto flow = nmos::make_raw_audio_flow(id.flow, id.source, id.device, 48000,
                                              nmos::media_types::audio_L(24), 24, model.settings);
        decorate(flow, resource_label("AirPlay audio flow", "flow"),
                 "Linear PCM, 24 bit, 48 kHz, 2 channels");
        insert_checked(model.node_resources, std::move(flow), gate);
        insert_sender(model, s, gate);
        insert_receiver(model, s, gate);
        insert_channelmapping_resources(model, s, gate);
        model.notify();
        slog::log<slog::severities::info>(gate, SLOG_FLF)
            << "comp=nmos event=resources node=" << id.node << " device=" << id.device
            << " source=" << id.source << " flow=" << id.flow << " sender=" << id.sender
            << " receiver=" << id.receiver;
    }
}  // namespace aes67
