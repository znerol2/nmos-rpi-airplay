// The node's own aes67_* settings, read and checked once at start.
#ifndef AES67_NMOS_GATEWAY_SETTINGS_H
#define AES67_NMOS_GATEWAY_SETTINGS_H

#include <string>
#include <vector>
#include "nmos/settings.h"

namespace aes67
{
    struct gateway_settings
    {
        std::string adapter, interface_name;
        int poll_ms = 1000;
        std::string manufacturer, product, function, name, id_suffix, serial, state_file;
        std::string registration_file;
        int sender_ptime_us = 1000;
        std::vector<int> receiver_ptimes_us{1000, 125};
    };

    // Reads every aes67_* setting, all optional. Throws std::invalid_argument, naming the setting,
    // for a value the node can't use. Call it first.
    void read_settings(const nmos::settings& settings);

    // The settings that read_settings stored.
    const gateway_settings& config();
}  // namespace aes67

#endif
