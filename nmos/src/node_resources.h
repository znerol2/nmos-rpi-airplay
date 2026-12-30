// Builds the IS-04 and IS-05 resources of the node: node, device, source, flow, sender, receiver.
#ifndef AES67_NMOS_NODE_RESOURCES_H
#define AES67_NMOS_NODE_RESOURCES_H

#include "adapter_status.h"
#include "nmos/clock_name.h"
#include "nmos/model.h"
#include "node_context.h"

namespace aes67
{
    // Thrown after the log says why the node can't build its resources.
    struct init_failure
    {
    };

    // The internal clock, and the PTP clock once the adapter reports a grandmaster. The PTP time
    // comes from the adapter, never from the sound card.
    web::json::value make_clocks(const status& s);

    // The source refers to the clock that the SDP names. In holdover the sender keeps the timing
    // it started with, so that is the PTP clock while one is published, locked or not.
    nmos::clock_name source_clock(const status& s);

    nmos::resource make_source(const ids& id, const status& s, const nmos::settings& settings);

    // Throws init_failure, after it logs, when the resource can't be added.
    void insert_checked(nmos::resources& resources, nmos::resource&& resource,
                        slog::base_gate& gate);

    // Adds every resource to the model, and tells the model's listeners. Throws init_failure.
    void insert_node_resources(nmos::node_model& model, const status& s, slog::base_gate& gate);
}  // namespace aes67

#endif
