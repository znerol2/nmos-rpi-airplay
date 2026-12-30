// IS-05 activation of the sender: resolves "auto" and sends the change to the adapter.
#include "sender_activation.h"

#include "adapter_status.h"
#include "json_access.h"
#include "nmos/connection_resources.h"
#include "nmos/connection_api.h"
#include "nmos/json_fields.h"
#include "node_context.h"

namespace aes67
{
    namespace
    {
        using web::json::value;

        std::string source_ip_or_interface(const sender_state& sender)
        {
            return sender.src_ip.empty() ? g_node->iface_ip : sender.src_ip;
        }

        // Adds key to the patch when the staged string differs from what the adapter has.
        void add_if_string_differs(value& patch, const char* key, const value& params,
                                   const utility::string_t& field, const std::string& current)
        {
            const auto& staged = params.at(field);
            if (staged.is_string() &&
                utility::conversions::to_utf8string(staged.as_string()) != current)
                patch[utility::conversions::to_string_t(key)] = staged;
        }

        void add_if_int_differs(value& patch, const char* key, const value& params,
                                const utility::string_t& field, int current)
        {
            const auto& staged = params.at(field);
            if (staged.is_integer() && staged.as_integer() != current)
                patch[utility::conversions::to_string_t(key)] = staged;
        }

        void resolve_sender_auto(value& params, const sender_state& cached)
        {
            nmos::details::resolve_auto(params, nmos::fields::source_ip, [&]
                                        { return value::string(source_ip_or_interface(cached)); });
            nmos::details::resolve_auto(params, nmos::fields::destination_ip,
                                        [&] { return value::string(cached.dst_ip); });
            nmos::details::resolve_auto(params, nmos::fields::destination_port,
                                        [&] { return value(cached.dst_port); });
        }

        // Sends only what differs, so that a plain enable or disable does not make the adapter
        // rebuild the sender.
        value make_sender_patch(const value& params, const sender_state& cached, bool active)
        {
            value patch = value::object();
            patch[U("active")] = value::boolean(active);
            add_if_string_differs(patch, "dst_ip", params, nmos::fields::destination_ip,
                                  cached.dst_ip);
            add_if_int_differs(patch, "dst_port", params, nmos::fields::destination_port,
                               cached.dst_port);
            add_if_string_differs(patch, "src_ip", params, nmos::fields::source_ip, cached.src_ip);
            return patch;
        }

        void remember_sender(const value& answer, value& params)
        {
            int src_port = 0;
            modify_cache(
                [&](status& s)
                {
                    auto& st = s.sender;
                    st.enabled = bool_or(answer, "active", st.enabled);
                    st.dst_ip = str_or(answer, "dst_ip", st.dst_ip);
                    st.dst_port = int_or(answer, "dst_port", st.dst_port);
                    st.src_ip = str_or(answer, "src_ip", st.src_ip);
                    st.src_port = int_or(answer, "src_port", st.src_port);
                    src_port = st.src_port;
                });
            params[nmos::fields::source_port] = value(src_port);
        }
    }  // namespace

    void resolve_sender(const nmos::resource& connection, web::json::value& transport_params)
    {
        const auto cached = get_cache().sender;
        auto& params = transport_params[0];
        const bool master_enable =
            nmos::fields::master_enable(nmos::fields::endpoint_staged(connection.data));
        resolve_sender_auto(params, cached);
        nmos::resolve_rtp_auto(connection.type, transport_params);
        const bool active = master_enable && nmos::fields::rtp_enabled(params);
        // A deactivation must work whatever stale values /staged still holds from an earlier
        // refused request: keep the current parameters and tell the adapter only to stop.
        if (!master_enable)
        {
            params[nmos::fields::destination_ip] = value::string(cached.dst_ip);
            params[nmos::fields::destination_port] = value(cached.dst_port);
            params[nmos::fields::source_ip] = value::string(source_ip_or_interface(cached));
        }
        const auto patch = make_sender_patch(params, cached, active);
        remember_sender(patch_adapter_or_throw("sender", patch), params);
    }
}  // namespace aes67
