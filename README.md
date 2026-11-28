# Omni Video Publisher

> **One video. One copy file. Five platforms. Zero API keys.**
>
> An open-source, brand-agnostic AI Agent Skill (**Antigravity / Gemini CLI / Claude Code / Codex**) that prepares assets and autonomously publishes videos across **Xiaohongshu (小红书)**, **Bilibili (B站)**, **Douyin (抖音)**, **X (Twitter)**, and **YouTube / YouTube Shorts** directly through your already-logged-in Chrome browser via `chrome-devtools` MCP (`--autoConnect`).

---

## Why `omni-video-publisher`?

Publishing a single short or long-form video across 5 creator studios normally wastes 25–40 minutes of repetitive browser work and trips subtle platform traps:

- **Xiaohongshu** silently truncates titles over 20 chars, downgrades non-clickable plain `#tags`, and penalizes raw `https://` links.
- **Douyin** has hidden duplicate file inputs inside its `上传封面` modal that leave you with a black default frame if you target the wrong input or click `发布` too early.
- **Bilibili** appends your title onto the filename if filled naively, injects bogus AI tags (`REACTION`, `影视剪辑`, `记录`), and requires `4:3` or `16:9` covers.
- **X (Twitter)** counts CJK characters as 2 weighted units against its 280-char cap (standard accounts) and needs clean thread splitting for longer copy.
- **YouTube Studio** branches between **Shorts** and standard **16:9** uploads, requires an explicit Made-for-Kids selection, and returns a shareable `youtu.be/<id>` URL on publish.

`omni-video-publisher` encodes all 5 platforms' rules into a deterministic Python preflight adapter (`scripts/prepare_package.py`) + battle-tested live DOM playbooks (`references/dom-playbook-5platforms.md`) so your AI agent handles the entire pipeline autonomously while reusing your existing Chrome login sessions.

---

## 5-Platform Capability Matrix

| Platform | Auto Upload | Auto Title/Copy Adapt | URL Policy | Cover Handling | Extra Automation |
|---|---|---|---|---|---|
| **小红书 (Xiaohongshu)** | `_Share.mp4` (CRF 22 HD fast-path) | Strict `≤20` char title + ProseMirror body | Auto-strips `https://` | `3:4` custom cover + HD & cover QA check | Clickable `[话题]` chips, Collection, `原创声明` |
| **B站 (Bilibili)** | Master `.mp4` | Native value-setter (`≤80` chars) + `.ql-editor` | Preserves clean URLs | `4:3` or `16:9` custom cover | Partition picker, AI spam-tag scrubber, Campaign topic, Zero-CAPTCHA edit swap |
| **抖音 (Douyin)** | Master `.mp4` | `≤30` char title + DraftJS `#tag ` chips | Auto-strips `https://` | `3:4` vertical cover (exact modal input + post-publish visual audit) | Official campaign / collection selection |
| **X (Twitter)** | Master / ≤512 MB MP4 | Weighted 280-char (CJK=2, URL=23) + auto-Thread | Preserves URLs (`t.co`) | Native video player preview | Multi-tweet Thread composer for long copy |
| **YouTube / Shorts** | Master `.mp4` (auto Shorts detection) | `≤100` char title + `≤5000` char description | Preserves full URLs & chapters | `16:9` custom thumbnail (long-form) | Audience (Not Made for Kids), Tags, Public/Unlisted/Private/Schedule, captures `youtu.be` URL |

---

## Architecture

```mermaid
flowchart LR
    A["Input Bundle\nvideo.mp4 + copy.md\n(+ optional covers)"] --> B["scripts/prepare_package.py\nffprobe/ffmpeg Preflight\nProxy + Auto-Covers + Copy Rules"]
    B --> C["publish_plan.json\nValidated 5-Platform Manifest"]
    C --> D["AI Agent\nAntigravity / Claude / Codex"]
    D -->|chrome-devtools MCP --autoConnect| E["Your Logged-In Chrome\nZero API Keys · Zero Re-Login"]
    E --> P1["小红书"]
    E --> P2["B站"]
    E --> P3["抖音"]
    E --> P4["X / Twitter"]
    E --> P5["YouTube"]
```

---

## Quick Start

### 1. Install the Skill

Clone into your workspace's agent skills directory (works across Antigravity, Claude Code, Codex, and Gemini CLI):

```bash
git clone https://github.com/<your-username>/omni-video-publisher.git .agents/skills/omni-video-publisher
```

### 2. Enable External Chrome Auto-Connect (One-Time Setup)

1. Configure `chrome-devtools-mcp` with `--autoConnect` and UTF-8 ASCII `--workspace` roots (full Windows/macOS/Linux instructions in [`references/mcp-setup.md`](references/mcp-setup.md)).
2. In your regular Google Chrome (v144+), log into the creator studios you plan to use, open `chrome://inspect/#remote-debugging`, and toggle remote debugging **ON**.

### 3. Prepare Your Bundle & Prompt Your Agent

Put your video and copy file together (see [`examples/sample-bundle/copy.md`](examples/sample-bundle/copy.md)), then tell your agent:

> "Use `omni-video-publisher` to validate `./my-video/demo.mp4` and `./my-video/copy.md`, auto-generate any missing covers, and publish to 小红书, B站, 抖音, X, and YouTube."

Or run the standalone preflight CLI directly first:

```bash
python scripts/prepare_package.py \
  --video "./my-video/demo.mp4" \
  --copy "./my-video/copy.md" \
  --platforms "xhs,bilibili,douyin,x,youtube" \
  --auto-proxy \
  --auto-covers \
  --out "./my-video/publish_plan.json"
```

---

## Repository Structure

```text
omni-video-publisher/
├── SKILL.md                           # Universal Skill specification & guardrails
├── GEMINI.md / CLAUDE.md / AGENTS.md  # Cross-agent entry points
├── README.md                          # Documentation & architecture overview
├── LICENSE                            # MIT License
├── references/
│   ├── mcp-setup.md                   # Chrome DevTools MCP setup, proxy routing & mutex safety
│   ├── platform-specs.md              # Complete 5-platform technical & copy specification
│   └── dom-playbook-5platforms.md     # Verified live DOM selectors & JS recipes for all 5 sites
├── scripts/
│   └── prepare_package.py             # Universal ffprobe/ffmpeg validator, cover & proxy generator
├── examples/
│   └── sample-bundle/copy.md          # Universal copy template with per-platform overrides
└── promo/                             # 30s 60fps Apple Keynote 3D showcase video + covers + copy
```

---

## 30-Second Showcase Promo Video

Included under [`promo/`](promo/) is a 30-second `1080×1920 @ 60fps` Apple Keynote / VisionOS 3D promotional video introducing `omni-video-publisher`, complete with `3:4`, `4:3`, and `16:9` covers and ready-to-publish 5-platform launch copy (`promo/发布文案_5平台.md`).

- Promo BGM: *Signal to Noise* by Scott Buckley — released under CC-BY 4.0 (`www.scottbuckley.com.au`).

## License

MIT License — see [`LICENSE`](LICENSE).
