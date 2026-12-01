#ifndef _TCP_DAP_SERVER_H_
#define _TCP_DAP_SERVER_H_

/** CMSIS-DAP over TCP listener (probe-rs / OpenOCD framing, default 4441). */
void tcp_dap_server_task(void *arg);

/** Force-release a stuck TCP DAP client by shutting down its socket. */
void tcp_dap_force_release(void);

#endif
