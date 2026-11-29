#!/usr/bin/env python3
"""
Omni Video Publisher — Universal 5-Platform Preflight Validator & Asset Adapter
Platforms: xhs (小红书), bilibili (B站), douyin (抖音), x (Twitter/X), youtube (YouTube/Shorts)

Zero mandatory third-party Python dependencies (pure stdlib; auto-discovers ffmpeg/ffprobe
from PATH or imageio_ffmpeg if installed).
"""
from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import unicodedata
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

ALL_PLATFORMS = ("xhs", "bilibili", "douyin", "x", "youtube")
PLATFORM_ALIASES = {
    "xhs": "xhs", "xiaohongshu": "xhs", "小红书": "xhs", "red": "xhs",
    "bilibili": "bilibili", "bili": "bilibili", "b站": "bilibili", "B站": "bilibili",
    "douyin": "douyin", "dy": "douyin", "抖音": "douyin",
    "x": "x", "twitter": "x", "推特": "x",
    "youtube": "youtube", "yt": "youtube", "油管": "youtube", "shorts": "youtube",
}
URL_RE = re.compile(r"https?://[^\s<>\"'\)\]]+", re.IGNORECASE)
BARE_DOMAIN_RE = re.compile(r"\b(?:www\.)?[a-z0-9-]+(?:\.[a-z0-9-]+)+/\S*", re.IGNORECASE)
X_URL_WEIGHT = 23
X_STANDARD_LIMIT = 280


def find_ffmpeg() -> str | None:
    exe = shutil.which("ffmpeg")
    if exe:
        return exe
    try:
        import imageio_ffmpeg  # type: ignore
        return imageio_ffmpeg.get_ffmpeg_exe()
    except Exception:
        return None


def find_ffprobe() -> str | None:
    return shutil.which("ffprobe")


@dataclass
class VideoInfo:
    path: str
    size_bytes: int
    width: int = 0
    height: int = 0
    fps: float = 0.0
    duration_sec: float = 0.0
    video_codec: str = ""
    pix_fmt: str = ""
    audio_codec: str = ""
    probe_method: str = "none"

    @property
    def size_mb(self) -> float:
        return round(self.size_bytes / (1024 * 1024), 2)

    @property
    def orientation(self) -> str:
        if self.width <= 0 or self.height <= 0:
            return "unknown"
        if self.height > self.width:
            return "vertical"
        if self.width > self.height:
            return "landscape"
        return "square"

    @property
    def is_youtube_shorts(self) -> bool:
        return self.duration_sec > 0 and self.duration_sec <= 180.0 and self.height >= self.width and self.height > 0


def probe_video(video_path: Path) -> VideoInfo:
    info = VideoInfo(path=str(video_path.resolve()), size_bytes=video_path.stat().st_size)
    ffprobe = find_ffprobe()
    if ffprobe:
        try:
            proc = subprocess.run(
                [ffprobe, "-v", "error", "-print_format", "json", "-show_format", "-show_streams", str(video_path)],
                capture_output=True, text=True, encoding="utf-8", errors="replace", check=True,
            )
            data = json.loads(proc.stdout)
            info.duration_sec = round(float(data.get("format", {}).get("duration", 0.0) or 0.0), 3)
            for st in data.get("streams", []):
                if st.get("codec_type") == "video" and not info.video_codec:
                    info.video_codec = str(st.get("codec_name", ""))
                    info.width = int(st.get("width", 0) or 0)
                    info.height = int(st.get("height", 0) or 0)
                    info.pix_fmt = str(st.get("pix_fmt", ""))
                    r_fps = str(st.get("r_frame_rate", "0/1"))
                    if "/" in r_fps:
                        num, den = r_fps.split("/", 1)
                        info.fps = round(float(num) / max(1.0, float(den)), 2)
                elif st.get("codec_type") == "audio" and not info.audio_codec:
                    info.audio_codec = str(st.get("codec_name", ""))
            info.probe_method = "ffprobe"
            return info
        except Exception:
            pass

    ffmpeg = find_ffmpeg()
    if ffmpeg:
        proc = subprocess.run(
            [ffmpeg, "-hide_banner", "-i", str(video_path)],
            capture_output=True, text=True, encoding="utf-8", errors="replace",
        )
        text = proc.stderr or ""
        m_dur = re.search(r"Duration:\s*(\d+):(\d+):(\d+(?:\.\d+)?)", text)
        if m_dur:
            info.duration_sec = round(
                int(m_dur.group(1)) * 3600 + int(m_dur.group(2)) * 60 + float(m_dur.group(3)), 3
            )
        m_v = re.search(r"Stream #\d+:\d+.*Video:\s*([a-zA-Z0-9_]+).*?,\s*([a-z0-9_]+)(?:\([^)]*\))?,\s*(\d+)x(\d+)", text)
        if m_v:
            info.video_codec = m_v.group(1)
            info.pix_fmt = m_v.group(2)
            info.width = int(m_v.group(3))
            info.height = int(m_v.group(4))
        m_fps = re.search(r"(\d+(?:\.\d+)?)\s*fps", text)
        if m_fps:
            info.fps = round(float(m_fps.group(1)), 2)
        m_a = re.search(r"Stream #\d+:\d+.*Audio:\s*([a-zA-Z0-9_]+)", text)
        if m_a:
            info.audio_codec = m_a.group(1)
        info.probe_method = "ffmpeg"
    return info


