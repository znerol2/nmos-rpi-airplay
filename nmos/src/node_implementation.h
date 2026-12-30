// aes67-nmos: NMOS Node (IS-04 v1.3, IS-05 v1.1, IS-08) with one stereo AES67 Sender and one
// stereo Receiver.
// The node never touches audio. It reads state from, and sends every IS-05 activation to, the local
// adapter (docs/adapter-contract.md describes the API). It publishes the PTP clock the
// adapter reports.
#ifndef AES67_NMOS_NODE_IMPLEMENTATION_H
#define AES67_NMOS_NODE_IMPLEMENTATION_H

#include "nmos/settings.h"

namespace slog
{
    class base_gate;
}
namespace nmos
{
    struct node_model;
    namespace experimental
    {
        struct node_implementation;
    }
}  // namespace nmos

namespace aes67
{
    // Adds seed_id (from aes67_serial, else /etc/machine-id) and host_addresses (from the media
    // interface). Call after read_settings and before nmos::insert_node_default_settings.
    void insert_default_settings(nmos::settings& settings, slog::base_gate& gate);

    // Reads the adapter, builds the Node resources, then polls the adapter until shutdown.
    void node_implementation_thread(nmos::node_model& model, slog::base_gate& gate);

    // Callbacks that wire IS-05 and IS-08 activations to the adapter.
    nmos::experimental::node_implementation make_node_implementation(nmos::node_model& model,
                                                                     slog::base_gate& gate);
}  // namespace aes67

#endif
