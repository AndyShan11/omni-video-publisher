# Chrome DevTools MCP Setup, Multi-Agent Auto-Bootstrap & Network Guide

`omni-video-publisher` operates your **existing, already-logged-in Google Chrome** through the official **`chrome-devtools-mcp`** server (`--autoConnect`). No OAuth apps, no API keys, and no storing passwords in plaintext.

---

## 1. Fastest Path: One-Command Auto-Bootstrap (Recommended for New Machines)

Instead of editing TOML/JSON manually, run the bundled zero-dependency bootstrap script. It works on **Windows, macOS, and Linux** and auto-configures **Codex, Claude Code, Antigravity, Gemini CLI, or Cursor** without hardcoded paths:

```bash
# Step A — Inspect your current environment (read-only)
python scripts/bootstrap.py --check

# Step B — Auto-install chrome-devtools-mcp + bundled ffmpeg + write MCP config
# Replace `--client auto` with `codex`, `claude`, `antigravity`, `gemini`, or `all` as needed
python scripts/bootstrap.py --apply --client auto --install-mcp --install-ffmpeg
```

> Want to preview the exact TOML/JSON patch before writing anything? Add `--dry-run`.
> Want to copy the Skill into `~/.codex/skills/omni-video-publisher` (or `~/.claude/skills/...`) at the same time? Add `--install-skill`.

