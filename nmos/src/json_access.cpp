// Reads typed fields from JSON and falls back to a default when a field is missing or mistyped.
#include "json_access.h"

namespace aes67
{
    namespace
    {
        const web::json::value* member(const web::json::value& object, const char* key)
        {
            const auto name = utility::conversions::to_string_t(key);
            if (!object.is_object() || !object.has_field(name))
                return nullptr;
            return &object.at(name);
        }
    }  // namespace

    std::string str_or(const web::json::value& object, const char* key, const std::string& def)
    {
        const auto* v = member(object, key);
        return v && v->is_string() ? utility::conversions::to_utf8string(v->as_string()) : def;
    }

    int int_or(const web::json::value& object, const char* key, int def)
    {
        const auto* v = member(object, key);
        return v && v->is_integer() ? v->as_integer() : def;
    }

    bool bool_or(const web::json::value& object, const char* key, bool def)
    {
        const auto* v = member(object, key);
        return v && v->is_boolean() ? v->as_bool() : def;
    }

    web::json::value sub(const web::json::value& object, const char* key)
    {
        const auto* v = member(object, key);
        return v ? *v : web::json::value::object();
    }
}  // namespace aes67
