#!/usr/bin/env python3
"""
Omni Video Publisher — Cross-Platform Environment Doctor & Zero-Touch MCP Bootstrapper
Supports: OpenAI Codex (~/.codex/config.toml), Claude Code (~/.claude.json),
          Antigravity (~/.gemini/antigravity/mcp_config.json),
          Gemini CLI (~/.gemini/settings.json), Cursor (~/.cursor/mcp.json)

Zero external Python dependencies (pure stdlib, Python 3.9+).
Works on Windows, macOS, and Linux with zero hardcoded personal paths.

Examples:
  python scripts/bootstrap.py --check
  python scripts/bootstrap.py --apply --client codex --install-mcp --install-ffmpeg
  python scripts/bootstrap.py --apply --client auto --install-mcp --install-ffmpeg
  python scripts/bootstrap.py --apply --client codex --dry-run
"""
from __future__ import annotations

import argparse
import ctypes
from datetime import datetime
import json
import os
from pathlib import Path
import platform
import re
import shutil
import subprocess
import sys
from typing import Any

IS_WIN = platform.system() == "Windows"
IS_MAC = platform.system() == "Darwin"
MIN_NODE_MAJOR = 20
RECOMMENDED_CHROME_MAJOR = 144


def is_ascii(s: str) -> bool:
    try:
        s.encode("ascii")
        return True
    except UnicodeEncodeError:
        return False


def run_capture(cmd: list[str], timeout: int = 20, env: dict[str, str] | None = None) -> tuple[int, str, str]:
    try:
        p = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=timeout,
            env=env,
        )
        return p.returncode, (p.stdout or "").strip(), (p.stderr or "").strip()
    except Exception as exc:
        return -1, "", str(exc)


# =============================================================================
# 1. ENVIRONMENT DETECTION (Python, FFmpeg, Node/NPM, Chrome, Workspaces)
# =============================================================================
def detect_ffmpeg() -> dict[str, Any]:
    exe = shutil.which("ffmpeg")
    if exe:
        return {"ok": True, "source": "PATH", "path": exe, "ffprobe": shutil.which("ffprobe")}
    try:
        import imageio_ffmpeg  # type: ignore

        bundled = imageio_ffmpeg.get_ffmpeg_exe()
        if bundled and Path(bundled).is_file():
            return {"ok": True, "source": "imageio-ffmpeg", "path": bundled, "ffprobe": shutil.which("ffprobe")}
    except Exception:
        pass
    return {"ok": False, "source": None, "path": None, "ffprobe": shutil.which("ffprobe")}


def _windows_registry_paths() -> list[Path]:
    out: list[Path] = []
    if not IS_WIN:
        return out
    try:
        import winreg

        for hive, subkey in (
            (winreg.HKEY_CURRENT_USER, r"Environment"),
            (winreg.HKEY_LOCAL_MACHINE, r"SYSTEM\CurrentControlSet\Control\Session Manager\Environment"),
        ):
            try:
                with winreg.OpenKey(hive, subkey) as k:
                    val, _ = winreg.QueryValueEx(k, "Path")
                    for part in str(val).split(";"):
                        part = os.path.expandvars(part.strip())
                        if part:
                            out.append(Path(part))
            except OSError:
                pass
    except Exception:
        pass
    return out


