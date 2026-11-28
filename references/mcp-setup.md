# Chrome DevTools MCP Setup & Network Acceleration Guide

`omni-video-publisher` operates your **existing, already-logged-in Google Chrome** through the official **`chrome-devtools-mcp`** server (`--autoConnect`). No OAuth apps, no API keys, and no storing passwords in plaintext.

---

## 1. Install `chrome-devtools-mcp`

Requires Node.js `v20+` (recommended `v22+`).

### macOS / Linux
```bash
npm install -g chrome-devtools-mcp@latest
```

### Windows (Portable Drive Install — Keeps `C:` Clean)
```powershell
New-Item -ItemType Directory -Force "D:\dev\mcp\chrome-devtools" | Out-Null
Set-Location "D:\dev\mcp\chrome-devtools"
npm install chrome-devtools-mcp@latest
```

---

## 2. Configure Your AI Agent's `mcp_config.json`

Add the `chrome-devtools` server with `--autoConnect` and **pure UTF-8 ASCII** `--workspace` roots covering where your videos and covers live.

### Windows Example
```json
{
  "mcpServers": {
    "chrome-devtools": {
      "command": "node",
      "args": [
        "D:\\dev\\mcp\\chrome-devtools\\node_modules\\chrome-devtools-mcp\\out\\Default\\gen\\src\\bin\\chrome-devtools-mcp.js",
        "--autoConnect",
        "--no-usage-statistics",
        "--workspace=E:\\",
        "--workspace=D:\\"
      ]
    }
  }
}
```

### macOS / Linux Example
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
        "--workspace=/Users/you/Videos"
      ]
    }
  }
}
```

> **CRITICAL — Pure UTF-8 ASCII Workspace Roots**:
> On Windows, never write non-ASCII Chinese directory names into `mcp_config.json` via PowerShell redirection (GBK encoding can corrupt the JSON closing quote and cause `exit status 0xffffffff`). Always pass top-level ASCII drive roots (`--workspace=E:\`, `--workspace=D:\`) and save the file as pure UTF-8 without BOM.

After editing `mcp_config.json`, click **Reload / Refresh MCP** in your agent client (or start a new session).

---

## 3. Enable Remote Debugging in External Chrome (One-Time)

1. Open your normal Google Chrome (v144+) and sign into the platforms you want to publish to:
   - Xiaohongshu: `https://creator.xiaohongshu.com`
   - Bilibili: `https://member.bilibili.com`
   - Douyin: `https://creator.douyin.com`
   - X (Twitter): `https://x.com`
   - YouTube Studio: `https://studio.youtube.com`
2. Open a new tab and navigate to:
   ```text
   chrome://inspect/#remote-debugging
   ```
3. Toggle remote debugging **ON**, and click **Allow** when Chrome asks permission for the local MCP connection.
4. Keep Chrome open while the agent publishes.

---

## 4. Network & Proxy Split Routing (Fast Uploads on All 5 Platforms!)

Cross-posting simultaneously to **Chinese domestic studios** (Douyin, Xiaohongshu, Bilibili) and **global platforms** (X, YouTube) requires smart split routing:

- **Turn OFF full-browser proxy extensions** (they force 100 MB Douyin/Bilibili uploads through an overseas tunnel, collapsing upload speed from 3 MB/s down to ~200 KB/s).
- **Use System Proxy in `Rule (规则)` mode** (e.g., Clash Verge / Mihomo / Surge):
  - `*.douyin.com`, `*.bytedance.com`, `*.xiaohongshu.com`, `*.xhscdn.com`, `*.bilibili.com`, `*.bilivideo.com` → **`DIRECT`** (full local upload speed, 10–30 seconds per video).
  - `*.x.com`, `*.twitter.com`, `*.twimg.com`, `*.youtube.com`, `*.googleapis.com`, `*.googlevideo.com` → **`PROXY`** (smooth uploads to X and YouTube Studio).
  - Note: Checking an overseas IP test site will still display your proxy exit IP because that domain matches a proxy rule — domestic video CDNs still upload directly.
- **Use `--auto-proxy` (`_Share.mp4`, CRF 22)** for Xiaohongshu and X when the master file exceeds 55 MB: cuts upload time nearly in half while still passing Xiaohongshu's `检测为高清视频` quality badge.

---

## 5. Preventing & Recovering From MCP Mutex Deadlocks

`chrome-devtools-mcp` executes CDP calls through a serialized global mutex:

1. **Never call `close_page` on a tab with an active upload or unsaved form**: Chrome raises a native `beforeunload` modal ("Leave site?"), causing `page.close()` to wait forever while holding the mutex. If a tab gets stuck, call `new_page` to open a clean tab and ignore the old tab.
2. **Never issue two `upload_file` calls in parallel**: Chrome's file-chooser hook is single-slot. Run at most one `upload_file` per turn.
3. **Never combine `take_screenshot` on a background tab with an active `upload_file`**: Always `select_page` first, then screenshot in a clean turn.
4. **Recovery if deadlocked**: Terminate only the hung `chrome-devtools-mcp` Node process (leave Chrome open) and click **Refresh MCP** in your agent client.
