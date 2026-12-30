// Labels, descriptions, asset tags and packet-time text for the node's resources.
#ifndef AES67_NMOS_RESOURCE_TEXT_H
#define AES67_NMOS_RESOURCE_TEXT_H

#include <string>
#include "nmos/resource.h"

namespace aes67
{
    std::string read_machine_id();

    // Adds the asset tags; what names the resource, such as "sender", and is empty for the node.
    void insert_asset_tags(nmos::resource& resource, const std::string& what);

    void decorate(nmos::resource& resource, const std::string& label,
                  const std::string& description);

    // The label for a resource. The gateway name, when set, replaces the default label and gets
    // the suffix.
    std::string resource_label(const char* default_label, const char* suffix);

    // The group in the group hint tags of the sender and the receiver.
    utility::string_t group_name();

    double ptime_ms(int us);
    std::string ptime_label(int us);
    std::string ptime_sdp(int us);

    // The label of one constraint set: the profile this gateway was tested with, and nothing
    // wider.
    std::string ptime_set_label(int us);
}  // namespace aes67

#endif
