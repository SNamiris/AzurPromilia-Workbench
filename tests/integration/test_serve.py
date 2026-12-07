"""Socket ownership and live Uvicorn startup."""

import socket
import threading
import time
from pathlib import Path

import httpx
import pytest
import uvicorn

from ap_workbench.cli.serve import bind_available_socket
from ap_workbench.server.app import create_app


def test_bind_available_socket_auto_increments():
    # Find a free base port and occupy it with SO_REUSEADDR (matching uvicorn's default).
    blocker1 = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    blocker1.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    blocker1.bind(("127.0.0.1", 0))
    blocker1.listen(1)
    base_port = blocker1.getsockname()[1]

    blocker2 = None
    sock = None
    try:
        sock, bound_port = bind_available_socket("127.0.0.1", base_port, max_attempts=20)
        assert bound_port > base_port
        sock.close()
        sock = None

        # Occupy two consecutive ports if base_port + 1 is free, verify it skips both.
        blocker2 = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        blocker2.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        blocker2.bind(("127.0.0.1", base_port + 1))
        blocker2.listen(1)
        sock, bound_port = bind_available_socket("127.0.0.1", base_port, max_attempts=20)
        assert bound_port >= base_port + 2
        sock.close()
        sock = None

        with pytest.raises(OSError, match="均被占用或不可用"):
            bind_available_socket("127.0.0.1", base_port, max_attempts=2)

        ephemeral_sock, ephemeral_port = bind_available_socket("127.0.0.1", 0)
        try:
            assert ephemeral_port > 0
        finally:
            ephemeral_sock.close()

        with pytest.raises(ValueError, match="端口须在"):
            bind_available_socket("127.0.0.1", 70000)
    finally:
        if sock is not None:
            sock.close()
        if blocker2 is not None:
            blocker2.close()
        blocker1.close()


def test_uvicorn_runs_on_auto_incremented_socket(tmp_path: Path):
    blocker = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    blocker.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    blocker.bind(("127.0.0.1", 0))
    blocker.listen(1)
    base_port = blocker.getsockname()[1]

    sock, bound_port = bind_available_socket("127.0.0.1", base_port, max_attempts=20)
    assert bound_port > base_port

    app = create_app(presets_dir=tmp_path, web_dist_dir=tmp_path / "dist")
    server = uvicorn.Server(uvicorn.Config(app, host="127.0.0.1", port=bound_port, log_level="error"))
    thread = threading.Thread(target=server.run, kwargs={"sockets": [sock]}, daemon=True)
    thread.start()
    try:
        deadline = time.monotonic() + 5.0
        while not server.started and time.monotonic() < deadline:
            time.sleep(0.05)
        assert server.started
        resp = httpx.get(f"http://127.0.0.1:{bound_port}/api/health", timeout=2.0)
        assert resp.status_code == 200
        assert resp.json()["status"] == "ok"
    finally:
        server.should_exit = True
        thread.join(timeout=5.0)
        sock.close()
        blocker.close()
