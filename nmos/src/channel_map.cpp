// IS-08 channel mapping: the analog output plays one input as a stereo pair, or nothing.
#include "channel_map.h"

#include "gateway_settings.h"
#include "node_context.h"
#include "node_resources.h"
#include "nmos/channelmapping_resources.h"
#include "nmos/resource.h"
#include "transport_state.h"

namespace aes67
{
    namespace
    {
        nmos::channelmapping_id in_airplay = U("input_airplay"), in_network = U("input_network"),
                                out_analog = U("output_analog");

        // "<port>_<id>", for example analog_123abc. The AirPlay input is rpi-airplay_<id>, so
        // users see which gateway it is. Without an ID, the label has no suffix.
        utility::string_t is08_label(const char* port)
        {
            const auto& suffix = config().id_suffix;
            return utility::conversions::to_string_t(
                std::string(port) + (suffix.empty() ? std::string() : "_" + suffix));
        }

        struct leg
        {
            bool routed = false;
            std::string input;
            int index = -1;
        };

        web::json::value field_or_null(const web::json::value& entry, const utility::string_t& key)
        {
            return entry.has_field(key) ? entry.at(key) : web::json::value::null();
        }

        // False when the entry is malformed. An entry with neither input nor channel is unrouted.
        bool read_leg(const web::json::value& map, int channel, leg& out)
        {
            const auto key = utility::conversions::details::to_string_t(channel);
            if (!map.has_field(key) || !map.at(key).is_object())
                return false;
            const auto input = field_or_null(map.at(key), nmos::fields::input);
            const auto index = field_or_null(map.at(key), nmos::fields::channel_index);
            if (input.is_null() && index.is_null())
                return true;
            if (!input.is_string() || !index.is_integer())
                return false;
            out = {true, utility::conversions::to_utf8string(input.as_string()),
                   index.as_integer()};
            return true;
        }

        std::string route_of_pair(const leg (&legs)[2])
        {
            if (!legs[0].routed && !legs[1].routed)
                return "none";
            if (!legs[0].routed || !legs[1].routed || legs[0].input != legs[1].input ||
                0 != legs[0].index || 1 != legs[1].index)
                return {};
            if (utility::conversions::to_utf8string(in_airplay) == legs[0].input)
                return "ap";
            if (utility::conversions::to_utf8string(in_network) == legs[0].input)
                return "rx";
            return {};
        }

        std::vector<utility::string_t> channel_labels()
        {
            return {U("Left"), U("Right")};
        }

        nmos::resource make_input(const nmos::channelmapping_id& id, const char* port,
                                  const char* description, const nmos::id& parent,
                                  const nmos::type& parent_type)
        {
            return nmos::make_channelmapping_input(
                id, is08_label(port), utility::conversions::to_string_t(description),
                {parent, parent_type}, channel_labels(), false, 2);
        }
    }  // namespace

    void set_is08_ids(const std::string& suffix)
    {
        if (suffix.empty())
            return;
        const auto tail = utility::conversions::to_string_t("_" + suffix);
        in_airplay = U("input_airplay") + tail;
        in_network = U("input_network") + tail;
        out_analog = U("output_analog") + tail;
    }

    std::vector<std::pair<nmos::channelmapping_id, uint32_t>> route_to_pairs(
        const std::string& route)
    {
        if ("ap" == route)
            return {{in_airplay, 0}, {in_airplay, 1}};
        if ("rx" == route)
            return {{in_network, 0}, {in_network, 1}};
        // an empty input ID is an unrouted channel
        return {{nmos::channelmapping_id(), 0}, {nmos::channelmapping_id(), 0}};
    }

    std::string route_from_map(const web::json::value& map)
    {
        if (!map.is_object())
            return {};
        leg legs[2];
        for (int channel = 0; channel < 2; ++channel)
            if (!read_leg(map, channel, legs[channel]))
                return {};
        return route_of_pair(legs);
    }

    web::json::value make_route_activation(const std::string& route)
    {
        using web::json::value_of;
        const auto map = nmos::make_channelmapping_active_map(route_to_pairs(route));
        return value_of(
            {{U("activation"),
              value_of({{U("mode"), web::json::value::string(U("activate_immediate"))}})},
             {U("action"), value_of({{out_analog, map}})}});
    }

    void insert_channelmapping_resources(nmos::node_model& model, const status& s,
                                         slog::base_gate& gate)
    {
        const auto& id = g_node->id;
        auto& resources = model.channelmapping_resources;
        insert_checked(resources,
                       make_input(in_airplay, "rpi-airplay", "Stereo audio received over AirPlay",
                                  id.source, nmos::types::source),
                       gate);
        insert_checked(resources,
                       make_input(in_network, "network", "Stereo audio from the AES67 receiver",
                                  id.receiver, nmos::types::receiver),
                       gate);
        // The output has no source ID: it is the DAC, not an IS-04 source. The empty input in
        // routable_inputs allows an unrouted output, which plays silence.
        insert_checked(
            resources,
            nmos::make_channelmapping_output(
                out_analog, is08_label("analog"), U("Stereo analog output of the DAC"), nmos::id(),
                channel_labels(), {in_airplay, in_network, nmos::channelmapping_id()},
                route_to_pairs(s.route)),
            gate);
    }

    bool mirror_route(nmos::node_model& model, const status& s)
    {
        bool changed = false;
        modify_resource(
            model.channelmapping_resources,
            nmos::make_channelmapping_resource_id({out_analog, nmos::types::output}),
            [&](nmos::resource& output)
            {
                auto& map = nmos::fields::endpoint_active(output.data)[nmos::fields::map];
                set_if_changed(map, nmos::make_channelmapping_active_map(route_to_pairs(s.route)),
                               changed);
            });
        return changed;
    }

    nmos::details::channelmapping_output_map_validator make_map_validator()
    {
        return [](const nmos::resource&, const web::json::value& output_map, slog::base_gate&)
        {
            if (route_from_map(output_map).empty())
                throw web::json::json_exception(
                    "this output plays one input as a pair (channel 0 to 0, 1 to 1) or nothing: "
                    "mixed inputs, swapped channels and a single unrouted channel are not "
                    "supported");
        };
    }
}  // namespace aes67
