// The node thread: reads the adapter's start state, builds the resources, replays the saved state
// and polls the adapter until shutdown.
#include <thread>
#include "adapter_status.h"
#include "channel_map.h"
#include "gateway_settings.h"
#include "nmos/log_gate.h"
#include "node_context.h"
#include "node_implementation.h"
#include "node_resources.h"
#include "poller.h"
#include "saved_state.h"
#include "state_replay.h"
#include "cpprest/host_utils.h"

namespace aes67
{
    namespace
    {
        // Stops and joins the resume thread on every exit, also when the poller throws.
        struct ResumerGuard
        {
            nmos::node_model& model;
            std::thread thread;

            ~ResumerGuard()
            {
                if (!thread.joinable())
                    return;
                model.controlled_shutdown();
                thread.join();
            }
        };

        bool is_ipv4(const std::string& address)
        {
            return std::string::npos == address.find(':');
        }

        // The media interface can carry several IPv4 addresses, such as a link-local one and a
        // LAN one. This takes the configured host address when the interface has it, otherwise
        // the first IPv4 address.
        std::string interface_ipv4(const nmos::settings& settings)
        {
            const auto wanted =
                utility::conversions::to_utf8string(nmos::fields::host_address(settings));
            std::string first;
            for (const auto& itf : web::hosts::experimental::host_interfaces())
            {
                if (itf.name != config().interface_name)
                    continue;
                for (const auto& address : itf.addresses)
                {
                    if (!is_ipv4(address))
                        continue;
                    if (!wanted.empty() && address == wanted)
                        return address;
                    if (first.empty())
                        first = address;
                }
            }
            return first;
        }

        // The adapter's status at start. The node also starts when the adapter doesn't answer,
        // and the poller catches up once it does.
        status read_start_status(slog::base_gate& gate)
        {
            status s;
            s.sender.src_ip = g_node->iface_ip;
            for (int attempt = 0; attempt < 3; ++attempt)
            {
                web::json::value json;
                const auto r = g_client->get_status(json);
                if (r.ok)
                    return parse_status(json, s);
                slog::log<slog::severities::warning>(gate, SLOG_FLF)
                    << "comp=nmos event=adapter_unreachable attempt=" << attempt + 1 << " error=\""
                    << r.error << "\"";
                if (attempt < 2)
                    std::this_thread::sleep_for(std::chrono::milliseconds(500));
            }
            return s;
        }

        // Stops a stream that the adapter still runs from an earlier node when the saved state
        // doesn't want it.
        void stop_unwanted_streams(status& s, const web::json::value& saved, slog::base_gate& gate)
        {
            const auto stop_if_unwanted = [&](const char* endpoint, bool& running)
            {
                if (!running || saved_active(saved, endpoint))
                    return;
                web::json::value stop = web::json::value::object(), result;
                stop[U("active")] = web::json::value::boolean(false);
                const auto r = g_client->patch(endpoint, stop, result);
                slog::log<slog::severities::warning>(gate, SLOG_FLF)
                    << "comp=nmos event=stop_stale_stream endpoint=" << endpoint
                    << " ok=" << (r.ok ? "true" : "false");
                if (r.ok)
                    running = false;
            };
            stop_if_unwanted("sender", s.sender.enabled);
            stop_if_unwanted("receiver", s.receiver.active);
        }

        void init_context(nmos::node_model& model)
        {
            g_model = &model;
            set_is08_ids(config().id_suffix);
            g_client = std::make_shared<adapter_client>(config().adapter);
            g_node =
                std::make_shared<node_state>(nmos::experimental::fields::seed_id(model.settings));
            g_node->iface_ip = interface_ipv4(model.settings);
        }

        void run_node(nmos::node_model& model, slog::base_gate& gate)
        {
            init_context(model);
            auto s = read_start_status(gate);
            const auto saved = read_state_file();
            stop_unwanted_streams(s, saved, gate);
            mark_pending(saved, model.settings);
            set_cache(s);
            slog::log<slog::severities::info>(gate, SLOG_FLF)
                << "comp=nmos event=start adapter=" << config().adapter
                << " state=" << (s.valid ? "reachable" : "unreachable")
                << " iface_ip=" << g_node->iface_ip;
            insert_node_resources(model, s, gate);
            ResumerGuard resumer{model};
            if (saved.is_object())
            {
                slog::log<slog::severities::info>(gate, SLOG_FLF)
                    << "comp=nmos event=resume_start file=" << config().state_file;
                resumer.thread = std::thread([&] { resume_saved_state(saved, model, gate); });
            }
            run_poller(model, saved, gate);
        }
    }  // namespace

    void node_implementation_thread(nmos::node_model& model, slog::base_gate& gate_)
    {
        nmos::details::omanip_gate gate{gate_,
                                        nmos::stash_category(categories::node_implementation)};
        try
        {
            run_node(model, gate);
        }
        catch (const init_failure&)
        {
        }
        catch (const web::json::json_exception& e)
        {
            slog::log<slog::severities::error>(gate, SLOG_FLF) << "JSON error: " << e.what();
        }
        catch (const std::exception& e)
        {
            slog::log<slog::severities::error>(gate, SLOG_FLF)
                << "Unexpected exception: " << e.what();
        }
        catch (...)
        {
            slog::log<slog::severities::severe>(gate, SLOG_FLF) << "Unexpected unknown exception";
        }
    }
}  // namespace aes67
