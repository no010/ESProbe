#ifndef _DAP_FRAME_GUARD_H_
#define _DAP_FRAME_GUARD_H_

#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>

/**
 * @brief Validate a CMSIS-DAP request before handing it to the DAP core.
 *
 * The core trusts the request length; this bounds block-transfer counts and
 * read sizes so a malformed/oversized frame cannot overrun the response
 * buffer or read past the request buffer.
 *
 * @param max_response Size of the caller's response buffer.
 */
bool dap_request_ok(const uint8_t *req, size_t len, size_t max_response);

#endif
