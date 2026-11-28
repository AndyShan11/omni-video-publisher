---
name: omni-video-publisher
description: Universal open-source multi-platform video publisher Skill. Given any local video file and a caption/copy file (Markdown, text, or JSON), autonomously adapts metadata, validates or auto-generates platform covers (3:4, 4:3, 16:9) and mobile proxies, and publishes directly through the user's already-logged-in Chrome browser via chrome-devtools MCP (--autoConnect, zero API keys) to Xiaohongshu (小红书), Bilibili (B站), Douyin (抖音), X (Twitter), and YouTube / YouTube Shorts. Use whenever the user asks to upload or cross-post a video with copy to any subset or all of these five platforms.
---

# Omni Video Publisher (`小红书 / B站 / 抖音 / X / YouTube`)

A universal, brand-agnostic, zero-API-key video publishing Skill for AI coding & browser agents (**Antigravity, Gemini CLI, Claude Code, Codex**).

Provide **one video** + **one copy file** (or inline text), and the agent prepares platform-native assets and autonomously publishes across **all 5 major video platforms** using your already-logged-in Google Chrome via **`chrome-devtools` MCP (`--autoConnect`)**:

| Platform | Creator Studio URL | Video Strategy | Cover Aspect | URL Policy |
|---|---|---|---|---|
| **小红书 (Xiaohongshu)** | `https://creator.xiaohongshu.com/publish/publish` | CRF 22 `_Share.mp4` (passes `高清视频`, 2× faster) | `3:4` | Strip raw `https://` |
| **B站 (Bilibili)** | `https://member.bilibili.com/platform/upload/video/frame` | Master `.mp4` | `4:3` or `16:9` | Keep clean links |
| **抖音 (Douyin)** | `https://creator.douyin.com/creator-micro/content/upload` | Master `.mp4` | `3:4` vertical | Strip raw `https://` |
| **X (Twitter)** | `https://x.com/compose/post` | Master / ≤512 MB MP4 (H.264/AAC) | Optional video thumb | Keep links (23-char t.co) |
| **YouTube / Shorts** | `https://studio.youtube.com` | Master `.mp4` (auto-detects Shorts if `≤180s` & vertical/square) | `16:9` (Long) / frame (Shorts) | Keep full links & chapters |

## Reference Map (Load Only What You Need)

- **Browser / MCP connection, upload path errors, proxy speed, or deadlock recovery**: read [`references/mcp-setup.md`](references/mcp-setup.md).
- **Exact character caps, bitrate/duration limits, Shorts detection, cover geometry, and URL rules**: read [`references/platform-specs.md`](references/platform-specs.md).
- **Live DOM selectors, JS injection helpers, cover upload modals, and submit flows for all 5 platforms**: read [`references/dom-playbook-5platforms.md`](references/dom-playbook-5platforms.md).

---

## Non-Negotiable Safety & Reliability Rules

1. **Always Run `scripts/prepare_package.py` First**:
   - Never eyeball title lengths, aspect ratios, codec compatibility, or link policies. Run the CLI adapter to inspect the video (`ffprobe`/`ffmpeg`), enforce every platform limit, optionally build missing covers (`3:4`, `4:3`, `16:9`) and a `_Share.mp4` proxy, and emit a deterministic `publish_plan.json`.
2. **Pattern Mirroring & Anti-Duplicate Check**:
   - Before uploading on any platform, check the currently logged-in account badge and recent uploads (`content/manage`, `new/note-manager`, `upload-manager/article`, `x.com/<handle>`, `studio.youtube.com` Content tab) so you never accidentally publish to the wrong account or double-post an identical title.
3. **Single-Slot `upload_file` Serialization**:
   - Chrome's OS file chooser handles only **one file upload at a time**. Never call `upload_file` concurrently across two tabs in the same turn. You *may* interleave one `upload_file` on Tab A with `evaluate_script` or `take_snapshot` on Tab B.
4. **Screenshot Isolation**:
   - Always `select_page` to the target tab before calling `take_screenshot`, and never pair `take_screenshot` with an active `upload_file` in the same turn (prevents compositor hangs).
5. **Never `close_page` on Dirty Upload Forms**:
   - Closing a creator tab with unsaved changes or an active upload triggers Chrome's native `beforeunload` dialog and deadlocks `chrome-devtools-mcp`'s global mutex. If a tab is stuck, open a fresh tab with `new_page` and leave the old tab alone.
6. **Never Bypass CAPTCHAs or 2FA**:
   - If any platform displays a CAPTCHA, human-verification challenge, or login wall, stop on that platform, report it clearly to the user, and proceed with the remaining platforms. Never attempt to solve or click through anti-bot checks.
