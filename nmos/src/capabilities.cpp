// The IS-04 capabilities of the sender and the receiver: stereo, 48 kHz, L24.
#include "capabilities.h"

#include "gateway_settings.h"
#include "nmos/capabilities.h"
#include "nmos/media_type.h"
#include "nmos/model.h"
#include "resource_text.h"

namespace aes67
{
    namespace
    {
        web::json::value rational_json(int n, int d)
        {
            return web::json::value_of(
                {{nmos::fields::numerator, n}, {nmos::fields::denominator, d}});
        }

        web::json::value enum_of(std::initializer_list<web::json::value> values)
        {
            return web::json::value_of(
                {{nmos::fields::constraint_enum, web::json::value_from_elements(values)}});
        }
    }  // namespace

    web::json::value make_sender_caps()
    {
        using web::json::value;
        using web::json::value_of;
        namespace c = nmos::caps;
        const int us = config().sender_ptime_us;
        auto sets = value::array();
        web::json::push_back(
            sets, value_of({{c::meta::label.key, value::string(ptime_set_label(us))},
                            {c::meta::preference.key, 20},
                            {c::meta::enabled.key, value::boolean(true)},
                            {c::format::media_type.key,
                             enum_of({value::string(nmos::media_types::audio_L(24).name)})},
                            {c::format::channel_count.key, enum_of({value(2)})},
                            {c::format::sample_rate.key, enum_of({rational_json(48000, 1)})},
                            {c::format::sample_depth.key, enum_of({value(24)})},
                            {c::transport::packet_time.key, enum_of({value(ptime_ms(us))})}}));
        return value_of({{nmos::fields::constraint_sets, sets}});
    }

    web::json::value make_receiver_caps()
    {
        using web::json::value;
        namespace c = nmos::caps;
        auto sets = value::array();
        for (const auto us : config().receiver_ptimes_us)
            web::json::push_back(
                sets,
                web::json::value_of(
                    {{c::meta::label, value::string(ptime_set_label(us))},
                     {c::meta::preference, 20},
                     {c::meta::enabled, value::boolean(true)},
                     {c::format::channel_count, nmos::make_caps_integer_constraint({2})},
                     {c::format::sample_rate, nmos::make_caps_rational_constraint({{48000, 1}})},
                     {c::format::sample_depth, nmos::make_caps_integer_constraint({24})},
                     {c::transport::packet_time,
                      nmos::make_caps_number_constraint({ptime_ms(us)})}}));
        return sets;
    }
}  // namespace aes67
