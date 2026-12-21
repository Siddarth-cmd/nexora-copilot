import socket
import subprocess

import pytest

import workspace_ports as ports


def test_excluded_legacy_port_skipped_before_binding(monkeypatch):
    monkeypatch.setattr(ports, "OWNER_PORTS", [55447, *ports.OWNER_PORTS])
    monkeypatch.setattr(ports, "excluded_ranges", lambda: [(55391, 55490)])
    checked = []
    monkeypatch.setattr(ports, "bindable", lambda p: checked.append(p) or True)
    assert ports.select_port() == 15432
    monkeypatch.setenv("NEXORA_TEST_PORT", "55474")
    assert ports.select_port(test=True) == 15448
    assert checked == [15432, 15448]


def test_busy_listener_survives_fallback(monkeypatch):
    monkeypatch.setattr(ports, "excluded_ranges", lambda: [])
    with socket.socket() as listener:
        listener.bind(("127.0.0.1", 0))
        listener.listen()
        busy = listener.getsockname()[1]
        with socket.socket() as spare:
            spare.bind(("127.0.0.1", 0))
            free = spare.getsockname()[1]
        monkeypatch.setattr(ports, "OWNER_PORTS", [busy, free])
        assert ports.select_port() == free
        with socket.create_connection(("127.0.0.1", busy), timeout=2):
            pass


def test_bounded_when_all_ports_unavailable(monkeypatch):
    monkeypatch.setattr(ports, "excluded_ranges", lambda: [(15432, 15436)])
    checked = []
    monkeypatch.setattr(ports, "bindable", lambda p: checked.append(p) or False)
    with pytest.raises(RuntimeError, match="No available"):
        ports.select_port()
    assert checked == list(range(15437, 15448))


def test_test_override_cannot_target_owner(monkeypatch):
    monkeypatch.setenv("NEXORA_TEST_PORT", "15433")
    with pytest.raises(RuntimeError, match="protected"):
        ports.select_port(test=True)


@pytest.mark.skipif(ports.os.name != "nt", reason="Windows netsh output")
def test_exclusions_parsed_without_localized_headers(monkeypatch):
    def query(*args, **kwargs):
        return subprocess.CompletedProcess(args, 0, stdout=(
            b"Start Port End Port\r\n  50000  50059  *\r\n    55391     55490\r\n"
        ))

    monkeypatch.setattr(subprocess, "run", query)
    assert ports.excluded_ranges() == [(50000, 50059), (55391, 55490)]