7. **Mandatory Cover Visual Audit**:
   - Custom covers (especially on Douyin and YouTube) must be visually confirmed via `take_screenshot` inside the preview modal *before* clicking Publish and again on the content management page *after* publishing.
8. **Respect Draft vs. Immediate Publish Intent**:
   - If the user asks to "save as draft / schedule / upload without publishing" (or specifies `--visibility unlisted/private/draft`), stop at the draft/unlisted state instead of publishing publicly.

---

## Universal 4-Stage Publishing Workflow

### Stage 1 — Prepare & Validate Asset Package

Run the bundled universal adapter against any local video + copy file:

```bash
python scripts/prepare_package.py \
  --video "/path/to/video.mp4" \
  --copy "/path/to/copy.md" \
  --platforms "xhs,bilibili,douyin,x,youtube" \
  --auto-proxy \
  --auto-covers \
  --out "/path/to/publish_plan.json"
```

Key flags:
- `--copy`: Accepts structured Markdown (with global defaults + optional `## 小红书` / `## B站` / `## 抖音` / `## X` / `## YouTube` sections), plain text, or JSON. See [`examples/sample-bundle/copy.md`](examples/sample-bundle/copy.md).
- `--cover-3x4`, `--cover-4x3`, `--cover-16x9`: Pass custom covers explicitly; with `--auto-covers`, any missing ratio is cleanly extracted from the video's sharpest high-contrast keyframe (or smart-cropped from an existing cover) via `ffmpeg`.
- `--auto-proxy`: Generates a high-efficiency CRF 22 `_Share.mp4` (bt709, yuv420p, faststart) when the master exceeds 55 MB, speeding up Xiaohongshu & X uploads by ~2× while preserving HD status.
- `--visibility`: `public` (default), `unlisted`, `private`, or `draft`.
- `--schedule`: Optional ISO-8601 timestamp (`2026-12-01T18:00:00+08:00`) for scheduled publishing.

Inspect `publish_plan.json` and confirm `status == "ready"` with zero blocking errors.

### Stage 2 — Attach to Logged-In External Chrome

1. Call `list_pages` via `chrome-devtools` MCP.
   - If unreachable, verify external Chrome has `chrome://inspect/#remote-debugging` enabled and `mcp_config.json` uses `--autoConnect` with pure UTF-8 ASCII `--workspace` roots (see `references/mcp-setup.md`).
2. Open or select one clean creator tab per requested target platform:
   - Xiaohongshu: `https://creator.xiaohongshu.com/publish/publish`
   - Bilibili: `https://member.bilibili.com/platform/upload/video/frame`
   - Douyin: `https://creator.douyin.com/creator-micro/content/upload`
   - X (Twitter): `https://x.com/compose/post`
   - YouTube Studio: `https://studio.youtube.com`
3. Verify each tab is logged in (no login wall) and record the active account handle/name.

### Stage 3 — Execute Platform-Native Uploads

Follow the exact DOM & JS playbooks in [`references/dom-playbook-5platforms.md`](references/dom-playbook-5platforms.md). Process uploads cleanly with **at most one `upload_file` per turn**:

1. **小红书 (Xiaohongshu)**:
   - `upload_file` `_Share.mp4` (or master if ≤55 MB) → wait for `检测为高清视频`.
   - Fill Title (`≤20` chars) → focus `.tiptap.ProseMirror` & insert URL-free body → trigger clickable `[话题]` chips via `#keyword` + `#creator-editor-topic-container .item`.
   - Optionally select Collection (`选择合集`) and toggle `原创声明` via strict smallest-ancestor `.d-switch-simulator` (never toggle `PK封面`).
   - Upload `cover-3x4.jpg` via `.cover-edit-entry` → `完成` → wait for `封面效果评估通过` → click `发布` (or `暂存离开` for draft).
2. **B站 (Bilibili)**:
   - `upload_file` master `.mp4` onto `"上传视频"` (never hidden bottom `选择文件`).
   - Overwrite Title (`≤80` chars) via native `HTMLInputElement.prototype.value` setter (never raw `fill`, which appends to the filename).
   - Set `.ql-editor` `<p>` lines → set partition via `.select-controller` (`知识` / `科技` / user choice) → scrub bogus AI auto-tags (`REACTION`, `影视剪辑`, `记录`, etc.) → add topic/tags (cap 10).
   - Upload `cover-4x3.jpg` (or `cover-16x9.jpg` for landscape) via `添加封面` → `上传封面` → expose image file input → `upload_file` → `完成`.
   - Scroll & click `立即投稿` (or `存草稿`) → confirm `稿件投递成功`.
