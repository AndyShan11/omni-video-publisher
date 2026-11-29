# AGENTS.md — Omni Video Publisher

Universal instructions for AI coding and browser agents (**OpenAI Codex, Claude Code, Antigravity, Gemini CLI, Cursor**) operating the **`omni-video-publisher`** Skill.

- **Primary Skill Spec**: [`SKILL.md`](SKILL.md)
- **Stage 0 Auto-Bootstrap (Fresh Machine / Codex Setup)**:
  - Check environment: `python scripts/bootstrap.py --check --json`
  - Auto-configure `chrome-devtools` MCP + bundled `ffmpeg`: `python scripts/bootstrap.py --apply --client auto --install-mcp --install-ffmpeg`
- **Stage 1 Preflight CLI**: `python scripts/prepare_package.py --video <video> --copy <copy> --platforms xhs,bilibili,douyin,x,youtube --auto-proxy --auto-covers --out publish_plan.json`
- **MCP Setup & Multi-Agent Config Guide**: [`references/mcp-setup.md`](references/mcp-setup.md)
- **5-Platform Specs**: [`references/platform-specs.md`](references/platform-specs.md)
- **History Style Readers & Live DOM Recipes**: [`references/dom-playbook-5platforms.md`](references/dom-playbook-5platforms.md)

## Hard Constraints

1. If `chrome-devtools` MCP tools or `ffmpeg` are missing on a fresh machine, run `scripts/bootstrap.py` first instead of failing — then ask the user only for Chrome's `chrome://inspect/#remote-debugging` toggle and a single session restart.
2. Never execute two `upload_file` calls in parallel across tabs.
3. Never call `close_page` on tabs with active uploads or `beforeunload` prompts.
4. Never attempt to solve or bypass CAPTCHAs, anti-bot gates, or 2FA prompts.
5. Always verify covers visually via screenshots before final reporting.
