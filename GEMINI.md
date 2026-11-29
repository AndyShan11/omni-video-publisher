# GEMINI.md — Omni Video Publisher

This repository provides the **`omni-video-publisher`** Agent Skill for publishing any local video + copy bundle (or auto-cloned channel history copy) across **Xiaohongshu (小红书)**, **Bilibili (B站)**, **Douyin (抖音)**, **X (Twitter)**, and **YouTube / YouTube Shorts** via `chrome-devtools` MCP (`--autoConnect`).

## Instructions for Gemini CLI / Antigravity Agents

1. Read [`SKILL.md`](SKILL.md) before performing any upload action.
2. **Stage 0 Auto-Bootstrap**: If `chrome-devtools` MCP tools or `ffmpeg` are missing on this machine, run `python scripts/bootstrap.py --apply --client auto --install-mcp --install-ffmpeg`, then ask the user to enable `chrome://inspect/#remote-debugging` in Chrome and reload MCP once.
3. Always execute `python scripts/prepare_package.py` first to validate the video, enforce per-platform title/caption/URL constraints, and generate any missing `_Share.mp4` proxy or `3:4` / `4:3` / `16:9` covers.
4. Consult [`references/dom-playbook-5platforms.md`](references/dom-playbook-5platforms.md) for account history readers and verified DOM selectors, and [`references/mcp-setup.md`](references/mcp-setup.md) for troubleshooting.
5. Never call `upload_file` concurrently across two tabs, never call `close_page` on a dirty upload form (`beforeunload` mutex deadlock), and never solve or bypass CAPTCHAs.
