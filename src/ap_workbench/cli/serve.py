"""Start the optional web service on the first available port."""

import socket


def bind_available_socket(host: str, port: int, max_attempts: int = 100) -> tuple[socket.socket, int]:
    """Bind host:port, incrementing the port on conflict (SO_EXCLUSIVEADDRUSE on Windows)."""
    if not 0 <= port <= 65535:
        raise ValueError(f"端口须在 0–65535 之间，收到 {port}")
    if max_attempts < 1:
        raise ValueError("max_attempts 须为正整数")

    family = socket.AF_INET6 if ":" in host else socket.AF_INET
    candidates = [0] if port == 0 else range(port, min(port + max_attempts, 65536))
    last_error: OSError | None = None
    for candidate in candidates:
        sock = socket.socket(family, socket.SOCK_STREAM)
        if hasattr(socket, "SO_EXCLUSIVEADDRUSE"):
            sock.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
        try:
            sock.bind((host, candidate))
            sock.set_inheritable(True)
            return sock, sock.getsockname()[1]
        except OSError as exc:
            sock.close()
            last_error = exc
    raise OSError(f"端口 {port}–{candidates[-1]} 均被占用或不可用：{last_error}") from last_error


def run_serve(args):
    import webbrowser
    from threading import Thread

    try:
        import uvicorn

        from ap_workbench.server.app import create_app
    except ModuleNotFoundError as exc:
        if exc.name not in {"uvicorn", "fastapi"}:
            raise
        raise ValueError("网页服务依赖未安装，请安装 azurpromilia-workbench[server]") from exc

    app = create_app(registry_dir=args.registry_dir, presets_dir=args.presets_dir,
                     web_dist_dir=args.web_dist_dir)
    sock, bound_port = bind_available_socket(args.host, args.port)
    if args.port and bound_port != args.port:
        print(f"端口 {args.port} 已被占用，自动顺延至 {bound_port}")

    class BrowserServer(uvicorn.Server):
        async def startup(self, sockets=None):
            await super().startup(sockets=sockets)
            if self.started:
                self._log_started_message(self.servers[0].sockets)
                if args.open:
                    host = {"0.0.0.0": "127.0.0.1", "::": "::1"}.get(args.host, args.host)
                    address = f"[{host}]" if ":" in host else host
                    port = self.servers[0].sockets[0].getsockname()[1]
                    Thread(target=webbrowser.open, args=(f"http://{address}:{port}/",), daemon=True).start()

    try:
        BrowserServer(uvicorn.Config(app, host=args.host, port=bound_port)).run(sockets=[sock])
    finally:
        sock.close()