3. **抖音 (Douyin)**:
   - `upload_file` master `.mp4` onto `选择文件`.
   - Fill Title (`≤30` chars) → click DraftJS description editor & `type_text` URL-free body + `#tag1 #tag2 ` (trailing spaces convert tags to clickable chips) → optionally pick official campaign/collection.
   - Open `选择封面` (`竖封面3:4`) → `上传封面` → expose ONLY the `input[type="file"].semi-upload-hidden-input` inside `点击上传文件或拖拽文件到这里` → `upload_file` `cover-3x4.jpg` → screenshot modal preview → click `完成` → wait until modal closes + `1.8s` → click `发布` (or `存草稿`).
4. **X / Twitter**:
   - Open `https://x.com/compose/post` → confirm `[data-testid="tweetTextarea_0"]` is visible.
   - `upload_file` MP4 (≤512 MB, H.264/AAC; standard accounts ≤140s, X Premium longer) onto `input[data-testid="fileInput"]` → wait until upload progress reaches `100%` / video preview renders (`[data-testid="videoPlayer"]` or progress bar completes).
   - Insert adapted post text (respecting `280`-weighted-char standard cap where CJK counts as 2 and any URL counts as 23, or full text if X Premium is detected) into `[data-testid="tweetTextarea_0"]`.
   - If the copy overflows 280 chars and `x_thread_replies` is non-empty, click `[data-testid="addButton"]` (`Add post`) and fill each reply tweet sequentially.
   - Click `[data-testid="tweetButton"]` (`Post`) — or stop at draft if requested — and verify the toast `"Your post was sent"` / profile feed visibility.
5. **YouTube / YouTube Shorts**:
   - Open `https://studio.youtube.com` → click **Create** (`#create-icon` / `ytcp-button` with text `Create` / `创建`) → click **Upload videos** (`上传视频`).
   - `upload_file` master `.mp4` onto `input[type="file"][name="Filedata"]` inside `ytcp-uploads-file-picker`.
   - Wait for the Details dialog (`ytcp-uploads-dialog`) to appear:
     - **Title** (`≤100` chars): clear & set `#title-textarea #textbox` (first `ytcp-social-suggestion-input`).
     - **Description** (`≤5000` chars): set `#description-textarea #textbox` (links, timestamps, hashtags, and `#Shorts` tag if vertical ≤180s).
     - **Thumbnail** (for standard landscape / non-Shorts videos): `upload_file` `cover-16x9.jpg` onto `input#file-loader` inside `ytcp-video-thumbnail-editor`. (Note: YouTube Studio web restricts custom uploaded thumbnails on Shorts; skip cleanly if `#file-loader` is disabled/hidden for Shorts.)
     - **Audience (Mandatory)**: select `No, it's not made for kids` (`tp-yt-paper-radio-button[name="VIDEO_MADE_FOR_KIDS_NOT_MFK"]`) unless explicitly marked for kids.
     - **Tags (Optional)**: click `Show more` (`#toggle-button`) → enter comma-separated tags in `input[aria-label="Tags"]` (≤500 chars total).
   - Click `#next-button` through **Video elements** → **Checks** (wait until copyright/SD checks finish or proceed if non-blocking) → **Visibility**.
   - Select `PUBLIC` / `UNLISTED` / `PRIVATE` (or Schedule date/time) → click `#done-button` (`Publish` / `Save`) → capture the resulting `https://youtu.be/<VIDEO_ID>` or `https://youtube.com/shorts/<VIDEO_ID>` URL from the confirmation modal!

### Stage 4 — Post-Publish Visual Verification & Final Report

1. Visit each platform's management/profile tab one at a time, `select_page`, and take a verification `take_screenshot` to confirm:
   - Video published / under review (zero failed uploads),
   - Custom covers rendered (no black frame on Douyin/XHS/Bilibili/YouTube),
   - Correct account and clean formatting.
2. Output a concise Markdown summary table:

| Platform | Account | Title | Mode / Visibility | Cover | URL / ID / Status |
|---|---|---|---|---|---|
| 小红书 | ... | ... | Published | 3:4 Verified | Live / Reviewing |
| B站 | ... | ... | Published | 4:3 Verified | `BV...` |
| 抖音 | ... | ... | Published | 3:4 Verified | Live / Reviewing |
| X | `@...` | ... | Published (+Thread) | Video Frame | `https://x.com/...` |
| YouTube | ... | ... | Public (Shorts) | Auto / 16:9 | `https://youtu.be/...` |
