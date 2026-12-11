from __future__ import annotations

import threading

import uvicorn

from config import load_settings
from dashboard import app as dashboard_app
from main import main as scanner_main


def _run_scanner(stop_event: threading.Event) -> None:
    try:
        print("[RUN_ALL] scanner started")
        scanner_main(stop_event)
    except Exception as exc:
        print(f"[RUN_ALL] scanner crashed: {exc}")


def _run_dashboard(server: uvicorn.Server) -> None:
    settings = load_settings()
    print(f"[RUN_ALL] dashboard started at {settings.dashboard_host}:{settings.dashboard_port}")
    server.run()


def main() -> None:
    stop_event = threading.Event()
    settings = load_settings()
    dashboard_config = uvicorn.Config(
        dashboard_app,
        host=settings.dashboard_host,
        port=settings.dashboard_port,
        log_level="info",
    )
    dashboard_server = uvicorn.Server(dashboard_config)

    scanner_thread = threading.Thread(target=_run_scanner, args=(stop_event,), daemon=True)
    dashboard_thread = threading.Thread(target=_run_dashboard, args=(dashboard_server,), daemon=True)
    scanner_thread.start()
    dashboard_thread.start()
    try:
        while scanner_thread.is_alive() or dashboard_thread.is_alive():
            scanner_thread.join(timeout=0.5)
            dashboard_thread.join(timeout=0.5)
    except KeyboardInterrupt:
        print("[RUN_ALL] encerramento solicitado via Ctrl+C")
    finally:
        stop_event.set()
        dashboard_server.should_exit = True
        scanner_thread.join(timeout=5)
        dashboard_thread.join(timeout=5)


if __name__ == "__main__":
    main()