def detect_node() -> dict[str, Any]:
    node = shutil.which("node")
    npm = shutil.which("npm")
    npx = shutil.which("npx")
    if not node:
        search_dirs: list[Path] = []
        for env_k in ("NODE_HOME", "NVM_SYMLINK", "VOLTA_HOME", "FNM_MULTISHELL_PATH"):
            v = os.environ.get(env_k)
            if v:
                search_dirs.append(Path(v))
                search_dirs.append(Path(v) / "bin")
        if IS_WIN:
            search_dirs.extend(_windows_registry_paths())
            search_dirs.extend([
                Path(os.environ.get("ProgramFiles", r"C:\Program Files")) / "nodejs",
                Path(os.environ.get("LOCALAPPDATA", "")) / "Programs" / "nodejs",
                Path.home() / "scoop" / "apps" / "nodejs" / "current",
                Path.home() / "scoop" / "apps" / "nodejs-lts" / "current",
            ])
            for drv in detect_ascii_workspaces():
                search_dirs.extend([
                    Path(drv) / "nodejs",
                    Path(drv) / "dev" / "nodejs",
                    Path(drv) / "tools" / "nodejs",
                ])
        else:
            search_dirs.extend([
                Path("/opt/homebrew/bin"),
                Path("/usr/local/bin"),
                Path.home() / ".volta" / "bin",
                Path.home() / ".nvm" / "current" / "bin",
            ])
        exe_name = "node.exe" if IS_WIN else "node"
        npm_name = "npm.cmd" if IS_WIN else "npm"
        npx_name = "npx.cmd" if IS_WIN else "npx"
        for d in search_dirs:
            cand = d / exe_name
            if cand.is_file():
                node = str(cand)
                if (d / npm_name).is_file():
                    npm = str(d / npm_name)
                if (d / npx_name).is_file():
                    npx = str(d / npx_name)
                break
    version_str = ""
    major = 0
    if node:
        rc, out, _ = run_capture([node, "--version"], timeout=10)
        if rc == 0:
            version_str = out
            m = re.search(r"v?(\d+)\.", out)
            if m:
                major = int(m.group(1))
    return {
        "ok": bool(node and major >= MIN_NODE_MAJOR),
        "node": node,
        "npm": npm,
        "npx": npx,
        "version": version_str,
        "major": major,
        "min_required": MIN_NODE_MAJOR,
    }


def detect_chrome() -> dict[str, Any]:
    candidates: list[Path] = []
    if IS_WIN:
        for env_k in ("PROGRAMFILES", "PROGRAMFILES(X86)", "LOCALAPPDATA"):
            base = os.environ.get(env_k)
            if base:
                candidates.append(Path(base) / "Google" / "Chrome" / "Application" / "chrome.exe")
                candidates.append(Path(base) / "Chromium" / "Application" / "chrome.exe")
    elif IS_MAC:
        candidates.extend([
            Path("/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"),
            Path.home() / "Applications" / "Google Chrome.app" / "Contents" / "MacOS" / "Google Chrome",
            Path("/Applications/Chromium.app/Contents/MacOS/Chromium"),
        ])
    else:
        for name in ("google-chrome", "google-chrome-stable", "chromium", "chromium-browser"):
            found = shutil.which(name)
            if found:
                candidates.append(Path(found))

    chrome_exe = next((str(c) for c in candidates if c.is_file()), None)
    version_str = ""
    major = 0
    if chrome_exe:
        if IS_WIN:
            rc, out, _ = run_capture(
                [
                    "powershell",
                    "-NoProfile",
                    "-Command",
                    f"(Get-Item -LiteralPath '{chrome_exe}').VersionInfo.ProductVersion",
                ],
                timeout=10,
            )
            if rc == 0 and out:
                version_str = out.splitlines()[0].strip()
        else:
            rc, out, _ = run_capture([chrome_exe, "--version"], timeout=10)
            if rc == 0 and out:
                version_str = out
        m = re.search(r"(\d+)\.\d+\.\d+", version_str)
        if m:
            major = int(m.group(1))

    return {
        "ok": bool(chrome_exe),
        "path": chrome_exe,
        "version": version_str,
        "major": major,
        "supports_autoconnect": bool(major >= RECOMMENDED_CHROME_MAJOR),
        "recommended_major": RECOMMENDED_CHROME_MAJOR,
    }


def detect_ascii_workspaces(extra: list[str] | None = None) -> list[str]:
    roots: list[str] = []
    if extra:
        for item in extra:
            p = str(Path(item).expanduser().resolve())
            if is_ascii(p) and p not in roots:
                roots.append(p)

    if IS_WIN:
        try:
            bitmask = ctypes.windll.kernel32.GetLogicalDrives()
            for idx in range(26):
                if bitmask & (1 << idx):
                    letter = chr(ord("A") + idx)
                    drv = f"{letter}:\\"
                    dtype = ctypes.windll.kernel32.GetDriveTypeW(drv)
                    if dtype == 3:  # DRIVE_FIXED
                        if drv not in roots:
                            roots.append(drv)
        except Exception:
            for letter in ("C", "D", "E"):
                drv = f"{letter}:\\"
                if os.path.exists(drv) and drv not in roots:
                    roots.append(drv)
        # Prefer non-C data drives first if present, keep C:\ included so desktop/downloads also work
        roots.sort(key=lambda d: (0 if not d.upper().startswith("C:") else 1, d))
    else:
        home = str(Path.home())
        if is_ascii(home) and home not in roots:
            roots.append(home)
        elif "/" not in roots:
            roots.append("/")
    return roots


