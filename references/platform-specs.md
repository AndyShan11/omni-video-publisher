# 5-Platform Video, Cover & Copy Specification Matrix

Reference rules enforced automatically by `scripts/prepare_package.py` and the agent workflow.

---

## 1. Video Container & Encoding Matrix

| Platform | Recommended Container / Codec | Max Duration | Max File Size | Aspect Ratio Support | Fast-Path Tip |
|---|---|---|---|---|---|
| **小红书 (Xiaohongshu)** | MP4 · H.264 High · yuv420p · AAC 48kHz | 15 min (web) | 20 GB (practical sweet spot ≤ 150 MB) | `9:16` vertical, `3:4`, `16:9` | Upload CRF 22 `_Share.mp4` (~30–55 MB): 2× faster & still passes `检测为高清视频` |
| **B站 (Bilibili)** | MP4 · H.264 / H.265 · bt709 · AAC | 10 hours | 8–16 GB | `16:9` landscape & `9:16` vertical (Story Mode) | Upload full-quality Master MP4 (CRF 17–19) |
| **抖音 (Douyin)** | MP4 · H.264 High · bt709 · AAC | 15 min (web) | 4–16 GB | `9:16` vertical preferred; `16:9` supported | Upload full-quality Master MP4; 60fps supported |
| **X (Twitter)** | MP4 · H.264 (`avc1`) · yuv420p · AAC-LC · `faststart` | **140 s** (Standard) / up to 2–3 hrs (X Premium) | **512 MB** (Standard) / 8 GB (Premium) | `9:16`, `1:1`, `16:9` (max 1920×1200 or 1200×1900; 1080×1920 works natively) | Must use `yuv420p` + `movflags +faststart`; standard accounts MUST stay ≤140s |
| **YouTube / Shorts** | MP4 · H.264 High · bt709 · AAC 192–256k | **Shorts: ≤ 180 s** (vertical/square); Standard: up to 12 hrs (verified) | 256 GB | **Shorts**: `height ≥ width` (`9:16` / `1:1`); **Long**: `16:9` | YouTube auto-classifies vertical/square videos `≤ 180s` as Shorts |

---

## 2. Cover / Thumbnail Specifications

| Platform | Primary Cover Ratio | Target Resolution | File Spec | Notes |
|---|---|---|---|---|
| **小红书** | **`3:4` vertical** | `1080 × 1440` | JPG/PNG ≤ 20 MB | Upload via `.cover-edit-entry`; wait for `封面效果评估通过` |
| **B站** | **`4:3`** (classic feed) or **`16:9`** | `1440 × 1080` (`4:3`) or `1920 × 1080` (`16:9`) | JPG/PNG ≤ 5 MB | `4:3` gives higher visual real estate on mobile/feed cards for vertical videos |
| **抖音** | **`3:4` vertical** | `1080 × 1440` | JPG/PNG ≤ 10 MB | Must upload inside `竖封面3:4 → 上传封面`; visually audit after publish! |
| **X (Twitter)** | Optional (auto video frame) | Native video frame | N/A | Standard web composer uses the video's opening frame; make frame `0.0s–0.3s` visually punchy! |
| **YouTube** | **`16:9` landscape** (Standard) | `1280 × 720` or `1920 × 1080` | JPG/PNG **≤ 2 MB** | Custom web thumbnails apply to non-Shorts (and verified accounts); Shorts pick a video frame on mobile |

---

## 3. Title, Caption, Hashtag & URL Rules

### 小红书 (Xiaohongshu)
- **Title**: Strictly **`≤ 20` characters** (hard platform cap — longer titles get truncated or blocked).
- **Body**: Up to `1,000` characters. Keep crisp spacing and line breaks.
- **Hashtags**: Convert `4–6` keywords into **clickable `[话题]` chips** using the `#keyword` autocomplete popup (plain text `#tags` have far weaker distribution).
- **URLs**: **Strip all raw `https://...` URLs** to prevent traffic suppression / shadowbanning. Replace attributions with clean text (e.g., `BGM: Signal to Noise — Scott Buckley (CC BY 4.0)`).
- **Originality**: Enable `原创声明` for original creations (verify switch target strictly so `PK封面` is never toggled).

### B站 (Bilibili)
- **Title**: Strictly **`≤ 80` characters**.
- **Description (`简介`)**: Up to `2,000` characters. Clean single-spaced `<p>` lines (avoid triple blank lines).
- **Tags**: Maximum **`10` tags** (each ≤ 20 chars). Always delete irrelevant auto-generated AI tags before adding real domain tags.
- **URLs**: Clean GitHub / documentation / CC-BY URLs are allowed in `简介`.
- **Partition (`分区`)**: Always pick the exact primary partition (e.g., `知识`, `科技`, `数码`, `生活`, `游戏`).

### 抖音 (Douyin)
- **Title**: Strictly **`≤ 30` characters**.
- **Description**: Up to `1,000` characters.
- **Hashtags**: Type `#tag ` with a **trailing space** inside DraftJS so each tag locks into a highlighted topic chip (recommended `4–5` tags).
- **URLs**: **Strip all raw `https://...` URLs** to avoid off-platform traffic penalties.

### X (Twitter)
- **Character Limit**:
  - **Standard account**: **`280` weighted characters** per post.
    - ASCII letters/digits/spaces = `1` weight.
    - CJK characters (`\u4e00-\u9fff`, fullwidth punctuation) & most emoji = **`2` weight**!
    - Any `http://` or `https://` URL = fixed **`23` weight** (wrapped via `t.co`) regardless of actual URL length.
  - **X Premium account**: Up to `25,000` characters (enable `--x-premium` in `prepare_package.py` to disable auto-threading).
- **Long Copy Handling**: When weighted length > 280 on standard accounts, `prepare_package.py` keeps the hook + top 2–3 hashtags + primary URL in Post 1 (attached to the video), and splits remaining details cleanly into `x_thread_replies` (`2/N`, `3/N`) posted via `[data-testid="addButton"]`.
- **Hashtags**: Keep clean (`1–3` focused tags perform best on X; avoid hashtag stuffing).
- **URLs**: Fully supported and encouraged (GitHub repo links, docs, demos).

### YouTube / YouTube Shorts
- **Title**: Strictly **`≤ 100` characters** (no `<` or `>` characters, which YouTube rejects).
- **Description**: Up to `5,000` characters. Full URLs, GitHub links, timestamps (`0:00 ...`), CC-BY music credits, and `3–5` hashtags are supported.
- **Shorts Detection**: If `duration ≤ 180s` and `height ≥ width` (vertical `9:16` or `1:1`), YouTube classifies the upload as a **Short**; adding `#Shorts` in description ensures clean Shorts shelf indexing.
- **Audience (Mandatory)**: YouTube Studio blocks `Next`/`Publish` unless either *"Yes, it's made for kids"* or *"No, it's not made for kids"* is explicitly selected (default: `NOT_MFK`).
- **Tags**: Comma-separated metadata tags up to `500` total characters (under *Show more*).
- **Thumbnail Size Limit**: Strictly **`≤ 2 MB`** (`prepare_package.py` automatically compresses `cover-16x9.jpg` under 1.8 MB if needed).
