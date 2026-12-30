#include "adapter_client.h"

#include <mutex>
#include "cpprest/http_client.h"

namespace aes67
{
    struct adapter_client::impl
    {
        // Two clients, so an activation PATCH never queues behind the 1 Hz poller, and a slow
        // PATCH does not make the poll time out. Each client takes one request at a time.
        web::http::client::http_client client;  // GET /status
        std::mutex mutex;
        web::http::client::http_client act_client;  // PATCH
        std::mutex act_mutex;

        static web::http::client::http_client_config config_for(int timeout_ms)
        {
            web::http::client::http_client_config config;
            config.set_timeout(std::chrono::milliseconds(timeout_ms));
            return config;
        }
        impl(const std::string& base, int timeout_ms, int patch_timeout_ms)
            : client(web::uri(utility::conversions::to_string_t(base)), config_for(timeout_ms)),
              act_client(web::uri(utility::conversions::to_string_t(base)),
                         config_for(patch_timeout_ms))
        {
        }
    };

    namespace
    {
        adapter_result failure(const std::exception& e)
        {
            adapter_result r;
            r.error = std::string("adapter unreachable: ") + e.what();
            return r;
        }

        // extract an {"error": "..."} message when the body has one
        std::string error_text(const web::http::http_response& response)
        {
            std::string text = "HTTP " + std::to_string(response.status_code());
            try
            {
                const auto body = response.extract_json().get();
                if (body.is_object() && body.has_field(U("error")) &&
                    body.at(U("error")).is_string())
                {
                    text += ": " + body.at(U("error")).as_string();
                }
            }
            catch (const std::exception&)
            {
            }
            return text;
        }
    }  // namespace

    adapter_client::adapter_client(const std::string& base, int timeout_ms, int patch_timeout_ms)
        : p(new impl(base, timeout_ms, patch_timeout_ms))
    {
    }
    adapter_client::~adapter_client() = default;

    adapter_result adapter_client::get_status(web::json::value& status)
    {
        std::lock_guard<std::mutex> lock(p->mutex);
        try
        {
            const auto response =
                p->client.request(web::http::methods::GET, U("/api/v1/status")).get();
            adapter_result r;
            r.http_status = response.status_code();
            if (response.status_code() != web::http::status_codes::OK)
            {
                r.error = error_text(response);
                return r;
            }
            status = response.extract_json().get();
            r.ok = status.is_object();
            if (!r.ok)
                r.error = "status is not a JSON object";
            return r;
        }
        catch (const std::exception& e)
        {
            return failure(e);
        }
    }

    adapter_result adapter_client::patch(const std::string& endpoint, const web::json::value& patch,
                                         web::json::value& result)
    {
        std::lock_guard<std::mutex> lock(p->act_mutex);
        try
        {
            const auto response =
                p->act_client
                    .request(web::http::methods::PATCH,
                             U("/api/v1/") + utility::conversions::to_string_t(endpoint), patch)
                    .get();
            adapter_result r;
            r.http_status = response.status_code();
            if (response.status_code() != web::http::status_codes::OK)
            {
                r.error = error_text(response);
                return r;
            }
            result = response.extract_json().get();
            r.ok = true;
            return r;
        }
        catch (const std::exception& e)
        {
            return failure(e);
        }
    }
}  // namespace aes67