def choose_mcp_install_dir(custom_dir: str | None = None) -> Path:
    if custom_dir:
        return Path(custom_dir).expanduser().resolve()
    home = Path.home()
    cand_home = home / ".omni-video-publisher" / "mcp"
    if is_ascii(str(cand_home)):
        return cand_home
    # Windows fallback when %USERPROFILE% contains non-ASCII characters (avoids Node/MCP encoding edge cases)
    if IS_WIN:
        for drv in detect_ascii_workspaces():
            if not drv.upper().startswith("C:"):
                return Path(drv) / "omni-video-publisher-mcp"
        return Path(r"C:\omni-video-publisher-mcp")
    return Path("/tmp/omni-video-publisher-mcp")


def resolve_mcp_entry_in_dir(prefix_dir: Path) -> Path | None:
    pkg_dir = prefix_dir / "node_modules" / "chrome-devtools-mcp"
    pkg_json = pkg_dir / "package.json"
    if not pkg_json.is_file():
        return None
    try:
        data = json.loads(pkg_json.read_text(encoding="utf-8"))
        bins = data.get("bin")
        rel = None
        if isinstance(bins, str):
            rel = bins
        elif isinstance(bins, dict):
            rel = bins.get("chrome-devtools-mcp") or next(iter(bins.values()), None)
        if rel:
            entry = (pkg_dir / rel).resolve()
            if entry.is_file():
                return entry
    except Exception:
        pass
    for fallback in (
        pkg_dir / "out" / "Default" / "gen" / "src" / "bin" / "chrome-devtools-mcp.js",
        pkg_dir / "build" / "src" / "index.js",
    ):
        if fallback.is_file():
            return fallback.resolve()
    return None


def find_existing_mcp_entry(preferred_prefix: Path, node_info: dict[str, Any]) -> Path | None:
    # 1. Preferred local portable prefix
    e = resolve_mcp_entry_in_dir(preferred_prefix)
    if e:
        return e
    # 2. Global npm root if npm is available
    npm = node_info.get("npm")
    if npm:
        rc, out, _ = run_capture([npm, "root", "-g"], timeout=10)
        if rc == 0 and out:
            e2 = resolve_mcp_entry_in_dir(Path(out).parent)
            if e2:
                return e2
    return None


# =============================================================================
# 2. AI AGENT CLIENT CONFIG PATHS & DETECTION
# =============================================================================
def get_client_paths() -> dict[str, Path]:
    home = Path.home()
    codex_home = Path(os.environ.get("CODEX_HOME", str(home / ".codex"))).expanduser()
    claude_dir = Path(os.environ.get("CLAUDE_CONFIG_DIR", str(home))).expanduser()
    return {
        "codex": codex_home / "config.toml",
        "claude": claude_dir / ".claude.json" if claude_dir == home else claude_dir / "claude.json",
        "antigravity": home / ".gemini" / "antigravity" / "mcp_config.json",
        "gemini": home / ".gemini" / "settings.json",
        "cursor": home / ".cursor" / "mcp.json",
    }


def client_has_chrome_mcp(client: str, cfg_path: Path) -> bool:
    if not cfg_path.is_file():
        return False
    try:
        raw = cfg_path.read_text(encoding="utf-8", errors="replace")
        if client == "codex":
            return bool(re.search(r"^\s*\[mcp_servers\.(?:\"chrome-devtools\"|'chrome-devtools'|chrome-devtools)\]\s*$", raw, re.MULTILINE))
        data = json.loads(raw)
        servers = data.get("mcpServers") or {}
        return "chrome-devtools" in servers
    except Exception:
        return False


