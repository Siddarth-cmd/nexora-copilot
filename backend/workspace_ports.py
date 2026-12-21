"""Port policy shared by the Windows desktop launcher and integration-test guard."""

import os
import re
import socket
import subprocess

OWNER_PORTS = range(15432, 15448)
TEST_PORTS = range(15448, 15464)


def excluded_ranges():
    if os.name != "nt":
        return []
    try:
        result = subprocess.run(
            ["netsh.exe", "interface", "ipv4", "show", "excludedportrange", "protocol=tcp"],
            capture_output=True, timeout=5, check=True, creationflags=subprocess.CREATE_NO_WINDOW,
        )
    except (OSError, subprocess.SubprocessError):
        # Winsock still enforces active reservations at bind time.
        print("Windows exclusion list unavailable. Checking exclusive binds.", flush=True)
        return []
    return [(int(a), int(b)) for a, b in re.findall(
        rb"(?m)^[ \t]*(\d+)[ \t]+(\d+)[ \t]*\*?[ \t]*\r?$", result.stdout
    )]


def bindable(port):
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as probe:
        if os.name == "nt":
            probe.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
        try:
            probe.bind(("127.0.0.1", port))
        except OSError as exc:
            print(f"Skipping database port {port} (socket error {exc.errno}).", flush=True)
            return False
        return True


def select_port(test=False):
    candidates = OWNER_PORTS
    if test:
        preferred = int(os.getenv("NEXORA_TEST_PORT", "55448"))
        if not 1 <= preferred <= 65535 or preferred in OWNER_PORTS or preferred in (55447, 18080, 18081):
            raise RuntimeError("Invalid or protected NEXORA_TEST_PORT")
        candidates = dict.fromkeys((preferred, *TEST_PORTS))
    excluded = excluded_ranges()
    for port in candidates:
        if any(low <= port <= high for low, high in excluded):
            print(f"Skipping Windows-excluded database port {port}.", flush=True)
        elif bindable(port):
            return port
    raise RuntimeError("No available loopback PostgreSQL port in the bounded workspace range.")
