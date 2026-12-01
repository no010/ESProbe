/**
 * @file dap_session.c
 * @brief Single-owner arbitration for USBIP, elaphureLink and the web DAP.
 */
#include <stdatomic.h>
#include <stdint.h>

#include "main/dap_session.h"

static _Atomic uint32_t s_owner = DAP_SESSION_NONE;

void dap_session_init(void)
{
    atomic_store(&s_owner, DAP_SESSION_NONE);
}

bool dap_session_acquire(dap_session_owner_t owner)
{
    if (owner == DAP_SESSION_NONE)
        return false;

    uint32_t expected = DAP_SESSION_NONE;
    return atomic_compare_exchange_strong(&s_owner, &expected, (uint32_t)owner);
}

bool dap_session_release(dap_session_owner_t owner)
{
    if (owner == DAP_SESSION_NONE)
        return false;

    uint32_t expected = (uint32_t)owner;
    return atomic_compare_exchange_strong(&s_owner, &expected, DAP_SESSION_NONE);
}

dap_session_owner_t dap_session_owner(void)
{
    return (dap_session_owner_t)atomic_load(&s_owner);
}

const char *dap_session_owner_name(void)
{
    switch (dap_session_owner()) {
    case DAP_SESSION_USBIP:        return "usbip";
    case DAP_SESSION_ELAPHURELINK: return "elaphurelink";
    case DAP_SESSION_WEBSOCKET:    return "web";
    case DAP_SESSION_TCP:          return "tcp";
    case DAP_SESSION_PYOCD:        return "pyocd";
    default:                       return "none";
    }
}