def detect_clients() -> dict[str, dict[str, Any]]:
    paths = get_client_paths()
    cli_bins = {
        "codex": shutil.which("codex"),
        "claude": shutil.which("claude"),
        "antigravity": shutil.which("agy") or shutil.which("antigravity"),
        "gemini": shutil.which("gemini"),
        "cursor": shutil.which("cursor"),
    }
    res: dict[str, dict[str, Any]] = {}
    for name, cfg in paths.items():
        detected = bool(cli_bins[name] or cfg.is_file() or cfg.parent.is_dir())
        res[name] = {
            "detected": detected,
            "cli": cli_bins[name],
            "config_path": str(cfg),
            "config_exists": cfg.is_file(),
            "chrome_devtools_configured": client_has_chrome_mcp(name, cfg),
        }
    return res


# =============================================================================
# 3. INSTALLERS (FFmpeg via imageio-ffmpeg, chrome-devtools-mcp via npm)
# =============================================================================
def install_ffmpeg_user() -> dict[str, Any]:
    cmd = [sys.executable, "-m", "pip", "install", "--user", "--upgrade", "imageio-ffmpeg"]
    rc, out, err = run_capture(cmd, timeout=180)
    if rc == 0:
        # Re-check via fresh subprocess so newly installed site-packages are visible
        chk_rc, chk_out, _ = run_capture(
            [sys.executable, "-c", "import imageio_ffmpeg; print(imageio_ffmpeg.get_ffmpeg_exe())"],
            timeout=20,
        )
        return {"ok": chk_rc == 0, "method": "pip imageio-ffmpeg", "path": chk_out if chk_rc == 0 else None}
    return {"ok": False, "method": "pip imageio-ffmpeg", "error": (err or out)[-500:]}


def install_chrome_mcp_local(prefix_dir: Path, node_info: dict[str, Any]) -> dict[str, Any]:
    npm = node_info.get("npm")
    if not npm:
        return {"ok": False, "error": "npm not found on PATH. Install Node.js 20+ first."}
    prefix_dir.mkdir(parents=True, exist_ok=True)
    env = os.environ.copy()
    if node_info.get("node"):
        node_dir = str(Path(node_info["node"]).parent)
        env["PATH"] = node_dir + os.pathsep + env.get("PATH", "")
    cmd = [npm, "install", "--no-fund", "--no-audit", "--prefix", str(prefix_dir), "chrome-devtools-mcp@latest"]
    rc, out, err = run_capture(cmd, timeout=240, env=env)
    if rc != 0:
        return {"ok": False, "error": (err or out)[-600:]}
    entry = resolve_mcp_entry_in_dir(prefix_dir)
    if not entry:
        return {"ok": False, "error": f"Installed under {prefix_dir}, but could not resolve chrome-devtools-mcp bin entry."}
    return {"ok": True, "prefix": str(prefix_dir), "entry": str(entry)}


# =============================================================================
# 4. SAFE CONFIG WRITERS (TOML for Codex, JSON for Claude/Antigravity/Gemini/Cursor)
# =============================================================================
def build_mcp_command_spec(
    node_info: dict[str, Any],
    mcp_entry: Path | None,
    workspaces: list[str],
    legacy_cdp_port: int | None = None,
) -> tuple[str, list[str]]:
    tail_args: list[str] = []
    if legacy_cdp_port:
        tail_args.append(f"--browserUrl=http://127.0.0.1:{legacy_cdp_port}")
    else:
        tail_args.append("--autoConnect")
    tail_args.append("--no-usage-statistics")
    for ws in workspaces:
        tail_args.append(f"--workspace={ws}")

    if mcp_entry and node_info.get("node"):
        return str(node_info["node"]), [str(mcp_entry), *tail_args]

    if IS_WIN:
        # Windows Rust/Codex-safe shim via cmd /c npx
        return "cmd", ["/c", "npx", "-y", "chrome-devtools-mcp@latest", *tail_args]
    return "npx", ["-y", "chrome-devtools-mcp@latest", *tail_args]


def toml_quote(s: str) -> str:
    return json.dumps(s, ensure_ascii=True)


def render_codex_toml_block(command: str, args: list[str]) -> str:
    lines = [
        "[mcp_servers.chrome-devtools]",
        f"command = {toml_quote(command)}",
        "args = [",
    ]
    for a in args:
        lines.append(f"  {toml_quote(a)},")
    lines.extend([
        "]",
        "startup_timeout_sec = 30",
        "tool_timeout_sec = 180",
        "",
    ])
    return "\n".join(lines)


