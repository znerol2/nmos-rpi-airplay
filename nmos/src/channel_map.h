// IS-08 channel mapping: the analog output plays one input as a stereo pair, or nothing.
#ifndef AES67_NMOS_CHANNEL_MAP_H
#define AES67_NMOS_CHANNEL_MAP_H

#include <string>
#include <utility>
#include <vector>
#include "adapter_status.h"
#include "nmos/channelmapping_activation.h"
#include "nmos/channelmapping_api.h"
#include "nmos/model.h"

namespace aes67
{
    // Adds the gateway suffix to the IS-08 IDs, once at start. Without a suffix the IDs stay as
    // they are.
    void set_is08_ids(const std::string& suffix);

    // The IS-08 active map of a route ("ap", "rx" or "none").
    std::vector<std::pair<nmos::channelmapping_id, uint32_t>> route_to_pairs(
        const std::string& route);

    // The route that an IS-08 output map stands for, or empty when the map is none of the three
    // (mixed inputs, swapped channels, one channel unrouted).
    std::string route_from_map(const web::json::value& map);

    // The IS-08 activation that makes the analog output play a route.
    web::json::value make_route_activation(const std::string& route);

    // Adds the two inputs and the output to the model. The caller holds the write lock.
    void insert_channelmapping_resources(nmos::node_model& model, const status& s,
                                         slog::base_gate& gate);

    // Brings the output map in line with the route that the adapter last applied. True when it
    // changed.
    bool mirror_route(nmos::node_model& model, const status& s);

    nmos::details::channelmapping_output_map_validator make_map_validator();
}  // namespace aes67

#endif
