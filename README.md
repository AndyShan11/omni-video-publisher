# Omni Video Publisher

> **One video. One copy (or auto-cloned from your channel history). Five platforms. Zero API keys.**
>
> An open-source, brand-agnostic AI Agent Skill (**OpenAI Codex / Claude Code / Antigravity / Gemini CLI / Cursor**) with **zero-touch fresh-machine auto-bootstrap** (`scripts/bootstrap.py`). Prepares assets, auto-crops covers (`3:4`, `4:3`, `16:9`), and publishes videos across **Xiaohongshu (小红书)**, **Bilibili (B站)**, **Douyin (抖音)**, **X (Twitter)**, and **YouTube / YouTube Shorts** directly through your already-logged-in Chrome browser via `chrome-devtools` MCP (`--autoConnect`).

---

## Why `omni-video-publisher`?

Publishing a single video across 5 creator studios normally wastes 25–40 minutes of repetitive browser work and trips subtle platform traps:

- **Xiaohongshu** silently truncates titles over 20 chars, downgrades non-clickable plain `#tags`, and penalizes raw `https://` links.
- **Douyin** has hidden duplicate file inputs inside its `上传封面` modal that leave you with a black default frame if you target the wrong input or click `发布` too early.
- **Bilibili** appends your title onto the filename if filled naively, injects bogus AI tags (`REACTION`, `影视剪辑`, `记录`), and requires `4:3` or `16:9` covers.
- **X (Twitter)** counts CJK characters as 2 weighted units against its 280-char cap (standard accounts) and needs clean thread splitting for longer copy.
- **YouTube Studio** branches between **Shorts** and standard **16:9** uploads, requires an explicit Made-for-Kids selection, and returns a shareable `youtu.be/<id>` URL on publish.

`omni-video-publisher` encodes all 5 platforms' rules into a deterministic Python preflight & auto-crop adapter (`scripts/prepare_package.py`), a fresh-machine environment bootstrapper (`scripts/bootstrap.py`), and battle-tested live DOM playbooks (`references/dom-playbook-5platforms.md`).

---

## 5-Platform Capability Matrix

| Platform | Auto Upload | Auto Title/Copy Adapt | URL Policy | Cover Handling | Extra Automation |
|---|---|---|---|---|---|
| **小红书 (Xiaohongshu)** | `_Share.mp4` (CRF 22 HD fast-path) | Strict `≤20` char title + ProseMirror body | Auto-strips `https://` | `3:4` custom cover + HD & cover QA check | Clickable `[话题]` chips, Collection, `原创声明`, History Style Clone |
| **B站 (Bilibili)** | Master `.mp4` | Native value-setter (`≤80` chars) + `.ql-editor` | Preserves clean URLs | `4:3` or `16:9` custom cover | Partition picker, AI spam-tag scrubber, Zero-CAPTCHA edit swap, History Style Clone |
| **抖音 (Douyin)** | Master `.mp4` | `≤30` char title + DraftJS `#tag ` chips | Auto-strips `https://` | `3:4` vertical cover (exact modal input + post-publish visual audit) | Official campaign / collection selection, History Style Clone |
| **X (Twitter)** | Master / ≤512 MB MP4 | Weighted 280-char (CJK=2, URL=23) + auto-Thread | Preserves URLs (`t.co`) | Native video player preview | Multi-tweet Thread composer for long copy |
| **YouTube / Shorts** | Master `.mp4` (auto Shorts detection) | `≤100` char title + `≤5000` char description | Preserves full URLs & chapters | `16:9` custom thumbnail (long-form) | Audience (Not Made for Kids), Tags, Public/Unlisted/Private/Schedule, captures `youtu.be` URL |

---

## Architecture

```mermaid
flowchart LR
    S0["Stage 0 · scripts/bootstrap.py\nAuto-Install MCP + FFmpeg\nWrite Codex TOML / JSON"] --> A
    A["Input Bundle\nvideo.mp4 + copy.md\n(or Account History Style Clone)"] --> B["scripts/prepare_package.py\nffprobe/ffmpeg Preflight\nProxy + 16:9/4:3/3:4 Auto-Crop"]
    B --> C["publish_plan.json\nValidated 5-Platform Manifest"]
    C --> D["AI Agent\nCodex / Claude / Antigravity / Gemini"]
    D -->|chrome-devtools MCP --autoConnect| E["Your Logged-In Chrome\nZero API Keys · Zero Re-Login"]
    E --> P1["小红书"]
    E --> P2["抖音"]
    E --> P3["B站"]
    E --> P4["X / Twitter"]
    E --> P5["YouTube"]
```