def x_weighted_length(text: str) -> int:
    """Computes X/Twitter official weighted character length (URLs=23, CJK/wide/emoji=2, ASCII=1)."""
    total = 0
    pos = 0
    for m in URL_RE.finditer(text):
        total += _weighted_plain(text[pos:m.start()])
        total += X_URL_WEIGHT
        pos = m.end()
    total += _weighted_plain(text[pos:])
    return total


def _weighted_plain(seg: str) -> int:
    w = 0
    for ch in seg:
        code = ord(ch)
        if code <= 0x10FF or (0x2000 <= code <= 0x200D) or (0x2010 <= code <= 0x201F) or (0x2032 <= code <= 0x2037):
            w += 1
        elif unicodedata.east_asian_width(ch) in ("W", "F") or code >= 0x1F000:
            w += 2
        else:
            w += 1
    return w


def strip_urls(text: str) -> str:
    """Strips raw https:// URLs cleanly for Douyin & Xiaohongshu anti-shadowban compliance."""
    lines = []
    for raw_line in text.splitlines():
        cleaned = URL_RE.sub("", raw_line)
        cleaned = BARE_DOMAIN_RE.sub("", cleaned)
        cleaned = re.sub(r"\(\s*\)", "", cleaned)
        cleaned = re.sub(r"(?:Repo|GitHub|Link|链接|地址)\s*[:：]\s*$", "", cleaned, flags=re.IGNORECASE)
        cleaned = re.sub(r"[ \t]{2,}", " ", cleaned).strip()
        if cleaned or (raw_line.strip() == "" and lines and lines[-1] != ""):
            lines.append(cleaned)
    while lines and lines[-1] == "":
        lines.pop()
    return "\n".join(lines)


def clean_tags(raw: str | list[str]) -> list[str]:
    if isinstance(raw, list):
        items = raw
    else:
        items = re.split(r"[,，;；\n]+|\s+#", str(raw))
    out: list[str] = []
    seen = set()
    for it in items:
        t = it.strip().lstrip("#").strip()
        if t and t.lower() not in seen:
            seen.add(t.lower())
            out.append(t)
    return out


def clamp_title(title: str, max_len: int) -> tuple[str, bool]:
    t = re.sub(r"\s+", " ", title).strip()
    t = t.replace("<", " ").replace(">", " ")
    if len(t) <= max_len:
        return t, False
    return t[: max(1, max_len - 1)].rstrip() + "…", True