def upsert_codex_toml(cfg_path: Path, command: str, args: list[str], dry_run: bool = False) -> dict[str, Any]:
    existing = cfg_path.read_text(encoding="utf-8") if cfg_path.is_file() else ""
    block = render_codex_toml_block(command, args)

    # Remove any prior [mcp_servers.chrome-devtools] section cleanly
    sec_re = re.compile(
        r"(?ms)^[ \t]*\[mcp_servers\.(?:\"chrome-devtools\"|'chrome-devtools'|chrome-devtools)\][ \t]*\r?\n.*?(?=^[ \t]*\[|\Z)"
    )
    cleaned = sec_re.sub("", existing).rstrip()
    updated = (cleaned + "\n\n" + block) if cleaned else block

    backup = None
    if not dry_run:
        cfg_path.parent.mkdir(parents=True, exist_ok=True)
        if cfg_path.is_file():
            ts = datetime.now().strftime("%Y%m%d_%H%M%S")
            backup = cfg_path.with_name(f"{cfg_path.name}.{ts}.bak")
            shutil.copy2(cfg_path, backup)
        cfg_path.write_text(updated, encoding="utf-8", newline="\n")

    return {
        "client": "codex",
        "config_path": str(cfg_path),
        "backup": str(backup) if backup else None,
        "dry_run": dry_run,
        "written_block": block,
    }


def upsert_json_mcp(client: str, cfg_path: Path, command: str, args: list[str], dry_run: bool = False) -> dict[str, Any]:
    data: dict[str, Any] = {}
    if cfg_path.is_file():
        raw = cfg_path.read_text(encoding="utf-8-sig").strip()
        if raw:
            data = json.loads(raw)
    servers = data.setdefault("mcpServers", {})
    servers["chrome-devtools"] = {"command": command, "args": args}

    backup = None
    if not dry_run:
        cfg_path.parent.mkdir(parents=True, exist_ok=True)
        if cfg_path.is_file():
            ts = datetime.now().strftime("%Y%m%d_%H%M%S")
            backup = cfg_path.with_name(f"{cfg_path.name}.{ts}.bak")
            shutil.copy2(cfg_path, backup)
        # Pure UTF-8 without BOM!
        cfg_path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n")

    return {
        "client": client,
        "config_path": str(cfg_path),
        "backup": str(backup) if backup else None,
        "dry_run": dry_run,
        "entry": servers["chrome-devtools"],
    }


def install_skill_copy(repo_root: Path, targets: list[str], dry_run: bool = False) -> list[dict[str, Any]]:
    home = Path.home()
    skill_dirs_map = {
        "codex": Path(os.environ.get("CODEX_HOME", str(home / ".codex"))).expanduser() / "skills" / "omni-video-publisher",
        "claude": home / ".claude" / "skills" / "omni-video-publisher",
        "antigravity": home / ".gemini" / "antigravity" / "skills" / "omni-video-publisher",
        "gemini": home / ".gemini" / "skills" / "omni-video-publisher",
    }
    copy_items = ["SKILL.md", "scripts", "references", "examples"]
    results = []
    for t in targets:
        dest = skill_dirs_map.get(t)
        if not dest:
            continue
        if dest.resolve() == repo_root.resolve():
            results.append({"client": t, "dest": str(dest), "status": "already_in_place"})
            continue
        if not dry_run:
            dest.mkdir(parents=True, exist_ok=True)
            for item in copy_items:
                src = repo_root / item
                dst = dest / item
                if src.is_dir():
                    shutil.copytree(
                        src,
                        dst,
                        dirs_exist_ok=True,
                        ignore=shutil.ignore_patterns("__pycache__", "*.pyc"),
                    )
                elif src.is_file():
                    shutil.copy2(src, dst)
        results.append({"client": t, "dest": str(dest), "status": "dry_run" if dry_run else "installed"})
    return results


