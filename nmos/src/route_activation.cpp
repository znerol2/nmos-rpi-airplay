// IS-08 activation: sends a route change that a controller made to the adapter.
#include "route_activation.h"

#include "adapter_status.h"
#include "channel_map.h"
#include "json_access.h"
#include "nmos/channelmapping_resources.h"
#include "node_context.h"
#include "saved_state.h"

namespace aes67
{
    namespace
    {
        // The IS-08 output follows what the adapter plays. A refused change puts back the route
        // that was playing.
        void restore_route(slog::base_gate& gate, const std::string& wanted,
                           const std::string& error, nmos::id output_id)
        {
            const auto previous = get_cache().route;
            slog::log<slog::severities::error>(gate, SLOG_FLF)
                << nmos::stash_category(categories::node_implementation)
                << "comp=nmos event=route_failed route=" << wanted << " error=\"" << error
                << "\" restoring=" << previous;
            nmos::modify_resource(
                g_model->channelmapping_resources, output_id,
                [&](nmos::resource& output)
                {
                    nmos::fields::endpoint_active(output.data)[nmos::fields::map] =
                        nmos::make_channelmapping_active_map(route_to_pairs(previous));
                });
        }

        void accept_route(slog::base_gate& gate, const std::string& route,
                          const web::json::value& result, nmos::id output_id)
        {
            // The route is applied, by the replay or by an operator: the saved one is done.
            g_pending.route = false;
            std::string applied;
            modify_cache(
                [&](status& s)
                {
                    s.route = str_or(result, "desired", route);
                    applied = s.route;
                });
            slog::log<slog::severities::info>(gate, SLOG_FLF)
                << nmos::stash_category(categories::node_implementation)
                << "comp=nmos event=route output=" << output_id << " route=" << applied;
        }

        void activate_route(slog::base_gate& gate, const nmos::resource& output)
        {
            // nmos-cpp may move the resource while the route changes, so keep a copy of its ID
            const auto output_id = output.id;
            const auto route =
                route_from_map(nmos::fields::map(nmos::fields::endpoint_active(output.data)));
            if (route.empty() || !g_client || !g_model)
            {
                slog::log<slog::severities::error>(gate, SLOG_FLF)
                    << nmos::stash_category(categories::node_implementation)
                    << "comp=nmos event=route_unusable";
                return;
            }
            web::json::value result;
            const auto body = web::json::value_of(
                {{U("route"), web::json::value::string(utility::conversions::to_string_t(route))}});
            const auto r = patch_adapter("route", body, result);
            if (r.ok)
                accept_route(gate, route, result, output_id);
            else
                restore_route(gate, route, r.error, output_id);
        }
    }  // namespace

    nmos::channelmapping_activation_handler make_channelmapping_activation_handler(
        slog::base_gate& gate)
    {
        return [&gate](const nmos::resource& output) { activate_route(gate, output); };
    }
}  // namespace aes67
