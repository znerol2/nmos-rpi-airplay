// IS-05 activation of the receiver: resolves "auto" and sends the change to the adapter.
#include "receiver_activation.h"

#include "adapter_status.h"
#include "gateway_settings.h"
#include "json_access.h"
#include "nmos/connection_resources.h"
#include "nmos/connection_api.h"
#include "nmos/json_fields.h"
#include "node_context.h"
#include "resource_text.h"

namespace aes67
{
    namespace
    {
        using web::json::value;

        std::string string_param(const value& params, const utility::string_t& key)
        {
            return params.has_field(key) && params.at(key).is_string()
                       ? utility::conversions::to_utf8string(params.at(key).as_string())
                       : std::string();
        }

        // IS-05 lets a controller connect a receiver with transport parameters alone. This
        // receiver takes one format, L24 at 48 kHz in 2 channels, so the SDP follows from the
        // parameters and a packet time that the receiver plays.
        std::string transport_only_sdp(const value& params, int ptime_us)
        {
            const auto multicast_ip = string_param(params, nmos::fields::multicast_ip);
            const auto interface_ip = string_param(params, nmos::fields::interface_ip);
            const auto source_ip = string_param(params, nmos::fields::source_ip);
            const auto port = params.at(nmos::fields::destination_port).as_integer();
            return "v=0\r\no=- 0 0 IN IP4 " + (source_ip.empty() ? interface_ip : source_ip) +
                   "\r\ns=NMOS receiver (from transport parameters)\r\nt=0 0\r\n"
                   "m=audio " +
                   std::to_string(port) + " RTP/AVP 97\r\nc=IN IP4 " +
                   (multicast_ip.empty() ? interface_ip : multicast_ip + "/32") +
                   "\r\na=rtpmap:97 L24/48000/2\r\na=ptime:" + ptime_sdp(ptime_us) + "\r\n";
        }

        value optional_param(const value& params, const utility::string_t& key)
        {
            return params.has_field(key) ? params.at(key) : value::null();
        }

        // The SDP the controller sent, which nmos-cpp checked against the receiver's caps, or one
        // made from the transport parameters.
        value receiver_sdp(const value& staged, const value& params)
        {
            if (staged.has_field(nmos::fields::transport_file))
            {
                const auto& file = staged.at(nmos::fields::transport_file);
                if (file.is_object() && file.has_field(nmos::fields::transportfile_data) &&
                    file.at(nmos::fields::transportfile_data).is_string())
                    return file.at(nmos::fields::transportfile_data);
            }
            return value::string(utility::conversions::to_string_t(
                transport_only_sdp(params, config().receiver_ptimes_us.front())));
        }

        value make_receiver_patch(const value& params, const value& staged, bool active)
        {
            value patch = value::object();
            patch[U("active")] = value::boolean(active);
            patch[U("interface_ip")] = params.at(nmos::fields::interface_ip);
            patch[U("port")] = params.at(nmos::fields::destination_port);
            patch[U("multicast_ip")] = optional_param(params, nmos::fields::multicast_ip);
            patch[U("source_ip")] = optional_param(params, nmos::fields::source_ip);
            patch[U("sdp")] = receiver_sdp(staged, params);
            return patch;
        }

        void remember_receiver(const value& answer)
        {
            modify_cache(
                [&](status& s)
                {
                    auto& st = s.receiver;
                    st.active = bool_or(answer, "active", st.active);
                    st.multicast_ip = str_or(answer, "multicast_ip", st.multicast_ip);
                    st.source_ip = str_or(answer, "source_ip", st.source_ip);
                    st.port = int_or(answer, "port", st.port);
                });
        }
    }  // namespace

    void resolve_receiver(const nmos::resource& connection, web::json::value& transport_params)
    {
        auto& params = transport_params[0];
        const auto& staged = nmos::fields::endpoint_staged(connection.data);
        const bool master_enable = nmos::fields::master_enable(staged);
        nmos::details::resolve_auto(params, nmos::fields::interface_ip,
                                    [&] { return value::string(g_node->iface_ip); });
        nmos::resolve_rtp_auto(connection.type, transport_params);
        const bool active = master_enable && nmos::fields::rtp_enabled(params);
        if (!master_enable)
        {
            // Stop only: nothing else from /staged is sent.
            value stop = value::object();
            stop[U("active")] = value::boolean(false);
            patch_adapter_or_throw("receiver", stop);
            modify_cache([](status& s) { s.receiver.active = false; });
            return;
        }
        remember_receiver(
            patch_adapter_or_throw("receiver", make_receiver_patch(params, staged, active)));
    }
}  // namespace aes67