# =============================================================================
# 5. MAIN CLI
# =============================================================================
def main() -> int:
    ap = argparse.ArgumentParser(description="Omni Video Publisher — Environment Doctor & Zero-Touch MCP Bootstrapper")
    ap.add_argument("--check", action="store_true", help="Inspect environment without changing any files (default if --apply is omitted)")
    ap.add_argument("--apply", action="store_true", help="Automatically configure chrome-devtools MCP for target AI client(s)")
    ap.add_argument(
        "--client",
        default="auto",
        choices=("auto", "codex", "claude", "antigravity", "gemini", "cursor", "all"),
        help="Target AI agent client to configure (default: auto)",
    )
    ap.add_argument("--install-mcp", action="store_true", help="Install chrome-devtools-mcp locally into a pure-ASCII folder (faster & avoids Windows npx ENOENT)")
    ap.add_argument("--install-ffmpeg", action="store_true", help="Auto-install bundled ffmpeg via `pip install --user imageio-ffmpeg` if ffmpeg is missing")
    ap.add_argument("--install-skill", action="store_true", help="Copy SKILL.md, scripts/, references/, examples/ into global client skills directory")
    ap.add_argument("--mcp-dir", default="", help="Custom pure-ASCII directory for local chrome-devtools-mcp install")
    ap.add_argument("--workspace", action="append", default=[], help="Extra pure-ASCII workspace root(s) to allow for file uploads (repeatable)")
    ap.add_argument("--legacy-cdp-port", type=int, default=0, help="Use --browserUrl=http://127.0.0.1:<port> instead of --autoConnect (for Chrome < 144)")
    ap.add_argument("--dry-run", action="store_true", help="Preview generated MCP configs without writing files")
    ap.add_argument("--json", action="store_true", help="Print machine-readable JSON output")
    args = ap.parse_args()

    repo_root = Path(__file__).resolve().parent.parent
    py_ok = sys.version_info >= (3, 9)
    ffmpeg_info = detect_ffmpeg()
    node_info = detect_node()
    chrome_info = detect_chrome()
    clients = detect_clients()
    workspaces = detect_ascii_workspaces(args.workspace)
    mcp_prefix = choose_mcp_install_dir(args.mcp_dir or None)
    existing_entry = find_existing_mcp_entry(mcp_prefix, node_info)

    report: dict[str, Any] = {
        "os": platform.platform(),
        "python": {"ok": py_ok, "version": platform.python_version(), "executable": sys.executable},
        "ffmpeg": ffmpeg_info,
        "node": node_info,
        "chrome": chrome_info,
        "workspaces": workspaces,
        "mcp_local_prefix": str(mcp_prefix),
        "mcp_resolved_entry": str(existing_entry) if existing_entry else None,
        "clients": clients,
        "actions": [],
        "warnings": [],
        "next_human_steps": [],
    }

    if not node_info["ok"]:
        report["warnings"].append(
            f"Node.js >= {MIN_NODE_MAJOR} is required for chrome-devtools-mcp (found: {node_info['version'] or 'none'})."
        )
    if not chrome_info["ok"]:
        report["warnings"].append("Google Chrome / Chromium executable was not auto-detected in standard paths.")
    elif not chrome_info["supports_autoconnect"] and not args.legacy_cdp_port:
        report["warnings"].append(
            f"Chrome {chrome_info['version']} is below v{RECOMMENDED_CHROME_MAJOR}; update Chrome for --autoConnect or pass --legacy-cdp-port 9222."
        )

    if args.apply:
        # Optional FFmpeg auto-install
        if args.install_ffmpeg and not ffmpeg_info["ok"]:
            if args.dry_run:
                report["actions"].append({"action": "install_ffmpeg", "dry_run": True, "cmd": f"{sys.executable} -m pip install --user imageio-ffmpeg"})
            else:
                res_ff = install_ffmpeg_user()
                report["actions"].append({"action": "install_ffmpeg", **res_ff})
                if res_ff.get("ok"):
                    report["ffmpeg"] = {"ok": True, "source": "imageio-ffmpeg", "path": res_ff.get("path")}
                else:
                    report["warnings"].append(f"FFmpeg auto-install failed: {res_ff.get('error')}")

        # Optional local chrome-devtools-mcp install
        mcp_entry = existing_entry
        if args.install_mcp and not mcp_entry:
            if args.dry_run:
                report["actions"].append({"action": "install_mcp", "dry_run": True, "prefix": str(mcp_prefix)})
            else:
                res_mcp = install_chrome_mcp_local(mcp_prefix, node_info)
                report["actions"].append({"action": "install_mcp", **res_mcp})
                if res_mcp.get("ok"):
                    mcp_entry = Path(res_mcp["entry"])
                    report["mcp_resolved_entry"] = str(mcp_entry)
                else:
                    report["warnings"].append(f"Local MCP install failed ({res_mcp.get('error')}); falling back to npx.")

        # Determine target clients
        if args.client == "all":
            targets = ["codex", "claude", "antigravity", "gemini", "cursor"]
        elif args.client == "auto":
            targets = [k for k, v in clients.items() if v["detected"]]
            if not targets:
                targets = ["codex"]
        else:
            targets = [args.client]

        legacy_port = args.legacy_cdp_port or (9222 if (chrome_info["ok"] and not chrome_info["supports_autoconnect"]) else None)
        cmd_exe, cmd_args = build_mcp_command_spec(node_info, mcp_entry, workspaces, legacy_cdp_port=legacy_port)
        cfg_paths = get_client_paths()

        for cli_name in targets:
            cfg_p = cfg_paths[cli_name]
            if cli_name == "codex":
                r = upsert_codex_toml(cfg_p, cmd_exe, cmd_args, dry_run=args.dry_run)
            else:
                r = upsert_json_mcp(cli_name, cfg_p, cmd_exe, cmd_args, dry_run=args.dry_run)
            report["actions"].append({"action": "configure_mcp", **r})

        if args.install_skill:
            skill_res = install_skill_copy(repo_root, targets, dry_run=args.dry_run)
            report["actions"].append({"action": "install_skill", "results": skill_res})

        # Exact minimal human handoff steps
        if legacy_port:
            report["next_human_steps"].append(
                f"Launch Chrome with remote debugging: chrome --remote-debugging-port={legacy_port} and sign in to your creator studios."
            )
        else:
            report["next_human_steps"].append(
                "In Google Chrome, open chrome://inspect/#remote-debugging, toggle remote debugging ON, click Allow, and log into your creator studios."
            )
        report["next_human_steps"].append(
            "Restart / reload your AI agent session (e.g. exit and re-open Codex, or click Refresh MCP) so the newly configured chrome-devtools MCP tools load."
        )

    if args.json:
        print(json.dumps(report, ensure_ascii=False, indent=2))
    else:
        print("=== Omni Video Publisher — Environment Bootstrap & Doctor ===")
        print(f"OS      : {report['os']}")
        print(f"Python  : {'OK' if py_ok else 'FAIL'} ({report['python']['version']})")
        print(f"FFmpeg  : {'OK' if report['ffmpeg']['ok'] else 'MISSING'} ({report['ffmpeg']['source'] or 'run --install-ffmpeg'})")
        print(f"Node.js : {'OK' if node_info['ok'] else 'MISSING/OLD'} ({node_info['version'] or 'not found'}; need >= v{MIN_NODE_MAJOR})")
        print(f"Chrome  : {'OK' if chrome_info['ok'] else 'MISSING'} ({chrome_info['version'] or 'not found'}; autoConnect={'YES' if chrome_info['supports_autoconnect'] else 'LEGACY'})")
        print(f"Roots   : {', '.join(workspaces)}")
        print("Clients :")
        for cname, cinfo in clients.items():
            mark = "CONFIGURED" if cinfo["chrome_devtools_configured"] else ("DETECTED" if cinfo["detected"] else "not found")
            print(f"  - {cname:12s}: {mark:10s} ({cinfo['config_path']})")
        if report["actions"]:
            print("Actions :")
            for act in report["actions"]:
                a_name = act.get("action")
                if a_name == "configure_mcp":
                    tag = "DRY-RUN" if act.get("dry_run") else "UPDATED"
                    print(f"  - [{tag}] {act['client']} -> {act['config_path']}")
                else:
                    print(f"  - {a_name}: {act}")
        if report["warnings"]:
            print("Warnings:")
            for w in report["warnings"]:
                print(f"  ! {w}")
        if report["next_human_steps"]:
            print("Next Human Steps (2 one-time clicks):")
            for i, s in enumerate(report["next_human_steps"], 1):
                print(f"  {i}. {s}")

    return 0 if (py_ok and node_info["ok"]) else 1


if __name__ == "__main__":
    raise SystemExit(main())
