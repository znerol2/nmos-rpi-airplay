// aes67-nmos: the NMOS Node process for the AirPlay to AES67 gateway.
// Usage: aes67-nmos [settings.json | '{"json":"settings"}']
#include <fstream>
#include <iostream>
#include "gateway_settings.h"
#include "nmos/api_utils.h"
#include "nmos/log_gate.h"
#include "nmos/model.h"
#include "nmos/node_server.h"
#include "nmos/process_utils.h"
#include "nmos/server.h"
#include "nmos/server_utils.h"
#include "node_implementation.h"

namespace
{
    // The argument holds the settings as JSON text, or names a file that does.
    void load_settings(nmos::node_model& model, const char* argument)
    {
        std::error_code error;
        model.settings = web::json::value::parse(utility::s2us(argument), error);
        if (!error)
            return;
        std::ifstream file(argument);
        file.exceptions(std::ios_base::failbit);
        model.settings = web::json::value::parse(file);
        model.settings.as_object();
    }

    // A negative port switches an API off (see nmos/settings.h). The node offers none of these
    // unless the settings say otherwise.
    void switch_off_unused_apis(nmos::settings& settings)
    {
        for (const auto* port :
             {&nmos::fields::events_port.key, &nmos::fields::events_ws_port.key,
              &nmos::fields::channelmapping_port.key, &nmos::fields::control_protocol_ws_port.key,
              &nmos::fields::annotation_port.key, &nmos::fields::configuration_port.key,
              &nmos::experimental::fields::settings_port.key,
              &nmos::experimental::fields::logging_port.key})
            if (!settings.has_field(*port))
                settings[*port] = web::json::value(-1);
    }

    void prepare_settings(nmos::settings& settings, slog::base_gate& gate)
    {
        switch_off_unused_apis(settings);
        aes67::read_settings(settings);
        aes67::insert_default_settings(settings, gate);
        nmos::validate_node_settings(settings);
        nmos::insert_node_default_settings(settings);
    }

    // The streams that the log gate writes to: the error log, which starts on stderr, and the
    // access log, which stays unwritten until the settings name a file for it.
    struct log_streams
    {
        std::filebuf error_file, access_file;
        std::ostream error{std::cerr.rdbuf()};
        std::ostream access{&access_file};

        // Sends each stream to its file when the settings name one.
        void redirect(nmos::experimental::log_model& log_model, const nmos::settings& settings)
        {
            send_to_file(log_model, error, error_file, nmos::fields::error_log(settings));
            send_to_file(log_model, access, access_file, nmos::fields::access_log(settings));
        }

       private:
        static void send_to_file(nmos::experimental::log_model& log_model, std::ostream& stream,
                                 std::filebuf& file, const std::string& path)
        {
            if (path.empty())
                return;
            file.open(path, std::ios_base::out | std::ios_base::app);
            auto lock = log_model.write_lock();
            stream.rdbuf(&file);
        }
    };

    void refuse_http_trace(nmos::server& server)
    {
        for (auto& listener : server.http_listeners)
            listener.support(web::http::methods::TRCE, [](web::http::http_request request)
                             { request.reply(web::http::status_codes::MethodNotAllowed); });
    }

    void serve(nmos::node_model& node_model, nmos::experimental::log_model& log_model,
               slog::base_gate& gate)
    {
        auto implementation = aes67::make_node_implementation(node_model, gate);
        auto server =
            nmos::experimental::make_node_server(node_model, implementation, log_model, gate);
        server.thread_functions.push_back([&]
                                          { aes67::node_implementation_thread(node_model, gate); });
        if (!nmos::experimental::fields::http_trace(node_model.settings))
            refuse_http_trace(server);
        nmos::server_guard guard(server);
        slog::log<slog::severities::info>(gate, SLOG_FLF) << "comp=nmos event=ready";
        nmos::details::wait_term_signal();
        slog::log<slog::severities::info>(gate, SLOG_FLF) << "comp=nmos event=stopping";
    }
}  // namespace

int main(int argc, char* argv[])
{
    nmos::node_model node_model;
    nmos::experimental::log_model log_model;
    log_streams streams;
    nmos::experimental::log_gate gate(streams.error, streams.access, log_model);

    try
    {
        slog::log<slog::severities::info>(gate, SLOG_FLF) << "comp=nmos event=starting";
        if (argc > 1)
            load_settings(node_model, argv[1]);
        prepare_settings(node_model.settings, gate);

        log_model.settings = node_model.settings;
        log_model.level = nmos::fields::logging_level(log_model.settings);
        streams.redirect(log_model, node_model.settings);
        slog::log<slog::severities::info>(gate, SLOG_FLF)
            << "comp=nmos event=settings " << node_model.settings.serialize();

        serve(node_model, log_model, gate);
    }
    catch (const web::json::json_exception& e)
    {
        slog::log<slog::severities::error>(gate, SLOG_FLF) << "JSON error: " << e.what();
        return 1;
    }
    catch (const std::exception& e)
    {
        slog::log<slog::severities::error>(gate, SLOG_FLF) << "Error: " << e.what();
        return 1;
    }
    return 0;
}
