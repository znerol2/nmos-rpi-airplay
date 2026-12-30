// Labels, descriptions, asset tags and packet-time text for the node's resources.
#include "resource_text.h"

#include <fstream>
#include "gateway_settings.h"

namespace aes67
{
    std::string read_machine_id()
    {
        std::ifstream file("/etc/machine-id");
        std::string id;
        file >> id;
        return id;
    }

    namespace
    {
        // The ID from the CPU serial, as the seed uses, else the start of the machine ID.
        std::string instance_suffix()
        {
            if (!config().id_suffix.empty())
                return config().id_suffix;
            const auto machine = read_machine_id();
            return machine.size() >= 8 ? machine.substr(0, 8) : std::string("unknown");
        }
    }  // namespace

    void insert_asset_tags(nmos::resource& resource, const std::string& what)
    {
        using web::json::value;
        using web::json::value_of;
        const auto instance = "aes67-gw-" + instance_suffix() + (what.empty() ? "" : "-" + what);
        auto& tags = resource.data[nmos::fields::tags];
        tags[U("urn:x-nmos:tag:asset:manufacturer/v1.0")] =
            value_of({value::string(config().manufacturer)});
        tags[U("urn:x-nmos:tag:asset:product/v1.0")] = value_of({value::string(config().product)});
        tags[U("urn:x-nmos:tag:asset:instance-id/v1.0")] = value_of({value::string(instance)});
        tags[U("urn:x-nmos:tag:asset:function/v1.0")] =
            value_of({value::string(config().function)});
    }

    void decorate(nmos::resource& resource, const std::string& label,
                  const std::string& description)
    {
        resource.data[nmos::fields::label] = web::json::value::string(label);
        resource.data[nmos::fields::description] = web::json::value::string(description);
    }

    std::string resource_label(const char* default_label, const char* suffix)
    {
        const auto& name = config().name;
        return name.empty() ? std::string(default_label) : (*suffix ? name + " " + suffix : name);
    }

    utility::string_t group_name()
    {
        const auto& name = config().name;
        return name.empty() ? U("AirPlay gateway") : utility::conversions::to_string_t(name);
    }

    double ptime_ms(int us)
    {
        return us / 1000.0;
    }

    std::string ptime_label(int us)
    {
        return us == 1000 ? std::string("1 ms") : std::to_string(us) + " \xC2\xB5s";
    }

    std::string ptime_sdp(int us)
    {
        return us == 1000  ? "1"
               : us == 250 ? "0.25"
               : us == 125 ? "0.125"
                           : std::to_string(ptime_ms(us));
    }

    std::string ptime_set_label(int us)
    {
        return "Stereo L24 at 48 kHz, " + ptime_label(us) + " packet time, multicast";
    }
}  // namespace aes67
