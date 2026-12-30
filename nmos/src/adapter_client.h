// Client for the local AES67 adapter: HTTP/1.1 and JSON.
// docs/adapter-contract.md describes the API.
#ifndef AES67_NMOS_ADAPTER_CLIENT_H
#define AES67_NMOS_ADAPTER_CLIENT_H

#include <memory>
#include <string>
#include "cpprest/json_utils.h"

namespace aes67
{
    struct adapter_result
    {
        bool ok = false;      // transport succeeded and the status code was 2xx
        int http_status = 0;  // 0 when the adapter could not be reached
        std::string error;    // reason when !ok (the adapter's "error" field when it sent one)
    };

    class adapter_client
    {
       public:
        // timeout_ms bounds every GET. patch_timeout_ms bounds every PATCH: the adapter runs one
        // change at a time, and a change that fails answers within about 15 s.
        explicit adapter_client(const std::string& base, int timeout_ms = 2000,
                                int patch_timeout_ms = 20000);
        ~adapter_client();

        // GET /api/v1/status, one snapshot that includes the sender's SDP
        adapter_result get_status(web::json::value& status);
        // PATCH /api/v1/{sender|receiver|route}
        adapter_result patch(const std::string& endpoint, const web::json::value& patch,
                             web::json::value& result);

       private:
        struct impl;
        std::unique_ptr<impl> p;
    };
}  // namespace aes67

#endif
