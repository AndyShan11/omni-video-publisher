# AGENTS.md — Omni Video Publisher

Universal instructions for AI coding and browser agents (Antigravity, Claude Code, Codex, Gemini CLI, OpenCode) operating the **`omni-video-publisher`** Skill.

- **Primary Skill Spec**: [`SKILL.md`](SKILL.md)
- **Preflight CLI**: `python scripts/prepare_package.py --video <video> --copy <copy> --platforms xhs,bilibili,douyin,x,youtube --auto-proxy --auto-covers --out publish_plan.json`
- **MCP Connection & Network Tuning**: [`references/mcp-setup.md`](references/mcp-setup.md)
- **5-Platform Specs**: [`references/platform-specs.md`](references/platform-specs.md)
- **Live DOM Recipes**: [`references/dom-playbook-5platforms.md`](references/dom-playbook-5platforms.md)

## Hard Constraints

1. Never execute two `upload_file` calls in parallel across tabs.
2. Never call `close_page` on tabs with active uploads or `beforeunload` prompts.
3. Never attempt to solve or bypass CAPTCHAs, anti-bot gates, or 2FA prompts.
4. Always verify covers visually before final reporting.
