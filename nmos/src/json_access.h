// Reads typed fields from JSON and falls back to a default when a field is missing or mistyped.
#ifndef AES67_NMOS_JSON_ACCESS_H
#define AES67_NMOS_JSON_ACCESS_H

#include <string>
#include "cpprest/json_utils.h"

namespace aes67
{
    std::string str_or(const web::json::value& object, const char* key, const std::string& def);
    int int_or(const web::json::value& object, const char* key, int def);
    bool bool_or(const web::json::value& object, const char* key, bool def);

    // The member object, or an empty object when it is missing.
    web::json::value sub(const web::json::value& object, const char* key);
}  // namespace aes67

#endif
