# CLAUDE.md — Omni Video Publisher

This repository provides the **`omni-video-publisher`** Agent Skill for cross-posting any video + copy file (or auto-cloned channel history copy) to **Xiaohongshu (小红书)**, **Bilibili (B站)**, **Douyin (抖音)**, **X (Twitter)**, and **YouTube / YouTube Shorts** via `chrome-devtools` MCP (`--autoConnect`).

## Operating Rules for Claude Code

1. Load [`SKILL.md`](SKILL.md) as the primary execution procedure.
2. **Stage 0 Auto-Bootstrap**: If `chrome-devtools` MCP tools or `ffmpeg` are not yet available on this machine, immediately run `python scripts/bootstrap.py --apply --client claude --install-mcp --install-ffmpeg`, then guide the user to enable `chrome://inspect/#remote-debugging` in Chrome and restart Claude Code once.
3. Always run `python scripts/prepare_package.py` before touching browser tabs so all 5 platform constraints (character caps, URL stripping on Douyin/Xiaohongshu, X 280-char weighted counting & thread splitting, YouTube Shorts detection, and cover ratios) are verified in `publish_plan.json`.
4. Follow [`references/dom-playbook-5platforms.md`](references/dom-playbook-5platforms.md) for account history style readers and platform-native DOM scripts, and strictly serialize `upload_file` (at most one per turn).
5. Visually verify uploaded covers via screenshots and never bypass CAPTCHAs or login walls.
