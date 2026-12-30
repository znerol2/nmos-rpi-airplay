// The adapter's status as the node sees it: the parsed snapshot and the cache that the polling
// thread and the IS-05 callbacks share.
#ifndef AES67_NMOS_ADAPTER_STATUS_H
#define AES67_NMOS_ADAPTER_STATUS_H

#include <functional>
#include <string>
#include "cpprest/json_utils.h"

namespace aes67
{
    struct ptp_state
    {
        std::string gmid;  // lower case, hyphenated, empty when unknown
        int domain = 127;
        bool locked = false, traceable = false;
    };

    struct sender_state
    {
        // The activation the adapter keeps, also while the clock rules hold the sender stopped.
        bool enabled = false;
        // The clock the SDP names: "ptp", or "internal" while the sender runs on its own clock.
        std::string clock = "ptp";
        std::string dst_ip = "239.69.150.243";
        int dst_port = 5004;
        std::string src_ip;
        int src_port = 5004;
        int channels = 2, ptime_us = 1000;
        std::string encoding = "L24";
        std::string sdp;
    };

    struct receiver_state
    {
        bool active = false;
        std::string multicast_ip, source_ip, interface_ip;
        int port = 5004;
    };

    struct status
    {
        bool valid = false, reachable = true;
        ptp_state ptp;
        sender_state sender;
        receiver_state receiver;
        // What the analog output plays: "ap" (AirPlay), "rx" (network receiver) or "none".
        std::string route = "ap";
    };

    bool is_route(const std::string& route);

    // Applies a status snapshot over the previous one, which supplies the missing fields.
    status parse_status(const web::json::value& json, const status& previous);

    // Tells the poller whether the state changed. Counters and readings that move every second
    // stay out of it.
    std::string status_key(web::json::value json);

    status get_cache();
    void set_cache(const status& s);
    void set_reachable(bool up);
    void modify_cache(const std::function<void(status&)>& change);
}  // namespace aes67

#endif
