// Writes the registry's address to a file, for the settings page.
#include "registration_file.h"

#include "gateway_settings.h"
#include "replace_file.h"

namespace aes67
{
    void write_registration_file(const web::uri& registry)
    {
        // An empty URI prints as "/", so it is left out.
        const auto uri = registry.is_empty()
                             ? std::string()
                             : utility::conversions::to_utf8string(registry.to_string());
        replace_file(config().registration_file, uri + "\n");
    }
}  // namespace aes67
