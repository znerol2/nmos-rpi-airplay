// Defines, reads and checks the node's own aes67_* settings.
#include "gateway_settings.h"

#include <algorithm>
#include <sstream>

namespace aes67
{
    namespace
    {
        const web::json::field_as_string_or adapter{U("aes67_adapter"), U("http://127.0.0.1:8090")};
        const web::json::field_as_string_or interface_name{U("aes67_interface"), U("eth0")};
        const web::json::field_as_integer_or poll_ms{U("aes67_poll_ms"), 1000};
        const web::json::field_as_string_or manufacturer{U("aes67_manufacturer"),
                                                         U("rpi-airplay project")};
        const web::json::field_as_string_or product{U("aes67_product"),
                                                    U("AirPlay to AES67 gateway (Raspberry Pi 3)")};
        const web::json::field_as_string_or function{U("aes67_function"), U("Gateway")};
        // When set, replaces the gateway labels: "rpi-airplay-123abc" gives
        // "rpi-airplay-123abc sender", and so on.
        const web::json::field_as_string_or name{U("aes67_name"), U("")};
        // Unique suffix of this gateway, the last six hex digits of the CPU serial. When set, the
        // IS-08 IDs become input_airplay_<id>, input_network_<id> and output_analog_<id>, and the
        // IS-08 labels start with the gateway name, so two gateways stay distinct in a controller.
        const web::json::field_as_string_or id_suffix{U("aes67_id"), U("")};
        // The whole CPU serial, which seeds the NMOS IDs. Six hex digits would let two boards
        // share their IDs.
        const web::json::field_as_string_or serial{U("aes67_serial"), U("")};
        // File that remembers the connections and the analog route. When set, the node writes it
        // after every change and replays it at start. It must sit on storage that survives a
        // reboot, in a directory the node can write. Empty: no saved state.
        const web::json::field_as_string_or state_file{U("aes67_state_file"), U("")};
        // File that names the registry the node is registered with, for the settings page.
        const web::json::field_as_string_or registration_file{
            U("aes67_registration_file"), U("/run/aes67-gateway/nmos-registration")};
        // Packet times in microseconds. The sender's is 1000, 250 or 125. The receiver plays the
        // ones listed, 1000 and 125, separated by commas, and defaults to both. The receiver caps
        // list them in this order, and an activation without an SDP uses the first one.
        const web::json::field_as_integer_or sender_ptime_us{U("aes67_sender_ptime_us"), 1000};
        const web::json::field_as_string_or receiver_ptimes_us{U("aes67_receiver_ptimes_us"),
                                                               U("1000,125")};

        gateway_settings current;

        std::vector<int> parse_receiver_ptimes(const std::string& text)
        {
            const auto unusable = [&]
            {
                return std::invalid_argument("aes67_receiver_ptimes_us is \"" + text +
                                             "\": list 1000, 125 or both, separated by commas");
            };
            std::vector<int> list;
            std::stringstream items(text);
            for (std::string item; std::getline(items, item, ',');)
            {
                const int us = "1000" == item ? 1000 : "125" == item ? 125 : 0;
                if (0 == us || list.end() != std::find(list.begin(), list.end(), us))
                    throw unusable();
                list.push_back(us);
            }
            if (list.empty())
                throw unusable();
            return list;
        }

        void check_sender_ptime(int us)
        {
            if (us != 1000 && us != 250 && us != 125)
                throw std::invalid_argument("aes67_sender_ptime_us is " + std::to_string(us) +
                                            ": use 1000, 250 or 125");
        }

        void check_poll_ms(int ms)
        {
            if (ms <= 0)
                throw std::invalid_argument("aes67_poll_ms is " + std::to_string(ms) +
                                            ": use 1 or more");
        }
    }  // namespace

    void read_settings(const nmos::settings& settings)
    {
        const auto text = [&](const web::json::field_as_string_or& field)
        { return utility::conversions::to_utf8string(field(settings)); };
        auto& s = current;
        s.adapter = text(adapter);
        s.interface_name = text(interface_name);
        s.poll_ms = poll_ms(settings);
        check_poll_ms(s.poll_ms);
        s.manufacturer = text(manufacturer);
        s.product = text(product);
        s.function = text(function);
        s.name = text(name);
        s.id_suffix = text(id_suffix);
        s.serial = text(serial);
        s.state_file = text(state_file);
        s.registration_file = text(registration_file);
        s.sender_ptime_us = sender_ptime_us(settings);
        check_sender_ptime(s.sender_ptime_us);
        s.receiver_ptimes_us = parse_receiver_ptimes(text(receiver_ptimes_us));
    }

    const gateway_settings& config()
    {
        return current;
    }
}  // namespace aes67
