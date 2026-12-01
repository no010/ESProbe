#ifndef _PYOCD_SERVER_H_
#define _PYOCD_SERVER_H_

/** pyOCD remote-probe JSON server (default TCP 5555). */
void pyocd_server_task(void *arg);

/** Force-release a stuck pyOCD JSON client. */
void pyocd_force_release(void);

#endif