def split_x_thread(text: str, max_weight: int = X_STANDARD_LIMIT) -> list[str]:
    """Splits long copy into X/Twitter thread tweets respecting weighted length."""
    text = text.strip()
    if x_weighted_length(text) <= max_weight:
        return [text]
    paragraphs = [p.strip() for p in re.split(r"\n{2,}", text) if p.strip()]
    chunks: list[str] = []
    cur = ""
    reserve = 8  # room for " (1/N)"
    limit = max_weight - reserve
    for para in paragraphs:
        candidate = f"{cur}\n\n{para}".strip() if cur else para
        if x_weighted_length(candidate) <= limit:
            cur = candidate
        else:
            if cur:
                chunks.append(cur)
                cur = ""
            if x_weighted_length(para) <= limit:
                cur = para
            else:
                # Split by sentence or line
                parts = re.split(r"(?<=[。！？.!?])\s*|\n", para)
                buf = ""
                for part in parts:
                    part = part.strip()
                    if not part:
                        continue
                    cand2 = f"{buf} {part}".strip() if buf else part
                    if x_weighted_length(cand2) <= limit:
                        buf = cand2
                    else:
                        if buf:
                            chunks.append(buf)
                        # Hard-truncate ultra-long single sentence safely
                        if x_weighted_length(part) > limit:
                            acc = ""
                            for ch in part:
                                if x_weighted_length(acc + ch + "…") > limit:
                                    break
                                acc += ch
                            buf = acc.rstrip() + "…"
                        else:
                            buf = part
                cur = buf
    if cur:
        chunks.append(cur)
    if len(chunks) <= 1:
        return chunks
    total = len(chunks)
    return [f"{c}\n\n{i + 1}/{total}" for i, c in enumerate(chunks)]


def parse_copy_file(copy_path: Path | None, cli_title: str = "", cli_body: str = "", cli_tags: str = "") -> dict[str, Any]:
    """Parses structured Markdown (YAML-like frontmatter + ## Platform sections), JSON, or plain text."""
    result: dict[str, Any] = {"meta": {}, "global": {"body": ""}, "platforms": {}}
    if copy_path is None:
        result["meta"]["title"] = cli_title
        result["global"]["body"] = cli_body
        result["meta"]["tags"] = clean_tags(cli_tags)
        return result

    raw = copy_path.read_text(encoding="utf-8-sig")
    if copy_path.suffix.lower() == ".json":
        obj = json.loads(raw)
        result["meta"] = {k: v for k, v in obj.items() if k not in ("platforms", "body")}
        result["global"]["body"] = obj.get("body", "")
        result["platforms"] = obj.get("platforms", {})
        return result

    # Parse optional --- frontmatter ---
    body_text = raw
    m_fm = re.match(r"^\s*---\s*\n(.*?)\n---\s*\n?", raw, flags=re.DOTALL)
    if m_fm:
        for line in m_fm.group(1).splitlines():
            if ":" in line:
                k, v = line.split(":", 1)
                k = k.strip().lower()
                v = v.strip()
                if v.lower() in ("true", "false"):
                    result["meta"][k] = v.lower() == "true"
                elif k == "tags":
                    result["meta"][k] = clean_tags(v)
                else:
                    result["meta"][k] = v
        body_text = raw[m_fm.end():]

    # Split into ## sections
    sections = re.split(r"(?m)^##\s+(.+?)\s*$", body_text)
    if len(sections) == 1:
        # Pure plain text fallback
        lines = [l.rstrip() for l in body_text.strip().splitlines()]
        if lines and not result["meta"].get("title"):
            result["meta"]["title"] = lines[0].lstrip("# ").strip()
            result["global"]["body"] = "\n".join(lines[1:]).strip() or lines[0]
        else:
            result["global"]["body"] = body_text.strip()
    else:
        preamble = sections[0].strip()
        if preamble:
            result["global"]["body"] = preamble
        for i in range(1, len(sections), 2):
            sec_name = sections[i].strip()
            sec_content = sections[i + 1].strip()
            key_low = sec_name.lower()
            if key_low in ("global", "通用", "default", "common"):
                result["global"]["body"] = sec_content
                continue
            plat_key = None
            for alias, canonical in PLATFORM_ALIASES.items():
                if alias.lower() == key_low or alias.lower() in key_low:
                    plat_key = canonical
                    break
            if not plat_key:
                continue
            sec_dict: dict[str, Any] = {}
            in_body = False
            body_lines: list[str] = []
            for ln in sec_content.splitlines():
                if not in_body:
                    m_kv = re.match(r"^(title|tags|partition|collection|campaign|visibility|url|body)\s*[:：]\s*(.*)$", ln.strip(), re.IGNORECASE)
                    if m_kv:
                        fk, fv = m_kv.group(1).lower(), m_kv.group(2).strip()
                        if fk == "body":
                            in_body = True
                            if fv:
                                body_lines.append(fv)
                        elif fk == "tags":
                            sec_dict["tags"] = clean_tags(fv)
                        else:
                            sec_dict[fk] = fv
                        continue
                    if ln.strip() == "" and not body_lines:
                        continue
                    in_body = True
                    body_lines.append(ln)
                else:
                    body_lines.append(ln)
            if body_lines:
                sec_dict["body"] = "\n".join(body_lines).strip()
            result["platforms"][plat_key] = sec_dict

    if cli_title:
        result["meta"]["title"] = cli_title
    if cli_body:
        result["global"]["body"] = cli_body
    if cli_tags:
        result["meta"]["tags"] = clean_tags(cli_tags)
    return result


