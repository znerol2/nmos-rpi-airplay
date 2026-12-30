// Replays the saved state at start, through the node's own APIs.
#include "state_replay.h"

#include <atomic>
#include <vector>
#include "channel_map.h"
#include "cpprest/http_client.h"
#include "nmos/connection_api.h"
#include "nmos/process_utils.h"
#include "node_context.h"
#include "saved_state.h"

namespace aes67
{
    namespace
    {
        // One saved item and the request that applies it.
        struct replay_item
        {
            std::string what;  // for the log, for example "endpoint=sender" or "route=rx"
            const std::atomic<bool>* pending;
            web::http::method method;
            std::string url;
            web::json::value body;
            int tries = 0;
        };

        // A URL of the node's own APIs, on the media interface.
        std::string local_url(int port, const std::string& path)
        {
            return "http://" + g_node->iface_ip + ":" + std::to_string(port) + path;
        }

        std::string staged_url(const nmos::settings& settings, const std::string& kind,
                               const nmos::id& id)
        {
            return local_url(nmos::fields::connection_port(settings),
                             "/x-nmos/connection/v1.1/single/" + kind + "s/" +
                                 utility::conversions::to_utf8string(id) + "/staged");
        }

        std::vector<replay_item> make_replay_items(const web::json::value& saved,
                                                   const nmos::settings& settings)
        {
            const auto& id = g_node->id;
            std::vector<replay_item> items;
            if (g_pending.receiver)
                items.push_back(
                    {"endpoint=receiver", &g_pending.receiver, web::http::methods::PATCH,
                     staged_url(settings, "receiver", id.receiver), saved.at(U("receiver"))});
            if (g_pending.sender)
                items.push_back({"endpoint=sender", &g_pending.sender, web::http::methods::PATCH,
                                 staged_url(settings, "sender", id.sender), saved.at(U("sender"))});
            if (g_pending.route)
            {
                const auto route = saved_route(saved);
                items.push_back({"route=" + route, &g_pending.route, web::http::methods::POST,
                                 local_url(nmos::fields::channelmapping_port(settings),
                                           "/x-nmos/channelmapping/v1.0/map/activations"),
                                 make_route_activation(route)});
            }
            return items;
        }

        // The HTTP status of a request to the node's own API, or 0 when it didn't answer.
        int local_request(const web::http::method& method, const std::string& url,
                          const web::json::value& body)
        {
            web::http::client::http_client_config config;
            // Longer than the adapter client's wait for a change, so an activation answers first.
            config.set_timeout(std::chrono::seconds(30));
            try
            {
                web::http::client::http_client client(
                    web::uri(utility::conversions::to_string_t(url)), config);
                auto response =
                    body.is_null() ? client.request(method) : client.request(method, U(""), body);
                return response.get().status_code();
            }
            catch (const std::exception&)
            {
                return 0;
            }
        }

        // Waits the given time, and says whether the node stops meanwhile.
        bool wait_or_stop(nmos::node_model& model, int seconds)
        {
            auto lock = model.read_lock();
            return nmos::details::wait_for(model.shutdown_condition, lock,
                                           bst::chrono::seconds(seconds),
                                           [&] { return model.shutdown; });
        }

        // Waits until the Connection API answers, and says whether the node stopped meanwhile.
        bool wait_for_connection_api(nmos::node_model& model)
        {
            const auto url = local_url(nmos::fields::connection_port(model.settings),
                                       "/x-nmos/connection/v1.1/single/receivers/");
            while (200 != local_request(web::http::methods::GET, url, web::json::value::null()))
                if (wait_or_stop(model, 1))
                    return true;
            return false;
        }

        void drop_done_items(std::vector<replay_item>& items, slog::base_gate& gate)
        {
            for (auto it = items.begin(); it != items.end();)
            {
                if (*it->pending)
                {
                    ++it;
                    continue;
                }
                slog::log<slog::severities::info>(gate, SLOG_FLF)
                    << "comp=nmos event=resume " << it->what << " tries=" << it->tries;
                it = items.erase(it);
            }
        }
    }  // namespace

    void resume_saved_state(const web::json::value& saved, nmos::node_model& model,
                            slog::base_gate& gate)
    {
        if (wait_for_connection_api(model))
            return;
        auto items = make_replay_items(saved, model.settings);
        while (!items.empty())
        {
            for (auto& item : items)
                if (*item.pending)
                {
                    ++item.tries;
                    local_request(item.method, item.url, item.body);
                }
            drop_done_items(items, gate);
            if (!items.empty() && wait_or_stop(model, 5))
                return;
        }
    }
}  // namespace aes67
