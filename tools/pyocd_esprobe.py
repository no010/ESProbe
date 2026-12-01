"""pyOCD adapter for ESProbe's CMSIS-DAP-over-TCP server (port 4441).

The adapter connects to ESProbe using the OpenOCD/probe-rs `DAP\\0` framing
and exposes a standard pyOCD remote probe server on localhost:5555.

Run with the pyOCD library available, for example:

    uv run --with pyocd==0.44.0 tools/pyocd_esprobe.py --host 192.168.1.50

Then use normal pyOCD remote-probe syntax (target is required):

    pyocd commander --uid=remote:localhost:5555 --target <target>
"""

from __future__ import annotations

import argparse
import socket
import struct
import threading
import time
import urllib.parse
import urllib.request
from typing import Callable, Optional, Sequence

from pyocd.core import exceptions
from pyocd.core.session import Session
from pyocd.probe.debug_probe import DebugProbe
from pyocd.probe.tcp_probe_server import DebugProbeServer

DAP_INFO = 0x00
DAP_CONNECT = 0x02
DAP_DISCONNECT = 0x03
DAP_TRANSFER = 0x05
DAP_RESET_TARGET = 0x0A
DAP_SWJ_PINS = 0x10
DAP_SWJ_CLOCK = 0x11
DAP_SWJ_SEQUENCE = 0x12

DAP_OK = 0x00
DAP_TRANSFER_OK = 0x01
DAP_TRANSFER_WAIT = 0x02
DAP_TRANSFER_FAULT = 0x04

CMSIS_DAP_NRESET = 0x80
DAP_TCP_MAX_PAYLOAD = 1024


class DapTcp:
    """Client for the OpenOCD/probe-rs CMSIS-DAP TCP framing."""

    HEADER = b"DAP\0"
    TYPE_REQUEST = 1
    TYPE_RESPONSE = 2

    def __init__(self, host: str, port: int, timeout: float = 10.0):
        self._host = host
        self._port = port
        self._timeout = timeout
        self._sock: Optional[socket.socket] = None

    def connect(self) -> None:
        self.close()
        sock = socket.create_connection((self._host, self._port), timeout=3.0)
        sock.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
        sock.settimeout(self._timeout)
        self._sock = sock

    def close(self) -> None:
        if self._sock is not None:
            try:
                self._sock.close()
            finally:
                self._sock = None

    def _recv_exact(self, size: int) -> bytes:
        assert self._sock is not None
        data = bytearray()
        while len(data) < size:
            chunk = self._sock.recv(size - len(data))
            if not chunk:
                raise exceptions.ProbeDisconnected("CMSIS-DAP TCP connection closed")
            data.extend(chunk)
        return bytes(data)

    def transact(self, payload: bytes) -> bytes:
        if self._sock is None:
            raise exceptions.ProbeError("CMSIS-DAP TCP transport is not open")
        if len(payload) > DAP_TCP_MAX_PAYLOAD:
            raise exceptions.TransferError("CMSIS-DAP request too large")

        frame = self.HEADER + struct.pack("<H", len(payload)) + bytes(
            [self.TYPE_REQUEST, 0]
        ) + payload
        self._sock.sendall(frame)

        header = self._recv_exact(8)
        if header[:4] != self.HEADER or header[6] != self.TYPE_RESPONSE:
            raise exceptions.ProbeError("invalid CMSIS-DAP TCP response header")
        length = struct.unpack("<H", header[4:6])[0]
        return self._recv_exact(length)