def generate_share_proxy(ffmpeg: str, src: Path, dst: Path) -> Path:
    subprocess.run(
        [
            ffmpeg, "-y", "-loglevel", "warning", "-i", str(src),
            "-c:v", "libx264", "-preset", "fast", "-crf", "22",
            "-profile:v", "high", "-pix_fmt", "yuv420p",
            "-color_primaries", "bt709", "-color_trc", "bt709", "-colorspace", "bt709",
            "-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-ac", "2",
            "-movflags", "+faststart", str(dst),
        ],
        check=True,
    )
    return dst


def generate_cover(ffmpeg: str, video: Path, duration: float, dst: Path, w: int, h: int, source_img: Path | None = None) -> Path:
    vf = f"scale={w}:{h}:force_original_aspect_ratio=increase,crop={w}:{h}"
    if source_img and source_img.exists():
        cmd = [ffmpeg, "-y", "-loglevel", "warning", "-i", str(source_img), "-vf", vf, "-q:v", "2", str(dst)]
    else:
        ss = round(max(0.5, min(duration * 0.22, max(0.5, duration - 1.0))), 2) if duration > 1.5 else 0.0
        cmd = [ffmpeg, "-y", "-loglevel", "warning", "-ss", str(ss), "-i", str(video), "-frames:v", "1", "-vf", vf, "-q:v", "2", str(dst)]
    subprocess.run(cmd, check=True)
    # Enforce YouTube <= 2MB cap cleanly if target is 16:9
    if dst.stat().st_size > 1_900_000:
        subprocess.run([ffmpeg, "-y", "-loglevel", "warning", "-i", str(dst), "-q:v", "5", str(dst.with_suffix(".tmp.jpg"))], check=True)
        dst.with_suffix(".tmp.jpg").replace(dst)
    return dst


