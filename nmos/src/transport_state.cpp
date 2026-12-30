// Copies the adapter's sender and receiver state into the IS-05 /active resources.
#include "transport_state.h"

#include "nmos/connection_resources.h"
#include "nmos/transport.h"
#include "nmos/model.h"

namespace aes67
{
    namespace
    {
        web::json::value str_or_null(const std::string& v)
        {
            return v.empty() ? web::json::value::null() : web::json::value::string(v);
        }

        void bump_version(nmos::resource& cr)
        {
            cr.data[nmos::fields::version] = web::json::value::string(nmos::make_version());
        }
    }  // namespace

    void set_if_changed(web::json::value& target, const web::json::value& v, bool& changed)
    {
        if (target.serialize() != v.serialize())
        {
            target = v;
            changed = true;
        }
    }

    bool apply_sender_state(nmos::resource& cr, const sender_state& st, const std::string& iface_ip)
    {
        using web::json::value;
        auto& active = nmos::fields::endpoint_active(cr.data);
        auto& tp = nmos::fields::transport_params(active)[0];
        bool changed = false;
        const auto enabled = value::boolean(st.enabled);
        set_if_changed(active[nmos::fields::master_enable], enabled, changed);
        set_if_changed(tp[nmos::fields::rtp_enabled], enabled, changed);
        set_if_changed(tp[nmos::fields::destination_ip], value::string(st.dst_ip), changed);
        set_if_changed(tp[nmos::fields::destination_port], value(st.dst_port), changed);
        set_if_changed(tp[nmos::fields::source_ip],
                       value::string(st.src_ip.empty() ? iface_ip : st.src_ip), changed);
        set_if_changed(tp[nmos::fields::source_port], value(st.src_port), changed);
        if (changed)
            bump_version(cr);
        return changed;
    }

    bool apply_receiver_state(nmos::resource& cr, const receiver_state& st,
                              const std::string& iface_ip)
    {
        using web::json::value;
        auto& active = nmos::fields::endpoint_active(cr.data);
        auto& tp = nmos::fields::transport_params(active)[0];
        bool changed = false;
        set_if_changed(active[nmos::fields::master_enable], value::boolean(st.active), changed);
        set_if_changed(tp[nmos::fields::rtp_enabled], value::boolean(st.active), changed);
        // /active never holds "auto": the interface and port always have concrete values, even
        // while the receiver is off.
        set_if_changed(tp[nmos::fields::interface_ip],
                       value::string(st.interface_ip.empty() ? iface_ip : st.interface_ip),
                       changed);
        set_if_changed(tp[nmos::fields::destination_port], value(st.port), changed);
        set_if_changed(tp[nmos::fields::multicast_ip],
                       st.active ? str_or_null(st.multicast_ip) : value::null(), changed);
        set_if_changed(tp[nmos::fields::source_ip],
                       st.active ? str_or_null(st.source_ip) : value::null(), changed);
        if (changed)
            bump_version(cr);
        return changed;
    }
}  // namespace aes67
