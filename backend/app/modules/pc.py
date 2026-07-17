"""PC Control — Phase 2. Open apps/websites, list/close apps, run commands.

Security per the Bible: read-only and open actions just log; close_app is
"risky" (confirm unless disabled in settings); run_command ALWAYS confirms.
Failures are honest: what happened, why, what was attempted, next step.
"""
from __future__ import annotations

import asyncio
import json
import os
import shutil
import subprocess
import webbrowser
from pathlib import Path
from typing import Any

from fastapi import APIRouter
from pydantic import BaseModel

from ..ai.tools.registry import registry
from ..core import confirmations
from ..core.activity import log_activity, recent_activity

router = APIRouter(prefix="/api/pc", tags=["pc"])

COMMAND_TIMEOUT = 30
OUTPUT_LIMIT = 4000

# Friendly names → executable / launch target. First resolution strategy.
APP_ALIASES: dict[str, str] = {
    "notepad": "notepad",
    "calculator": "calc",
    "calc": "calc",
    "explorer": "explorer",
    "file explorer": "explorer",
    "files": "explorer",
    "paint": "mspaint",
    "chrome": "chrome",
    "google chrome": "chrome",
    "edge": "msedge",
    "browser": "msedge",
    "terminal": "wt",
    "windows terminal": "wt",
    "powershell": "wt",
    "cmd": "wt",
    "vscode": "code",
    "vs code": "code",
    "code": "code",
    "spotify": "spotify",
    "task manager": "taskmgr",
    "settings": "ms-settings:",
    "snipping tool": "snippingtool",
}

_START_MENU_DIRS = [
    Path(os.environ.get("ProgramData", r"C:\ProgramData"))
    / "Microsoft/Windows/Start Menu/Programs",
    Path(os.environ.get("APPDATA", Path.home() / "AppData/Roaming"))
    / "Microsoft/Windows/Start Menu/Programs",
]


def _find_start_menu_shortcut(name: str) -> Path | None:
    """Case-insensitive substring match over Start Menu .lnk files."""
    needle = name.lower()
    best: Path | None = None
    for root in _START_MENU_DIRS:
        if not root.is_dir():
            continue
        for lnk in root.rglob("*.lnk"):
            stem = lnk.stem.lower()
            if needle == stem:
                return lnk  # exact stem match wins immediately
            if needle in stem and (best is None or len(lnk.stem) < len(best.stem)):
                best = lnk
    return best


def _resolve_app(name: str) -> tuple[str, str] | None:
    """Resolve an app name to (launch_target, strategy)."""
    alias = APP_ALIASES.get(name.strip().lower())
    if alias:
        return alias, "alias"
    exe = shutil.which(name)
    if exe:
        return exe, "path"
    lnk = _find_start_menu_shortcut(name)
    if lnk:
        return str(lnk), "start-menu"
    return None


def _launch(target: str) -> None:
    os.startfile(target)  # noqa: S606 — deliberate: this IS the feature


def _normalize_url(url: str) -> str | None:
    url = url.strip()
    if url.startswith(("http://", "https://")):
        return url
    if " " in url or "." not in url:
        return None
    return f"https://{url}"


async def _run_process(args: list[str], timeout: int) -> tuple[int, str, str]:
    """Run a subprocess off the event loop (Windows selector loop can't spawn
    async subprocesses). Raises subprocess.TimeoutExpired on timeout."""

    def _run() -> subprocess.CompletedProcess[bytes]:
        return subprocess.run(  # noqa: S603 — the confirmation gate is the guard
            args,
            capture_output=True,
            cwd=Path.home(),
            timeout=timeout,
            creationflags=subprocess.CREATE_NO_WINDOW,
        )

    proc = await asyncio.to_thread(_run)
    out = proc.stdout.decode("utf-8", errors="replace").strip()
    err = proc.stderr.decode("utf-8", errors="replace").strip()
    return proc.returncode, out, err


def describe_action(name: str, arguments: dict[str, Any]) -> str:
    """Human summary shown in the confirmation prompt."""
    if name == "run_command":
        return f"Run in PowerShell: {arguments.get('command', '')}"
    if name == "close_app":
        force = " (force kill)" if arguments.get("force") else ""
        return f"Close app: {arguments.get('name', '?')}{force} — unsaved work may be lost"
    if name == "open_app":
        return f"Open app: {arguments.get('name', '?')}"
    if name == "open_website":
        return f"Open website: {arguments.get('url', '?')}"
    return f"{name}: {json.dumps(arguments, ensure_ascii=False)}"


# ---------- Tools ----------

@registry.register(
    "open_website",
    "Open a website in Spydeyy's default browser. Give the full URL or a domain like github.com.",
    {
        "type": "object",
        "properties": {"url": {"type": "string", "description": "URL or domain to open"}},
        "required": ["url"],
    },
)
async def open_website(url: str) -> str:
    normalized = _normalize_url(url)
    if normalized is None:
        return json.dumps(
            {
                "ok": False,
                "error": f"'{url}' doesn't look like a valid URL or domain.",
                "next_step": "Give a full URL like https://example.com",
            }
        )
    webbrowser.open(normalized)
    log_activity("pc", f"Opened website: {normalized}", {"tool": "open_website"})
    return json.dumps({"ok": True, "opened": normalized})


