// Replaces a file in one step, so that a reader never sees half of it.
#ifndef AES67_NMOS_REPLACE_FILE_H
#define AES67_NMOS_REPLACE_FILE_H

#include <string>

namespace aes67
{
    // Writes text to a temporary file and renames it over file. False when either step fails.
    bool replace_file(const std::string& file, const std::string& text);
}  // namespace aes67

#endif