What `scripts/bootstrap.py` automatically solves:
- **Zero admin `ffmpeg`**: installs `imageio-ffmpeg` into user site-packages if `ffmpeg` is missing (`prepare_package.py` discovers it automatically).
- **Zero Windows `npx` / Codex `ENOENT` traps**: installs `chrome-devtools-mcp@latest` into a pure-ASCII local directory (`~/.omni-video-publisher/mcp`, or an ASCII drive fallback if Windows `%USERPROFILE%` contains non-ASCII characters) and registers the direct `node` + JS binary entry — starting ~5× faster than `npx -y`.
- **Auto-detected pure-ASCII `--workspace` roots**: detects real local fixed drives on Windows (`C:\`, `D:\`, `E:\`…) or `$HOME` on macOS/Linux.
- **Safe backups**: always saves a timestamped `*.bak` before modifying any existing config file, writing pure UTF-8 (no BOM).

---

## 2. Manual Configuration by AI Agent Client

Prerequisites: **Node.js v20+** (`winget install OpenJS.NodeJS.LTS` / `brew install node`) and **Python 3.9+**.

### A. OpenAI Codex (`~/.codex/config.toml`)

> **Why `tool_timeout_sec = 180` matters in Codex**: Codex defaults to a 60s MCP tool timeout, which can cut off 100 MB video uploads mid-flight. Always set `tool_timeout_sec = 180`.
> **Windows Codex Tip**: Codex CLI runs on Rust/Tokio, where bare `"npx"` can hit `ENOENT`. Use `command = "cmd"` with `args = ["/c", "npx", ...]` OR run `bootstrap.py --install-mcp` to invoke `node.exe` directly.

**macOS / Linux (`~/.codex/config.toml`)**:
```toml
[mcp_servers.chrome-devtools]
command = "npx"
args = [
  "-y",
  "chrome-devtools-mcp@latest",
  "--autoConnect",
  "--no-usage-statistics",
  "--workspace=/Users/yourname",
]
startup_timeout_sec = 30
tool_timeout_sec = 180
```

**Windows (`%USERPROFILE%\.codex\config.toml`)**:
```toml
[mcp_servers.chrome-devtools]
command = "cmd"
args = [
  "/c",
  "npx",
  "-y",
  "chrome-devtools-mcp@latest",
  "--autoConnect",
  "--no-usage-statistics",
  "--workspace=C:\\",
  "--workspace=D:\\",
]
startup_timeout_sec = 30
tool_timeout_sec = 180
```

Or register via CLI (macOS/Linux):
```bash
codex mcp add chrome-devtools -- npx -y chrome-devtools-mcp@latest --autoConnect --no-usage-statistics --workspace="$HOME"
```

### B. Claude Code (`claude mcp add` / `~/.claude.json`)

```bash
# macOS / Linux
claude mcp add --scope user chrome-devtools -- npx -y chrome-devtools-mcp@latest --autoConnect --no-usage-statistics --workspace="$HOME"

# Windows PowerShell
claude mcp add --scope user chrome-devtools -- cmd /c npx -y chrome-devtools-mcp@latest --autoConnect --no-usage-statistics --workspace=C:\ --workspace=D:\
```

### C. Antigravity (`~/.gemini/antigravity/mcp_config.json`) & Gemini CLI (`~/.gemini/settings.json`)

```json
{
  "mcpServers": {
    "chrome-devtools": {
      "command": "npx",
      "args": [
        "-y",
        "chrome-devtools-mcp@latest",
        "--autoConnect",
        "--no-usage-statistics",
        "--workspace=/Users/yourname"
      ]
    }
  }
}
```
*(On Windows, replace `"command": "npx"` with `"command": "cmd"`, prepend `"/c", "npx"` to `args`, and use pure ASCII drive roots like `"--workspace=C:\\"`, `"--workspace=D:\\"` — or simply run `python scripts/bootstrap.py --apply --client antigravity --install-mcp`.)*

> **CRITICAL — Pure UTF-8 ASCII Workspace Roots**:
> On Windows, never write non-ASCII Chinese directory names into JSON/TOML configs via PowerShell `>` redirection (GBK encoding corrupts quotes and crashes MCP startup). Always pass pure ASCII drive roots (`C:\`, `D:\`, `E:\`) and save UTF-8 without BOM.

After updating config, **restart Codex / Claude Code / Gemini CLI** (or click **Refresh MCP** in Antigravity) so the new tools appear.

---

## 3. Enable Remote Debugging in External Chrome (One-Time Human Step)

### Chrome v144+ (Recommended — `--autoConnect`, No Chrome Restart Required)
1. Open your normal Google Chrome and sign into the creator studios you plan to use:
   - Xiaohongshu: `https://creator.xiaohongshu.com`
   - Bilibili: `https://member.bilibili.com`
   - Douyin: `https://creator.douyin.com`
   - X (Twitter): `https://x.com`
   - YouTube Studio: `https://studio.youtube.com`
2. Open a new tab and navigate to:
   ```text
   chrome://inspect/#remote-debugging
   ```
3. Toggle remote debugging **ON**, and click **Allow** when Chrome prompts for the local MCP connection.
4. Keep Chrome open while the agent publishes.

### Legacy Fallback (Chrome < v144)
If your Chrome version is older than v144 and does not have `chrome://inspect/#remote-debugging`:
1. Run `python scripts/bootstrap.py --apply --client auto --legacy-cdp-port 9222` (configures `--browserUrl=http://127.0.0.1:9222`).
2. Launch Chrome with remote debugging enabled:
   - Windows: `"C:\Program Files\Google\Chrome\Application\chrome.exe" --remote-debugging-port=9222`
   - macOS: `/Applications/Google\ Chrome.app/Contents/MacOS/Google\ Chrome --remote-debugging-port=9222`

---

## 4. Network & Proxy Split Routing (Fast Uploads on All 5 Platforms!)

Cross-posting simultaneously to **Chinese domestic studios** (Douyin, Xiaohongshu, Bilibili) and **global platforms** (X, YouTube) works best with rule-based split routing:

- **Turn OFF full-browser proxy extensions** (they route 100 MB Douyin/Bilibili uploads through an overseas tunnel, collapsing upload speed from 3 MB/s down to ~200 KB/s).
- **Use System Proxy in `Rule (规则)` mode** (e.g., Clash Verge / Mihomo / Surge):
  - `*.douyin.com`, `*.bytedance.com`, `*.xiaohongshu.com`, `*.xhscdn.com`, `*.bilibili.com`, `*.bilivideo.com` → **`DIRECT`** (full local upload speed, 10–30s per video).
  - `*.x.com`, `*.twitter.com`, `*.twimg.com`, `*.youtube.com`, `*.googleapis.com`, `*.googlevideo.com` → **`PROXY`**.
- **Use `--auto-proxy` (`_Share.mp4`, CRF 22)** for Xiaohongshu and X when master > 55 MB: cuts upload time in half while still passing Xiaohongshu's `检测为高清视频` badge.

---

## 5. Preventing & Recovering From MCP Mutex Deadlocks

`chrome-devtools-mcp` executes CDP calls through a serialized global mutex:

1. **Never call `close_page` on a tab with an active upload or unsaved form**: Chrome raises a native `beforeunload` modal ("Leave site?"), causing `page.close()` to wait forever while holding the mutex. If a tab gets stuck, call `new_page` to open a clean tab and ignore the old tab.
2. **Never issue two `upload_file` calls in parallel**: Chrome's file-chooser hook is single-slot. Run at most one `upload_file` per turn.
3. **Never combine `take_screenshot` on a background tab with an active `upload_file`**: Always `select_page` first, then screenshot in a clean turn.
4. **Recovery if deadlocked**: Terminate only the hung `chrome-devtools-mcp` Node process (leave Chrome open) and restart/refresh MCP in your agent client.
