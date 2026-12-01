/**
 * @file dap_frame_guard.c
 * @brief Bounds checks shared by the WebSocket and TCP CMSIS-DAP transports.
 */
#include "main/dap_frame_guard.h"

#include "components/DAP/include/DAP.h"

bool dap_request_ok(const uint8_t *req, size_t len, size_t max_response)
{
    if (req == NULL || len < 1 || max_response < 4)
        return false;

    switch (req[0]) {
    case ID_DAP_Transfer: {
        if (len < 3)
            return false;
        size_t count = req[2];
        size_t p = 3;
        for (size_t i = 0; i < count; i++) {
            if (p >= len)
                return false;
            uint8_t op = req[p++];
            if (op & DAP_TRANSFER_TIMESTAMP)
                return false; // timestamp replies can exceed the buffer
            if (op & DAP_TRANSFER_RnW) {
                if ((op & DAP_TRANSFER_MATCH_VALUE) != 0) {
                    if (p + 4 > len)
                        return false;
                    p += 4;
                }
            } else {
                if (p + 4 > len)
                    return false;
                p += 4;
            }
        }
        return true;
    }
    case ID_DAP_TransferBlock: {
        if (len < 5)
            return false;
        uint32_t count = (uint32_t)req[2] | ((uint32_t)req[3] << 8);
        uint8_t op = req[4];
        if (op & DAP_TRANSFER_RnW)
            return count <= (max_response - 4) / 4;
        return len >= 5 + (size_t)count * 4;
    }
    case ID_DAP_QueueCommands:
    case ID_DAP_ExecuteCommands:
        return false;
    default:
        return true;
    }
}
