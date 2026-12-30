// Reads and writes the saved state: the connections and the route that survive a restart.
#include "saved_state.h"

#include <fstream>
#include <sstream>
#include "adapter_status.h"
#include "gateway_settings.h"
#include "nmos/connection_resources.h"
#include "nmos/transport.h"
#include "nmos/node_resources.h"
#include "node_context.h"
#include "replace_file.h"

namespace aes67
{
    pending_items g_pending;

    namespace
    {
        std::string g_last_saved;

        // What a controller would send to make this connection resource active again: an IS-05
        // staged PATCH with immediate activation.
        web::json::value make_resume_body(const nmos::resource& cr, bool is_sender)
        {
            using web::json::value;
            const auto& active = nmos::fields::endpoint_active(cr.data);
            value body = value::object();
            body[U("master_enable")] = active.at(nmos::fields::master_enable);
            body[U("transport_params")] = active.at(nmos::fields::transport_params);
            if (is_sender)
            {
                // The system picks the source port at each sender start, so a saved port would
                // change the saved state at every start. The replay doesn't need it either.
                for (auto& leg : body[U("transport_params")].as_array())
                    leg.erase(nmos::fields::source_port.key);
            }
            else
            {
                if (active.has_field(U("sender_id")))
                    body[U("sender_id")] = active.at(U("sender_id"));
                if (active.has_field(U("transport_file")))
                    body[U("transport_file")] = active.at(U("transport_file"));
            }
            body[U("activation")] =
                web::json::value_of({{U("mode"), value::string(U("activate_immediate"))}});
            return body;
        }

        void write_state_file(const web::json::value& state, const std::string& key)
        {
            const auto& file = config().state_file;
            if (file.empty() || key == g_last_saved)
                return;
            if (replace_file(file, state.serialize()))
                g_last_saved = key;
        }

        web::json::value saved_or_now(bool pending, const web::json::value& saved, const char* key,
                                      const nmos::resource& connection, bool is_sender)
        {
            return pending ? saved.at(utility::conversions::to_string_t(key))
                           : make_resume_body(connection, is_sender);
        }
    }  // namespace

    web::json::value read_state_file()
    {
        const auto& path = config().state_file;
        std::ifstream file(path);
        if (path.empty() || !file)
            return web::json::value::null();
        try
        {
            utility::stringstream_t text;
            text << file.rdbuf();
            auto state = web::json::value::parse(text);
            return state.is_object() ? state : web::json::value::null();
        }
        catch (const std::exception&)
        {
            return web::json::value::null();
        }
    }

    bool saved_active(const web::json::value& saved, const char* endpoint)
    {
        const auto key = utility::conversions::to_string_t(endpoint);
        if (!saved.is_object() || !saved.has_field(key) || !saved.at(key).is_object())
            return false;
        const auto& item = saved.at(key);
        return item.has_field(U("master_enable")) && item.at(U("master_enable")).is_boolean() &&
               item.at(U("master_enable")).as_bool();
    }

    std::string saved_route(const web::json::value& saved)
    {
        const auto& key = U("route");
        if (!saved.is_object() || !saved.has_field(key) || !saved.at(key).is_string())
            return {};
        const auto route = utility::conversions::to_utf8string(saved.at(key).as_string());
        return is_route(route) ? route : std::string();
    }

    void mark_pending(const web::json::value& saved, const nmos::settings& settings)
    {
        g_pending.receiver = saved_active(saved, "receiver");
        g_pending.sender = saved_active(saved, "sender");
        g_pending.route =
            nmos::fields::channelmapping_port(settings) > 0 && !saved_route(saved).empty();
    }

    void save_state(const nmos::node_model& model, const web::json::value& saved)
    {
        using web::json::value;
        const auto& resources = model.connection_resources;
        const auto sender = find_resource(resources, {g_node->id.sender, nmos::types::sender});
        const auto receiver =
            find_resource(resources, {g_node->id.receiver, nmos::types::receiver});
        if (resources.end() == sender || resources.end() == receiver)
            return;
        value state = value::object();
        state[U("sender")] = saved_or_now(g_pending.sender, saved, "sender", *sender, true);
        state[U("receiver")] =
            saved_or_now(g_pending.receiver, saved, "receiver", *receiver, false);
        if (nmos::fields::channelmapping_port(model.settings) > 0)
            state[U("route")] =
                g_pending.route
                    ? saved.at(U("route"))
                    : value::string(utility::conversions::to_string_t(get_cache().route));
        write_state_file(state, state.serialize());
    }
}  // namespace aes67