@registry.register(
    "open_app",
    "Launch a program on Spydeyy's PC by name (e.g. notepad, chrome, spotify, vscode). "
    "Use THIS to open programs — do NOT use run_command for that.",
    {
        "type": "object",
        "properties": {"name": {"type": "string", "description": "App name, e.g. 'notepad'"}},
        "required": ["name"],
    },
)
async def open_app(name: str) -> str:
    resolved = _resolve_app(name)
    if resolved is None:
        return json.dumps(
            {
                "ok": False,
                "error": f"Couldn't find an app called '{name}'.",
                "attempted": "known aliases, PATH lookup, Start Menu shortcut scan",
                "next_step": "Ask Spydeyy for the exact program name, or use run_command with the full path.",
            }
        )
    target, strategy = resolved
    try:
        _launch(target)
    except OSError as e:
        return json.dumps(
            {
                "ok": False,
                "error": f"Found '{name}' via {strategy} ({target}) but launching failed: {e}",
                "next_step": "Try run_command with an explicit path.",
            }
        )
    log_activity("pc", f"Opened app: {name}", {"tool": "open_app", "target": target, "via": strategy})
    return json.dumps({"ok": True, "opened": name, "via": strategy})


@registry.register(
    "list_running_apps",
    "List apps with open windows on Spydeyy's PC. Read-only; use before closing an app or when asked what's running.",
    {"type": "object", "properties": {}},
)
async def list_running_apps() -> str:
    script = (
        "Get-Process | Where-Object {$_.MainWindowTitle -ne ''} | "
        "Select-Object ProcessName, MainWindowTitle | ConvertTo-Json -Compress"
    )
    try:
        _, out, _ = await _run_process(
            ["powershell", "-NoProfile", "-NonInteractive", "-Command", script], timeout=15
        )
    except subprocess.TimeoutExpired:
        return json.dumps({"ok": False, "error": "Process list timed out after 15s."})
    try:
        data = json.loads(out or "[]")
    except json.JSONDecodeError:
        return json.dumps({"ok": False, "error": "Could not parse the process list."})
    if isinstance(data, dict):  # single process → PowerShell drops the array
        data = [data]
    apps = [
        {"process": p.get("ProcessName", "?"), "window": p.get("MainWindowTitle", "")}
        for p in data
    ]
    return json.dumps({"ok": True, "apps": apps})


@registry.register(
    "close_app",
    "Close a running app by process name (see list_running_apps). Asks Spydeyy for permission first. "
    "Graceful close by default; set force=true only if a normal close failed.",
    {
        "type": "object",
        "properties": {
            "name": {"type": "string", "description": "Process name, e.g. 'notepad'"},
            "force": {"type": "boolean", "description": "Force kill (may lose unsaved work)"},
        },
        "required": ["name"],
    },
    confirm="risky",
)
async def close_app(name: str, force: bool = False) -> str:
    image = name if name.lower().endswith(".exe") else f"{name}.exe"
    args = ["taskkill", "/IM", image] + (["/F"] if force else [])
    try:
        code, out, err = await _run_process(args, timeout=15)
    except subprocess.TimeoutExpired:
        return json.dumps({"ok": False, "error": "taskkill timed out after 15s."})
    output = (out + "\n" + err).strip()
    if code == 0:
        log_activity("pc", f"Closed app: {name}" + (" (forced)" if force else ""), {"tool": "close_app"})
        return json.dumps({"ok": True, "closed": name, "forced": force})
    return json.dumps(
        {
            "ok": False,
            "error": f"taskkill exited with code {code}: {output}",
            "attempted": " ".join(args),
            "next_step": "The app may not be running under that name (check list_running_apps), "
            "or it refused to close — retry with force=true if Spydeyy agrees.",
        }
    )


@registry.register(
    "run_command",
    "Run a PowerShell command on Spydeyy's PC. ALWAYS requires Spydeyy's on-screen approval. "
    "Use for things no other tool covers. Never use it to open apps or websites.",
    {
        "type": "object",
        "properties": {"command": {"type": "string", "description": "The exact PowerShell command"}},
        "required": ["command"],
    },
    confirm="always",
)
async def run_command(command: str) -> str:
    try:
        code, out, err = await _run_process(
            ["powershell", "-NoProfile", "-NonInteractive", "-Command", command],
            timeout=COMMAND_TIMEOUT,
        )
    except subprocess.TimeoutExpired:
        log_activity("pc", f"Command timed out: {command}", {"tool": "run_command"})
        return json.dumps(
            {
                "ok": False,
                "error": f"Command still running after {COMMAND_TIMEOUT}s — killed it.",
                "attempted": command,
                "next_step": "Long-running commands aren't supported yet; try something quicker.",
            }
        )

    def _clip(text: str) -> str:
        return text[:OUTPUT_LIMIT] + "\n...(truncated)" if len(text) > OUTPUT_LIMIT else text

    log_activity(
        "pc",
        f"Ran command: {command}",
        {"tool": "run_command", "exit_code": code},
    )
    return json.dumps(
        {
            "ok": code == 0,
            "exit_code": code,
            "stdout": _clip(out),
            "stderr": _clip(err),
        }
    )


# ---------- REST ----------

class OpenRequest(BaseModel):
    kind: str  # "app" | "website"
    target: str


class ConfirmRequest(BaseModel):
    id: str
    approved: bool


@router.get("/activity")
def pc_activity(limit: int = 30) -> list[dict]:
    return recent_activity(limit, kind="pc")


@router.post("/open")
async def pc_open(req: OpenRequest) -> dict:
    """Direct launch from the PC Control page — the click itself is consent."""
    if req.kind == "website":
        raw = await open_website(req.target)
    else:
        raw = await open_app(req.target)
    return json.loads(raw)


@router.post("/confirm")
def pc_confirm(req: ConfirmRequest) -> dict:
    return {"ok": confirmations.resolve(req.id, req.approved)}
