// Writes the registry's address to a file, for the settings page.
#ifndef AES67_NMOS_REGISTRATION_FILE_H
#define AES67_NMOS_REGISTRATION_FILE_H

#include "cpprest/uri.h"

namespace aes67
{
    // One line: the registry's URI, or empty while the node isn't registered. Writes never
    // overlap: the first runs before any thread starts, and nmos-cpp calls the registration
    // callback with the model's write lock held.
    void write_registration_file(const web::uri& registry);
}  // namespace aes67

#endif