def main() -> int:
    ap = argparse.ArgumentParser(description="Universal 5-Platform Video Publishing Preflight & Adapter")
    ap.add_argument("--video", required=True, help="Path to master video file (.mp4/.mov)")
    ap.add_argument("--copy", help="Path to Markdown/JSON/TXT copy file")
    ap.add_argument("--title", default="", help="Fallback global title")
    ap.add_argument("--body", default="", help="Fallback global body")
    ap.add_argument("--tags", default="", help="Fallback comma-separated tags")
    ap.add_argument("--url", default="", help="Optional global link URL (kept on Bilibili/X/YouTube, auto-stripped on XHS/Douyin)")
    ap.add_argument("--platforms", default=",".join(ALL_PLATFORMS), help="Comma-separated target platforms")
    ap.add_argument("--cover-3x4", dest="cover_3x4", help="Optional 3:4 vertical cover (Douyin/Xiaohongshu)")
    ap.add_argument("--cover-4x3", dest="cover_4x3", help="Optional 4:3 cover (Bilibili)")
    ap.add_argument("--cover-16x9", dest="cover_16x9", help="Optional 16:9 cover (YouTube/Bilibili landscape)")
    ap.add_argument("--auto-proxy", action="store_true", help="Auto-generate CRF 22 _Share.mp4 if master > 55 MB")
    ap.add_argument("--force-proxy", action="store_true", help="Always generate CRF 22 _Share.mp4")
    ap.add_argument("--auto-covers", action="store_true", help="Auto-generate missing 3:4, 4:3, 16:9 covers via ffmpeg")
    ap.add_argument("--x-premium", action="store_true", help="Allow long-form X posts (>280 weighted chars, >140s)")
    ap.add_argument("--visibility", default="public", choices=["public", "unlisted", "private", "draft"])
    ap.add_argument("--schedule", default="", help="Optional ISO-8601 schedule time")
    ap.add_argument("--out", help="Output publish_plan.json path (default: next to video)")
    args = ap.parse_args()

    video_path = Path(args.video).expanduser().resolve()
    if not video_path.is_file():
        print(f"ERROR: Video file not found: {video_path}", file=sys.stderr)
        return 2

    copy_path = Path(args.copy).expanduser().resolve() if args.copy else None
    if copy_path and not copy_path.is_file():
        print(f"ERROR: Copy file not found: {copy_path}", file=sys.stderr)
        return 2

    # Resolve target platforms
    targets: list[str] = []
    for tok in re.split(r"[,，\s]+", args.platforms.strip()):
        if not tok:
            continue
        p = PLATFORM_ALIASES.get(tok.lower()) or PLATFORM_ALIASES.get(tok)
        if not p:
            print(f"ERROR: Unknown platform '{tok}'. Supported: {', '.join(ALL_PLATFORMS)}", file=sys.stderr)
            return 2
        if p not in targets:
            targets.append(p)

    vinfo = probe_video(video_path)
    parsed = parse_copy_file(copy_path, args.title, args.body, args.tags)
    meta = parsed["meta"]
    global_body = parsed["global"].get("body", "").strip()
    global_title = str(meta.get("title") or video_path.stem).strip()
    global_tags = clean_tags(meta.get("tags", []))
    global_url = str(args.url or meta.get("url", "")).strip()
    ffmpeg = find_ffmpeg()

    # Auto-detect sibling covers if not explicitly specified
    base_dir = video_path.parent
    def resolve_cover(explicit: str | None, candidates: tuple[str, ...]) -> Path | None:
        if explicit:
            p = Path(explicit).expanduser().resolve()
            return p if p.is_file() else None
        for name in candidates:
            p = base_dir / name
            if p.is_file():
                return p
        return None

    c_3x4 = resolve_cover(args.cover_3x4, ("cover-3x4.jpg", "cover-3x4.png", "cover_3x4.jpg"))
    c_4x3 = resolve_cover(args.cover_4x3, ("cover-4x3.jpg", "cover-4x3.png", "cover_4x3.jpg"))
    c_16x9 = resolve_cover(args.cover_16x9, ("cover-16x9.jpg", "cover-16x9.png", "cover_16x9.jpg"))

    generated_assets: list[str] = []
    warnings: list[str] = []
    errors: list[str] = []

    if args.auto_covers:
        if not ffmpeg:
            warnings.append("ffmpeg not found; run `python scripts/bootstrap.py --apply --install-ffmpeg` to auto-install bundled ffmpeg.")
        else:
            seed = c_3x4 or c_16x9 or c_4x3
            if any(p in targets for p in ("xhs", "douyin")) and not c_3x4:
                c_3x4 = generate_cover(ffmpeg, video_path, vinfo.duration_sec, base_dir / "cover-3x4.jpg", 1080, 1440, seed)
                generated_assets.append(str(c_3x4))
            if "bilibili" in targets and not c_4x3:
                c_4x3 = generate_cover(ffmpeg, video_path, vinfo.duration_sec, base_dir / "cover-4x3.jpg", 1440, 1080, seed)
                generated_assets.append(str(c_4x3))
            if "youtube" in targets and not c_16x9:
                c_16x9 = generate_cover(ffmpeg, video_path, vinfo.duration_sec, base_dir / "cover-16x9.jpg", 1920, 1080, seed)
                generated_assets.append(str(c_16x9))

    # Resolve or build _Share.mp4 proxy
    share_path = video_path.with_name(video_path.stem + "_Share.mp4")
    if not share_path.is_file() and (args.force_proxy or (args.auto_proxy and vinfo.size_mb > 55.0)):
        if ffmpeg:
            generate_share_proxy(ffmpeg, video_path, share_path)
            generated_assets.append(str(share_path))
        else:
            warnings.append("ffmpeg not found; skipping _Share.mp4 proxy generation.")
    share_available = share_path.is_file()

    # Global video codec checks
    if vinfo.pix_fmt and "yuv420p" not in vinfo.pix_fmt:
        warnings.append(f"Pixel format is '{vinfo.pix_fmt}' (not yuv420p); X and some mobile players require yuv420p.")
    if vinfo.video_codec and vinfo.video_codec.lower() not in ("h264", "hevc", "av1"):
        warnings.append(f"Video codec '{vinfo.video_codec}' may require transcoding to H.264 for universal playback.")

    platform_plans: dict[str, Any] = {}

    for plat in targets:
        psec = parsed["platforms"].get(plat, {})
        p_body_raw = str(psec.get("body") or global_body).strip()
        p_tags = clean_tags(psec.get("tags") or global_tags)
        p_warnings: list[str] = []
        p_errors: list[str] = []

        if plat == "xhs":
            raw_t = str(psec.get("title") or meta.get("short_title_xhs") or global_title)
            title, clamped = clamp_title(raw_t, 20)
            if clamped:
                p_warnings.append(f"Xiaohongshu title clamped to <=20 chars: '{title}'")
            clean_body = strip_urls(p_body_raw)
            if clean_body != p_body_raw:
                p_warnings.append("Stripped raw URLs from Xiaohongshu caption to prevent traffic suppression.")
            if not c_3x4:
                p_warnings.append("Missing 3:4 cover (cover-3x4.jpg); pass --auto-covers or --cover-3x4.")
            platform_plans["xhs"] = {
                "studio_url": "https://creator.xiaohongshu.com/publish/publish",
                "video_file": str(share_path if share_available else video_path),
                "cover_file": str(c_3x4) if c_3x4 else None,
                "title": title,
                "title_len": len(title),
                "body": clean_body,
                "clickable_topics": p_tags[:6],
                "collection": psec.get("collection") or meta.get("xhs_collection") or None,
                "original_declaration": bool(meta.get("original", True)),
                "visibility": args.visibility,
                "warnings": p_warnings,
                "errors": p_errors,
            }

        elif plat == "bilibili":
            raw_t = str(psec.get("title") or global_title)
            title, clamped = clamp_title(raw_t, 80)
            if clamped:
                p_warnings.append(f"Bilibili title clamped to <=80 chars.")
            cover_b = c_4x3 or c_16x9
            if not cover_b:
                p_warnings.append("Missing 4:3 or 16:9 cover for Bilibili.")
            platform_plans["bilibili"] = {
                "studio_url": "https://member.bilibili.com/platform/upload/video/frame",
                "video_file": str(video_path),
                "cover_file": str(cover_b) if cover_b else None,
                "title": title,
                "title_len": len(title),
                "description_lines": [ln.rstrip() for ln in p_body_raw.splitlines()],
                "partition": psec.get("partition") or meta.get("bilibili_partition") or "知识",
                "tags": p_tags[:10],
                "campaign_topic": psec.get("campaign") or meta.get("bilibili_campaign") or None,
                "visibility": args.visibility,
                "warnings": p_warnings,
                "errors": p_errors,
            }

        elif plat == "douyin":
            raw_t = str(psec.get("title") or meta.get("short_title_douyin") or global_title)
            title, clamped = clamp_title(raw_t, 30)
            if clamped:
                p_warnings.append(f"Douyin title clamped to <=30 chars: '{title}'")
            clean_body = strip_urls(p_body_raw)
            if clean_body != p_body_raw:
                p_warnings.append("Stripped raw URLs from Douyin caption to avoid link penalties.")
            if not c_3x4:
                p_warnings.append("Missing 3:4 vertical cover (cover-3x4.jpg) for Douyin.")
            tag_suffix = " ".join(f"#{t}" for t in p_tags[:5])
            draftjs_payload = f"{clean_body}\n{tag_suffix} ".strip() + " " if tag_suffix else clean_body
            platform_plans["douyin"] = {
                "studio_url": "https://creator.douyin.com/creator-micro/content/upload",
                "video_file": str(video_path),
                "cover_file": str(c_3x4) if c_3x4 else None,
                "title": title,
                "title_len": len(title),
                "body": clean_body,
                "tags": p_tags[:5],
                "draftjs_type_text": draftjs_payload,
                "campaign": psec.get("campaign") or meta.get("douyin_campaign") or None,
                "visibility": args.visibility,
                "warnings": p_warnings,
                "errors": p_errors,
            }

        elif plat == "x":
            x_video = share_path if (share_available and vinfo.size_mb > 500.0) else video_path
            x_size_mb = round(Path(x_video).stat().st_size / (1024 * 1024), 2)
            if not args.x_premium:
                if vinfo.duration_sec > 140.0:
                    p_errors.append(f"Video duration {vinfo.duration_sec}s exceeds X standard 140s limit (pass --x-premium if eligible).")
                if x_size_mb > 512.0:
                    p_errors.append(f"Video size {x_size_mb} MB exceeds X standard 512 MB limit.")
            x_text = p_body_raw
            if global_url and global_url not in x_text and not URL_RE.search(x_text):
                x_text = f"{x_text}\n\n{global_url}".strip()
            if p_tags and "#" not in x_text:
                x_text = f"{x_text}\n{' '.join('#' + t for t in p_tags[:3])}".strip()
            if args.x_premium:
                tweets = [x_text]
            else:
                tweets = split_x_thread(x_text, X_STANDARD_LIMIT)
                if len(tweets) > 1:
                    p_warnings.append(f"Copy exceeded 280 weighted chars; auto-split into {len(tweets)}-post X thread.")
            platform_plans["x"] = {
                "studio_url": "https://x.com/compose/post",
                "video_file": str(x_video),
                "primary_post": tweets[0],
                "primary_weighted_len": x_weighted_length(tweets[0]),
                "thread_replies": tweets[1:],
                "x_premium_mode": args.x_premium,
                "visibility": args.visibility,
                "warnings": p_warnings,
                "errors": p_errors,
            }

        elif plat == "youtube":
            raw_t = str(psec.get("title") or global_title)
            title, clamped = clamp_title(raw_t, 100)
            if clamped:
                p_warnings.append("YouTube title clamped to <=100 chars.")
            yt_desc = p_body_raw
            if global_url and global_url not in yt_desc and not URL_RE.search(yt_desc):
                yt_desc = f"{yt_desc}\n\nLink: {global_url}".strip()
            if vinfo.is_youtube_shorts and "#shorts" not in yt_desc.lower():
                yt_desc = f"{yt_desc}\n\n#Shorts".strip()
            if len(yt_desc) > 5000:
                yt_desc = yt_desc[:4995].rstrip() + "…"
                p_warnings.append("YouTube description truncated to 5,000 chars.")
            if c_16x9 and c_16x9.stat().st_size > 2_000_000:
                p_warnings.append("cover-16x9.jpg exceeds YouTube's 2 MB thumbnail cap.")
            platform_plans["youtube"] = {
                "studio_url": "https://studio.youtube.com",
                "video_file": str(video_path),
                "cover_file": str(c_16x9) if c_16x9 else None,
                "is_shorts": vinfo.is_youtube_shorts,
                "title": title,
                "title_len": len(title),
                "description": yt_desc,
                "tags": p_tags,
                "made_for_kids": bool(meta.get("made_for_kids", False)),
                "visibility": args.visibility.upper() if args.visibility != "draft" else "PRIVATE",
                "schedule_iso": args.schedule or None,
                "warnings": p_warnings,
                "errors": p_errors,
            }

        errors.extend(f"[{plat}] {e}" for e in p_errors)

    plan = {
        "schema": "omni-video-publisher/v1",
        "status": "blocked" if errors else "ready",
        "video": {
            "path": vinfo.path,
            "size_mb": vinfo.size_mb,
            "width": vinfo.width,
            "height": vinfo.height,
            "orientation": vinfo.orientation,
            "fps": vinfo.fps,
            "duration_sec": vinfo.duration_sec,
            "video_codec": vinfo.video_codec,
            "pix_fmt": vinfo.pix_fmt,
            "audio_codec": vinfo.audio_codec,
            "is_youtube_shorts": vinfo.is_youtube_shorts,
            "probe_method": vinfo.probe_method,
        },
        "generated_assets": generated_assets,
        "global_warnings": warnings,
        "blocking_errors": errors,
        "platforms": platform_plans,
    }

    out_path = Path(args.out).expanduser().resolve() if args.out else (base_dir / "publish_plan.json")
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(plan, ensure_ascii=False, indent=2), encoding="utf-8")

    print(f"STATUS: {plan['status'].upper()} -> {out_path}")
    print(f"VIDEO : {vinfo.width}x{vinfo.height} @ {vinfo.fps}fps | {vinfo.duration_sec}s | {vinfo.size_mb} MB | Shorts={vinfo.is_youtube_shorts}")
    for plat, pdata in platform_plans.items():
        w_cnt = len(pdata.get("warnings", []))
        e_cnt = len(pdata.get("errors", []))
        extra = f"weighted={pdata['primary_weighted_len']} (+{len(pdata['thread_replies'])} replies)" if plat == "x" else f"title_len={pdata['title_len']}"
        print(f"  - {plat:8s} | {extra:26s} | warnings={w_cnt} errors={e_cnt}")
    return 1 if errors else 0


if __name__ == "__main__":
    raise SystemExit(main())
