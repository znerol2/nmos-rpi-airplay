// IS-05 staging validation: refuses at staging what the adapter would refuse.
#include "patch_validator.h"

#include <regex>
#include "nmos/connection_resources.h"
#include "nmos/json_fields.h"

namespace aes67
{
    namespace
    {
        [[noreturn]] void refuse(const std::string& key, const std::string& ip,
                                 const std::string& why)
        {
            throw web::json::json_exception(key + " " + ip + " " + why);
        }

        // Accepts a dotted-quad IPv4 address with no leading zeros that is neither 0.0.0.0, nor
        // broadcast, nor class E.
        void check_address(const std::string& key, const std::string& ip)
        {
            static const std::regex quad("^(\\d{1,3})\\.(\\d{1,3})\\.(\\d{1,3})\\.(\\d{1,3})$");
            std::smatch match;
            if (!std::regex_match(ip, match, quad))
                refuse(key, ip, "is not a dotted-quad IPv4 address");
            int octets[4];
            for (int i = 0; i < 4; ++i)
            {
                const std::string text = match[i + 1];
                octets[i] = std::stoi(text);
                if (octets[i] > 255 || (text.size() > 1 && '0' == text[0]))
                    refuse(key, ip, "is not a dotted-quad IPv4 address");
            }
            if (0 == octets[0] && 0 == octets[1] && 0 == octets[2] && 0 == octets[3])
                refuse(key, ip, "is not a usable address");
            if (octets[0] >= 240)
                refuse(key, ip, "(broadcast or class E) is not a usable address");
        }

        void check_addresses(const web::json::value& leg)
        {
            for (const auto* key : {&nmos::fields::destination_ip, &nmos::fields::multicast_ip})
            {
                if (!leg.has_field(*key) || !leg.at(*key).is_string())
                    continue;
                const auto ip = utility::conversions::to_utf8string(leg.at(*key).as_string());
                if (!ip.empty() && "auto" != ip)
                    check_address(utility::conversions::to_utf8string(*key), ip);
            }
        }

        // Any port from 1024 to 65534 is accepted, odd ones too: this sender and receiver do not
        // use RTCP, and IS-05 constraints cannot express "even".
        void check_port(const web::json::value& leg)
        {
            if (!leg.has_field(nmos::fields::destination_port) ||
                !leg.at(nmos::fields::destination_port).is_integer())
                return;
            const int port = leg.at(nmos::fields::destination_port).as_integer();
            if (port < 1024 || port > 65534)
                throw web::json::json_exception("destination_port " + std::to_string(port) +
                                                " is out of range 1024..65534");
        }
    }  // namespace

    nmos::details::connection_resource_patch_validator make_patch_validator()
    {
        return [](const nmos::resource&, const nmos::resource&, const web::json::value& staged,
                  slog::base_gate&)
        {
            if (!staged.has_field(nmos::fields::transport_params) ||
                !staged.at(nmos::fields::transport_params).is_array())
                return;
            for (const auto& leg : staged.at(nmos::fields::transport_params).as_array())
            {
                check_addresses(leg);
                check_port(leg);
            }
        };
    }
}  // namespace aes67
