// Polls the adapter until the node stops.
#include "poller.h"

#include "adapter_status.h"
#include "gateway_settings.h"
#include "node_context.h"
#include "nmos/process_utils.h"
#include "saved_state.h"
#include "status_mirror.h"

namespace aes67
{
    namespace
    {
        struct poll_state
        {
            std::string last_clock_key;
            std::string last_status_key = "init";
            bool api_up = false;
        };

        void accept_status(nmos::node_model& model, slog::base_gate& gate,
                           const web::json::value& json, poll_state& poll)
        {
            const auto key = status_key(json);
            if (key != poll.last_status_key || !poll.api_up)
            {
                if (!poll.api_up)
                    slog::log<slog::severities::info>(gate, SLOG_FLF)
                        << "comp=nmos event=adapter_up";
                mirror_status(model, parse_status(json, get_cache()), poll.last_clock_key);
                poll.last_status_key = key;
            }
            poll.api_up = true;
        }

        // One poll: reads the status, then updates the resources and the state file under the
        // write lock. The caller holds no lock. generation is what activation_generation was
        // before the read.
        void poll_once(nmos::node_model& model, const web::json::value& saved,
                       slog::base_gate& gate, poll_state& poll, unsigned generation)
        {
            web::json::value json;
            const auto r = g_client->get_status(json);
            set_reachable(r.ok);
            if (!r.ok && poll.api_up)
                slog::log<slog::severities::warning>(gate, SLOG_FLF)
                    << "comp=nmos event=adapter_down error=\"" << r.error << "\"";
            auto lock = model.write_lock();
            // An activation that ran while the node was reading would be overwritten with stale
            // data: skip this round.
            if (r.ok && generation == activation_generation)
                accept_status(model, gate, json, poll);
            if (r.ok)
            {
                save_state(model, saved);
                return;
            }
            poll.api_up = false;
            poll.last_status_key = "down";
        }
    }  // namespace

    void run_poller(nmos::node_model& model, const web::json::value& saved, slog::base_gate& gate)
    {
        poll_state poll{clock_key(get_cache()), "init", get_cache().valid};
        auto lock = model.read_lock();
        while (!model.shutdown)
        {
            // Read while the lock is still held: an activation needs the lock, so one that
            // overlaps the status read raises the generation after this line.
            const auto generation = activation_generation.load();
            lock.unlock();
            poll_once(model, saved, gate, poll, generation);
            lock.lock();
            if (nmos::details::wait_for(model.shutdown_condition, lock,
                                        bst::chrono::milliseconds(config().poll_ms),
                                        [&] { return model.shutdown; }))
                break;
        }
    }
}  // namespace aes67
