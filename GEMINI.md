# GEMINI.md — Omni Video Publisher

This repository provides the **`omni-video-publisher`** Skill for publishing any local video + copy bundle across **Xiaohongshu (小红书)**, **Bilibili (B站)**, **Douyin (抖音)**, **X (Twitter)**, and **YouTube / YouTube Shorts** via `chrome-devtools` MCP (`--autoConnect`).

## Instructions for Gemini / Antigravity Agents

1. Read [`SKILL.md`](SKILL.md) before performing any upload action.
2. Always execute `python scripts/prepare_package.py` first to validate the video, enforce per-platform title/caption/URL constraints, and generate any missing `_Share.mp4` proxy or `3:4` / `4:3` / `16:9` covers.
3. Consult [`references/dom-playbook-5platforms.md`](references/dom-playbook-5platforms.md) for verified DOM selectors and [`references/mcp-setup.md`](references/mcp-setup.md) if Chrome MCP connection fails.
4. Never call `upload_file` concurrently across two tabs, never call `close_page` on a dirty upload form (`beforeunload` mutex deadlock), and never solve or bypass CAPTCHAs.
