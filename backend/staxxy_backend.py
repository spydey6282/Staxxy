"""Staxxy backend — packaged (PyInstaller) entry point.

Run standalone:      staxxy-backend.exe
As a Tauri sidecar:  staxxy-backend.exe --parent-pid <pid>
                     (exits automatically when the parent process dies,
                      so a crashed shell never leaves an orphan on :8756)
"""
from __future__ import annotations

import argparse
import multiprocessing
import os
import sys
import threading


def _watch_parent(pid: int) -> None:
    """Block until the parent process exits, then take the backend down."""
    import ctypes

    SYNCHRONIZE = 0x00100000
    INFINITE = 0xFFFFFFFF
    handle = ctypes.windll.kernel32.OpenProcess(SYNCHRONIZE, False, pid)
    if not handle:
        return  # parent already gone or inaccessible — nothing to watch
    ctypes.windll.kernel32.WaitForSingleObject(handle, INFINITE)
    os._exit(0)


def main() -> None:
    parser = argparse.ArgumentParser(description="Staxxy backend")
    parser.add_argument("--parent-pid", type=int, default=0)
    args = parser.parse_args()

    if args.parent_pid and sys.platform == "win32":
        threading.Thread(
            target=_watch_parent, args=(args.parent_pid,), daemon=True, name="parent-watchdog"
        ).start()

    import uvicorn

    from app.core.config import HOST, PORT
    from app.main import app

    uvicorn.run(app, host=HOST, port=PORT, log_level="info")


if __name__ == "__main__":
    multiprocessing.freeze_support()
    main()
