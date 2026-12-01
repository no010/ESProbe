#ifndef _DAP_SESSION_H_
#define _DAP_SESSION_H_

#include <stdbool.h>

/**
 * @brief Owner of the single physical DAP/SWD target.
 *
 * USBIP, elaphureLink and the web console all drive the same DAP_Data state
 * and the same SWD pins. Only one of them may be active at a time; the others
 * are rejected with a "busy" error or wait for a later attempt.
 */
typedef enum {
    DAP_SESSION_NONE = 0,
    DAP_SESSION_USBIP,
    DAP_SESSION_ELAPHURELINK,
    DAP_SESSION_WEBSOCKET,
    DAP_SESSION_TCP,
    DAP_SESSION_PYOCD,
} dap_session_owner_t;

void dap_session_init(void);

/** @return true when the session was free and is now owned by @p owner. */
bool dap_session_acquire(dap_session_owner_t owner);

/** @return true when @p owner held the session and it is now released. */
bool dap_session_release(dap_session_owner_t owner);

dap_session_owner_t dap_session_owner(void);

/** Null-terminated name for /status and logs. */
const char *dap_session_owner_name(void);

#endif