---

## Quick Start (Zero-Setup Fresh Machine — Including OpenAI Codex!)

### 1. Clone the Skill Into Your Agent's Skills Folder

**For OpenAI Codex (global — works across all projects):**
```bash
git clone https://github.com/AndyShan11/omni-video-publisher.git ~/.codex/skills/omni-video-publisher
```

**For Antigravity / Claude Code / Gemini CLI / Project-Local Codex:**
```bash
git clone https://github.com/AndyShan11/omni-video-publisher.git .agents/skills/omni-video-publisher
```

### 2. Zero-Touch Auto-Bootstrap (Or Let Codex Run It Automatically!)

On a brand-new machine, simply tell Codex/Claude/Antigravity to publish your video — **Stage 0 of `SKILL.md` automatically detects missing `chrome-devtools` MCP / `ffmpeg` and runs `scripts/bootstrap.py` for you**. Or run it directly yourself in one line:

```bash
python scripts/bootstrap.py --apply --client auto --install-mcp --install-ffmpeg
```

- Automatically writes `[mcp_servers.chrome-devtools]` (`tool_timeout_sec = 180`) into `~/.codex/config.toml` for **Codex** (or JSON configs for **Claude Code / Antigravity / Gemini CLI / Cursor**), backs up existing configs (`*.bak`), installs a pure-ASCII local `chrome-devtools-mcp` (zero Windows `npx` `ENOENT` bugs), and installs bundled `ffmpeg` (`imageio-ffmpeg`) if missing.
- Then do the **only 2 one-time clicks Chrome requires**:
  1. Open `chrome://inspect/#remote-debugging` in Chrome (v144+), toggle remote debugging **ON**, click **Allow**, and log into the creator studios you want to use.
  2. Restart Codex / reload MCP once so the newly registered `chrome-devtools` tools load.

*(Full manual TOML/JSON recipes & Chrome `<144` fallback are in [`references/mcp-setup.md`](references/mcp-setup.md).)*

### 3. Prompt Your Agent (With or Without `copy.md`!)

> "Use `omni-video-publisher` to validate `./my-video/demo.mp4` and `./my-video/copy.md`, auto-generate any missing covers, and publish to 小红书, 抖音, B站, X, and YouTube."

Or without writing a copy file first:

> "Use `omni-video-publisher` to read my recent posts on 抖音/小红书/B站, generate a matching title and caption for `./my-video/demo.mp4`, auto-crop covers, and publish."

---

## Repository Structure

```text
omni-video-publisher/
├── SKILL.md                           # Universal 5-stage Skill spec (Stage 0 auto-bootstrap + style clone)
├── AGENTS.md / CLAUDE.md / GEMINI.md  # Cross-agent entry points (Codex / Claude / Antigravity / Gemini)
├── README.md                          # Documentation, architecture & Codex quickstart
├── LICENSE                            # MIT License
├── references/
│   ├── mcp-setup.md                   # Codex TOML, Claude/Antigravity/Gemini MCP setup & proxy routing
│   ├── platform-specs.md              # Complete 5-platform technical & copy specification
│   └── dom-playbook-5platforms.md     # History style readers + live DOM recipes for all 5 platforms
├── scripts/
│   ├── bootstrap.py                   # Zero-dependency environment doctor & multi-agent MCP auto-installer
│   └── prepare_package.py             # Universal ffprobe/ffmpeg validator, cover auto-crop & proxy CLI
├── examples/
│   └── sample-bundle/copy.md          # Universal copy template with per-platform overrides
└── promo/                             # 56s 1080p60 Apple-style commercial video + covers + 5-platform copy
```

---

## Showcase Promo Film

Included under [`promo/`](promo/) is the 56-second `1920×1080 @ 60fps` Apple-style product launch film (`omni-video-publisher_AppleFilm_1080p60.mp4` + lightweight `_Share.mp4`) featuring real creator studio automation captures, Auto-Crop & Style-Clone architecture visualizations, matching `16:9` / `4:3` / `3:4` covers, and validated 5-platform launch copy (`promo/发布文案_5平台.md`), with an original synthesized soundtrack.

## License

MIT License — see [`LICENSE`](LICENSE). Made by [@AndyShan11](https://github.com/AndyShan11).