class EsprobeProbe(DebugProbe):
    """DebugProbe implementation backed by ESProbe's DAP-over-TCP server."""

    def __init__(
        self,
        host: str,
        port: int = 4441,
        pin: Optional[str] = None,
        web_port: int = 80,
    ):
        super().__init__()
        self._host = host
        self._port = port
        self._pin = pin
        self._web_port = web_port
        self._dap = DapTcp(host, port)
        self._is_open = False
        self._wire_protocol: Optional[DebugProbe.Protocol] = None
        self._io_lock = threading.RLock()
        self._target_lock = threading.RLock()
        self._target_lock_count = 0
        self._target_lock_guard = threading.RLock()

    # ---- discovery -----------------------------------------------------

    @classmethod
    def get_all_connected_probes(cls, unique_id=None, is_explicit=False):
        return []

    @classmethod
    def get_probe_with_id(cls, unique_id, is_explicit=False):
        return None

    # ---- properties ----------------------------------------------------

    @property
    def vendor_name(self):
        return "ESProbe"

    @property
    def product_name(self):
        return "CMSIS-DAP over TCP"

    @property
    def supported_wire_protocols(self):
        return [DebugProbe.Protocol.DEFAULT, DebugProbe.Protocol.SWD]

    @property
    def unique_id(self):
        return f"esprobe-tcp:{self._host}:{self._port}"

    @property
    def wire_protocol(self):
        return self._wire_protocol

    @property
    def is_open(self):
        return self._is_open

    @property
    def capabilities(self):
        return {
            DebugProbe.Capability.SWJ_SEQUENCE,
            DebugProbe.Capability.BANKED_DP_REGISTERS,
        }

    # ---- lifecycle -----------------------------------------------------

    def _unlock_web_portal(self) -> None:
        if not self._pin:
            return
        data = urllib.parse.urlencode({"pin": self._pin}).encode()
        request = urllib.request.Request(
            f"http://{self._host}:{self._web_port}/unlock",
            data=data,
            method="POST",
            headers={"Content-Type": "application/x-www-form-urlencoded"},
        )
        try:
            with urllib.request.urlopen(request, timeout=3) as response:
                response.read()
        except Exception as exc:
            raise exceptions.ProbeError(
                f"ESProbe web unlock failed ({exc}); check --pin/--web-port"
            ) from exc

    def open(self):
        if self._is_open:
            return
        self._unlock_web_portal()
        try:
            self._dap.connect()
        except OSError as exc:
            raise exceptions.ProbeError(
                f"cannot connect to ESProbe DAP at {self._host}:{self._port}: {exc}"
            ) from exc
        self._is_open = True

    def close(self):
        if not self._is_open:
            return
        try:
            self.disconnect()
        except Exception:
            pass
        self._dap.close()
        self._is_open = False

    def lock(self):
        with self._target_lock_guard:
            if self._target_lock_count == 0:
                self._target_lock.acquire()
            self._target_lock_count += 1

    def unlock(self):
        with self._target_lock_guard:
            if self._target_lock_count <= 0:
                return
            self._target_lock_count -= 1
            if self._target_lock_count == 0:
                self._target_lock.release()

    def connect(self, protocol=None):
        if protocol not in (
            None,
            DebugProbe.Protocol.DEFAULT,
            DebugProbe.Protocol.SWD,
        ):
            raise exceptions.ProbeError("ESProbe supports SWD only")
        response = self._transact(bytes([DAP_CONNECT, 1]))
        if len(response) < 2 or response[0] != DAP_CONNECT or response[1] != 1:
            raise exceptions.ProbeError("DAP_Connect(SWD) failed")
        self._wire_protocol = DebugProbe.Protocol.SWD

    def disconnect(self):
        if self._wire_protocol is None:
            return
        try:
            self._command_ok(bytes([DAP_DISCONNECT]), DAP_DISCONNECT)
        finally:
            self._wire_protocol = None

    # ---- target control ------------------------------------------------

    def swj_sequence(self, length: int, bits: int):
        remaining = length or 256
        offset = 0
        while remaining > 0:
            count = min(remaining, 256)
            value = (bits >> offset) & ((1 << count) - 1)
            data = bytes((value >> (8 * i)) & 0xFF for i in range((count + 7) // 8))
            self._command_ok(
                bytes([DAP_SWJ_SEQUENCE, count & 0xFF]) + data, DAP_SWJ_SEQUENCE
            )
            offset += count
            remaining -= count

    def set_clock(self, frequency):
        self._command_ok(
            bytes([DAP_SWJ_CLOCK]) + struct.pack("<I", int(frequency)), DAP_SWJ_CLOCK
        )

    def reset(self):
        response = self._transact(bytes([DAP_RESET_TARGET]))
        if len(response) < 2 or response[0] != DAP_RESET_TARGET:
            raise exceptions.ProbeError("DAP_ResetTarget failed")
        if response[1] != DAP_OK:
            raise exceptions.ProbeError(f"reset status 0x{response[1]:02x}")

    def assert_reset(self, asserted: bool):
        value = 0 if asserted else CMSIS_DAP_NRESET
        self._swj_pins(value, CMSIS_DAP_NRESET)

    def is_reset_asserted(self) -> bool:
        state = self._swj_pins(0, CMSIS_DAP_NRESET)
        return (state & CMSIS_DAP_NRESET) == 0

    def flush(self):
        return None

    # ---- DP/AP access --------------------------------------------------

    def read_dp(self, addr: int, now: bool = True):
        def read():
            return self._transfer_one(False, True, addr)

        return read() if now else read

    def write_dp(self, addr: int, data):
        self._transfer_one(False, False, addr, data)

    def read_ap(self, addr: int, now: bool = True):
        def read():
            return self._transfer_one(True, True, addr)

        return read() if now else read

    def write_ap(self, addr: int, data):
        self._transfer_one(True, False, addr, data)

    def read_ap_multiple(self, addr: int, count: int = 1, now: bool = True):
        def read():
            result = []
            remaining = count
            while remaining > 0:
                chunk = min(remaining, 60)
                ops = [(True, True, addr, 0)] * chunk
                result.extend(self._transfer(ops))
                remaining -= chunk
            return result

        return read() if now else read

    def write_ap_multiple(self, addr: int, values):
        remaining = list(values)
        while remaining:
            chunk = remaining[:60]
            remaining = remaining[60:]
            self._transfer([(True, False, addr, value) for value in chunk])

    # ---- DAP plumbing --------------------------------------------------

    def _transact(self, payload: bytes) -> bytes:
        if not self._is_open:
            raise exceptions.ProbeError("ESProbe probe is not open")
        with self._io_lock:
            return self._dap.transact(payload)

    def _command_ok(self, payload: bytes, command: int):
        response = self._transact(payload)
        if len(response) < 2 or response[0] != command:
            raise exceptions.ProbeError(
                f"DAP command 0x{command:02x} returned an invalid response"
            )
        if response[1] != DAP_OK:
            raise exceptions.ProbeError(
                f"DAP command 0x{command:02x} failed: 0x{response[1]:02x}"
            )

    def _swj_pins(self, value: int, select: int) -> int:
        response = self._transact(
            bytes([DAP_SWJ_PINS, value, select, 0, 0, 0, 0])
        )
        if len(response) < 2 or response[0] != DAP_SWJ_PINS:
            raise exceptions.ProbeError("DAP_SWJ_Pins failed")
        return response[1]

    def _transfer_one(self, ap: bool, read: bool, addr: int, value: int = 0) -> int:
        result = self._transfer([(ap, read, addr, value)])
        return result[0] if read else 0

    def _transfer(self, ops) -> list:
        request = bytearray([DAP_TRANSFER, 0, len(ops)])
        read_flags = []
        for ap, read, addr, value in ops:
            op = (0x01 if ap else 0) | (0x02 if read else 0) | (addr & 0x0C)
            request.append(op)
            read_flags.append(read)
            if not read:
                request.extend(struct.pack("<I", value & 0xFFFFFFFF))

        response = self._transact(bytes(request))
        if len(response) < 3 or response[0] != DAP_TRANSFER:
            raise exceptions.ProbeError("DAP_Transfer returned an invalid response")
        count = response[1]
        status = response[2]
        if status != DAP_TRANSFER_OK:
            if status & DAP_TRANSFER_FAULT:
                raise exceptions.TransferFaultError("DAP_Transfer FAULT")
            if status & DAP_TRANSFER_WAIT:
                raise exceptions.TransferTimeoutError("DAP_Transfer WAIT")
            raise exceptions.TransferError(f"DAP_Transfer status 0x{status:02x}")
        if count != len(ops):
            raise exceptions.TransferError(
                f"DAP_Transfer count {count} != {len(ops)}"
            )

        payload = response[3:]
        result = []
        for read in read_flags:
            if read:
                if len(payload) < 4:
                    raise exceptions.TransferError("DAP_Transfer data truncated")
                result.append(struct.unpack("<I", payload[:4])[0])
                payload = payload[4:]
            else:
                result.append(0)
        return result


def main() -> int:
    parser = argparse.ArgumentParser(
        description="pyOCD adapter for ESProbe CMSIS-DAP over TCP"
    )
    parser.add_argument("--host", required=True, help="ESProbe IP or hostname")
    parser.add_argument("--port", type=int, default=4441, help="ESProbe DAP TCP port")
    parser.add_argument("--listen-port", type=int, default=5555, help="local pyOCD probe-server port")
    parser.add_argument("--web-port", type=int, default=80, help="ESProbe web portal port")
    parser.add_argument("--pin", default=None, help="PIN for POST /unlock (optional)")
    parser.add_argument(
        "--listen-all",
        action="store_true",
        help="listen on all interfaces instead of localhost",
    )
    args = parser.parse_args()

    probe = EsprobeProbe(args.host, args.port, args.pin, args.web_port)
    session = Session(probe=None)
    server = DebugProbeServer(
        session,
        probe,
        port=args.listen_port,
        serve_local_only=not args.listen_all,
    )
    server.start()

    host = "0.0.0.0" if args.listen_all else "localhost"
    print(f"ESProbe DAP TCP: {args.host}:{args.port}")
    print(f"pyOCD remote probe server: {host}:{args.listen_port}")
    print(
        f"Use: pyocd commander --uid=remote:localhost:{args.listen_port} --target <target>"
    )
    try:
        while server.is_running:
            time.sleep(0.2)
    except KeyboardInterrupt:
        pass
    finally:
        server.stop()
        probe.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
