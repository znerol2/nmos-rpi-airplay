// Parses the adapter's status snapshot and holds the shared cache of it.
#include "adapter_status.h"

#include <mutex>
#include <regex>
#include "json_access.h"

namespace aes67
{
    namespace
    {
        // "02-00-00-FF-FE-00-00-01" becomes "02-00-00-ff-fe-00-00-01", as IS-04 wants it. Empty
        // when malformed.
        std::string normalise_gmid(std::string gmid)
        {
            static const std::regex pattern("^[0-9A-Fa-f]{2}(?:-[0-9A-Fa-f]{2}){7}$");
            if (!std::regex_match(gmid, pattern))
                return {};
            for (auto& c : gmid)
                c = (char)std::tolower((unsigned char)c);
            return gmid;
        }

        void read_ptp(const web::json::value& json, ptp_state& ptp)
        {
            ptp.gmid = normalise_gmid(str_or(json, "gmid", ""));
            ptp.domain = int_or(json, "domain", ptp.domain);
            ptp.locked = bool_or(json, "locked", false) && !ptp.gmid.empty();
            ptp.traceable = bool_or(json, "traceable", false);
        }

        void read_sender(const web::json::value& json, sender_state& s)
        {
            s.enabled = bool_or(json, "enabled", s.enabled);
            s.clock = str_or(json, "clock", "ptp");
            s.dst_ip = str_or(json, "dst_ip", s.dst_ip);
            s.dst_port = int_or(json, "dst_port", s.dst_port);
            s.src_ip = str_or(json, "src_ip", s.src_ip);
            s.src_port = int_or(json, "src_port", s.src_port);
            s.channels = int_or(json, "channels", s.channels);
            s.ptime_us = int_or(json, "ptime_us", s.ptime_us);
            s.encoding = str_or(json, "encoding", s.encoding);
            // The SDP comes in the same snapshot as the clock, so the two always agree.
            s.sdp = str_or(json, "sdp", s.sdp);
        }

        void read_receiver(const web::json::value& json, receiver_state& r)
        {
            r.active = bool_or(json, "active", r.active);
            r.multicast_ip = str_or(json, "multicast_ip", r.multicast_ip);
            r.source_ip = str_or(json, "source_ip", r.source_ip);
            r.interface_ip = str_or(json, "interface_ip", r.interface_ip);
            r.port = int_or(json, "port", r.port);
        }

        void erase_fields(web::json::value& object, std::initializer_list<const char*> names)
        {
            for (const auto* name : names)
                if (object.has_field(utility::conversions::to_string_t(name)))
                    object.erase(utility::conversions::to_string_t(name));
        }

        std::mutex cache_mutex;
        status cache;
    }  // namespace

    bool is_route(const std::string& route)
    {
        return "ap" == route || "rx" == route || "none" == route;
    }

    status parse_status(const web::json::value& json, const status& previous)
    {
        status s = previous;
        s.valid = true;
        s.reachable = true;
        read_ptp(sub(json, "ptp"), s.ptp);
        read_sender(sub(json, "sender"), s.sender);
        read_receiver(sub(json, "receiver"), s.receiver);
        // The route last applied with success, which the IS-08 map and the saved state follow.
        const auto route = str_or(sub(json, "route"), "desired", s.route);
        if (is_route(route))
            s.route = route;
        return s;
    }

    std::string status_key(web::json::value json)
    {
        if (!json.is_object())
            return json.serialize();
        erase_fields(json, {"uptime_s", "ptp_detail"});
        for (const char* part : {"sender", "receiver"})
        {
            const auto name = utility::conversions::to_string_t(part);
            if (json.has_field(name) && json.at(name).is_object())
                erase_fields(json[name], {"packets", "send_errors", "underflow", "fifo_ms",
                                          "src_drop", "pt_drop", "ssrc_change"});
        }
        return json.serialize();
    }

    status get_cache()
    {
        std::lock_guard<std::mutex> lock(cache_mutex);
        return cache;
    }

    void set_cache(const status& s)
    {
        std::lock_guard<std::mutex> lock(cache_mutex);
        cache = s;
    }

    void set_reachable(bool up)
    {
        modify_cache([up](status& s) { s.reachable = up; });
    }

    void modify_cache(const std::function<void(status&)>& change)
    {
        std::lock_guard<std::mutex> lock(cache_mutex);
        change(cache);
    }
}  // namespace aes67
