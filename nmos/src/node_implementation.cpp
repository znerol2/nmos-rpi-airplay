// Wires the node's settings defaults and its nmos-cpp callbacks.
#include "node_implementation.h"

#include "auto_resolver.h"
#include "channel_map.h"
#include "cpprest/host_utils.h"
#include "gateway_settings.h"
#include "nmos/configuration_handlers.h"
#include "nmos/node_server.h"
#include "nmos/random.h"
#include "nmos/sdp_utils.h"
#include "node_context.h"
#include "patch_validator.h"
#include "registration_file.h"
#include "resource_text.h"
#include "route_activation.h"
#include "saved_state.h"

namespace aes67
{
    namespace
    {
        // The namespace of the seeds that follow a CPU serial. Fixed, so a gateway keeps its IDs.
        const nmos::id serial_namespace = U("d50895dc-ebc0-4e07-8c04-50ac18b4ee72");

        // The seed from the machine ID, for a node that knows no CPU serial.
        nmos::id machine_seed()
        {
            const auto machine = read_machine_id();
            if (machine.size() != 32)
                throw std::runtime_error(
                    "/etc/machine-id missing or malformed: cannot derive stable NMOS identifiers "
                    "(set seed_id explicitly)");
            const auto formatted = machine.substr(0, 8) + "-" + machine.substr(8, 4) + "-" +
                                   machine.substr(12, 4) + "-" + machine.substr(16, 4) + "-" +
                                   machine.substr(20, 12);
            return nmos::make_repeatable_id(formatted, U("rpi-airplay-aes67"));
        }

        nmos::id serial_seed(const std::string& serial)
        {
            return nmos::make_repeatable_id(serial_namespace,
                                            U("rpi-airplay-aes67/") + utility::s2us(serial));
        }

        // The seed follows the whole CPU serial in aes67_serial, so the IDs survive a reboot and a
        // new card. The machine ID stands in without aes67_serial.
        void insert_seed_id(nmos::settings& settings, slog::base_gate& gate)
        {
            if (settings.has_field(nmos::experimental::fields::seed_id))
                return;
            const auto& serial = config().serial;
            if (serial.empty())
                slog::log<slog::severities::warning>(gate, SLOG_FLF)
                    << nmos::stash_category(categories::node_implementation)
                    << "comp=nmos event=seed source=machine-id: aes67_serial is not set, so the "
                       "NMOS IDs follow /etc/machine-id";
            const auto seed = serial.empty() ? machine_seed() : serial_seed(serial);
            settings[nmos::experimental::fields::seed_id] = web::json::value::string(seed);
        }

        // Advertises only the media interface's IPv4 address.
        void insert_host_address(nmos::settings& settings)
        {
            if (settings.has_field(nmos::fields::host_address) ||
                settings.has_field(nmos::fields::host_addresses))
                return;
            for (const auto& itf : web::hosts::experimental::host_interfaces())
            {
                if (itf.name != config().interface_name)
                    continue;
                for (const auto& address : itf.addresses)
                    if (std::string::npos == address.find(':'))
                    {
                        settings[nmos::fields::host_addresses] =
                            web::json::value_of({web::json::value::string(address)});
                        break;
                    }
            }
        }

        void log_registration(slog::base_gate& gate, const web::uri& registry)
        {
            slog::log<slog::severities::info>(gate, SLOG_FLF)
                << nmos::stash_category(categories::node_implementation)
                << "comp=nmos event=registration registry="
                << (registry.is_empty() ? std::string("none (peer-to-peer)")
                                        : registry.to_string());
            write_registration_file(registry);
        }

        // nmos-cpp calls this only after a successful activation. Whether it came from the
        // replay or from an operator, the endpoint's saved value is done.
        nmos::connection_activation_handler make_activation_handler(slog::base_gate& gate)
        {
            return [&gate](const nmos::resource& resource, const nmos::resource& connection)
            {
                const bool is_sender = nmos::types::sender == resource.type;
                (is_sender ? g_pending.sender : g_pending.receiver) = false;
                const auto& active = nmos::fields::endpoint_active(connection.data);
                slog::log<slog::severities::info>(gate, SLOG_FLF)
                    << nmos::stash_category(categories::node_implementation)
                    << "comp=nmos event=activated resource=" << resource.id
                    << " type=" << (is_sender ? "sender" : "receiver")
                    << " master_enable=" << std::boolalpha << nmos::fields::master_enable(active)
                    << " params=" << nmos::fields::transport_params(active).serialize();
            };
        }
    }  // namespace

    void insert_default_settings(nmos::settings& settings, slog::base_gate& gate)
    {
        insert_seed_id(settings, gate);
        insert_host_address(settings);
    }

    nmos::experimental::node_implementation make_node_implementation(nmos::node_model& model,
                                                                     slog::base_gate& gate)
    {
        // The node isn't registered until its first heartbeat succeeds.
        write_registration_file({});
        return nmos::experimental::node_implementation()
            .on_load_server_certificates(
                nmos::make_load_server_certificates_handler(model.settings, gate))
            .on_load_dh_param(nmos::make_load_dh_param_handler(model.settings, gate))
            .on_load_ca_certificates(nmos::make_load_ca_certificates_handler(model.settings, gate))
            .on_registration_changed([&gate](const web::uri& registry)
                                     { log_registration(gate, registry); })
            // validates the SDP against the receiver's caps
            .on_parse_transport_file(&nmos::parse_rtp_transport_file)
            .on_validate_connection_resource_patch(make_patch_validator())
            .on_resolve_auto(make_auto_resolver())
            .on_set_transportfile(make_transportfile_setter())
            .on_validate_channelmapping_output_map(make_map_validator())
            .on_channelmapping_activated(make_channelmapping_activation_handler(gate))
            .on_connection_activated(make_activation_handler(gate));
    }
}  // namespace aes67
