#!/usr/bin/env python3
"""
Omni Video Publisher — 30.00s Apple Keynote × VisionOS 3D Promo Renderer (v2 Polish + 10x Speed)
1080×1920 @ 60fps (1,800 frames exact) — Standalone Linear-Light HDR OpenCV + NumPy + Pillow Engine.

Features:
  - True 3D Perspective Camera + Smooth Rounded-Corner Extruded Titanium Slabs
  - Authentic Deep-Obsidian Apple Keynote 2026 Lighting + VisionOS Frosted Glass Cards
  - Continuous Glowing Bezier Fiber-Optic Distribution Beams + Traveling Photon Sparks
  - Laser-Machined 3D Titanium Frames + Obsidian Mirror Plinth Reflections
  - 2-Level Linear HDR Specular Bloom + ACES Filmic + 12-bit Precomputed Gamma LUT
  - Multi-Worker Parallel Chunked 60fps Encoder (low RAM footprint, lossless FFmpeg concat)
"""
from __future__ import annotations

import argparse
import concurrent.futures
import json
import math
import subprocess
import time
from functools import lru_cache
from pathlib import Path

import cv2
import imageio_ffmpeg
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

W, H = 1080, 1920
FPS = 60
TOTAL_DUR = 30.0
TOTAL_FRAMES = int(FPS * TOTAL_DUR)  # 1800

ROOT = Path(__file__).resolve().parent
WORK = ROOT / "work"
TIMELINE_PATH = WORK / "audio_timeline.json"

PLATFORMS = [
    {
        "key": "xhs",
        "name": "小红书",
        "en": "Xiaohongshu",
        "badge": "XHS",
        "lin": (0.98, 0.16, 0.28),
        "rgb": (255, 76, 108),
        "face": (54, 14, 24),
        "side": (24, 6, 12),
        "rim": (255, 134, 152),
        "spec": "≤20字标题 · CRF22高清 · 自动去外链 · 可点话题",
        "err": "标题超20字 / 外链限流!",
        "short_spec": "高清去外链 · 3:4封面",
    },
    {
        "key": "bilibili",
        "name": "B站",
        "en": "Bilibili",
        "badge": "BILI",
        "lin": (0.04, 0.62, 0.96),
        "rgb": (48, 198, 255),
        "face": (12, 44, 72),
        "side": (6, 20, 36),
        "rim": (118, 226, 255),
        "spec": "4:3封面 · 原生标题覆写 · 清理AI杂标签 · 分区",
        "err": "文件名拼接 / 乱打AI标签!",
        "short_spec": "4:3封面 · 清杂标签",
    },
    {
        "key": "douyin",
        "name": "抖音",
        "en": "Douyin",
        "badge": "DY",
        "lin": (0.94, 0.16, 0.46),
        "rgb": (255, 84, 148),
        "face": (50, 12, 32),
        "side": (22, 5, 16),
        "rim": (255, 134, 184),
        "spec": "3:4竖封面精准挂载 · 空格转话题 · 发布后复检",
        "err": "封面漏传黑屏!",
        "short_spec": "3:4防黑屏 · 目视复检",
    },
    {
        "key": "x",
        "name": "X / Twitter",
        "en": "X Platform",
        "badge": "X",
        "lin": (0.76, 0.82, 0.94),
        "rgb": (224, 234, 248),
        "face": (30, 36, 48),
        "side": (14, 18, 26),
        "rim": (220, 232, 250),
        "spec": "中英文280加权精算 · 超长自动拆Thread · 留外链",
        "err": "280字超限被拒!",
        "short_spec": "280加权 · 自动拆串",
    },
    {
        "key": "youtube",
        "name": "YouTube",
        "en": "Shorts & Long",
        "badge": "YT",
        "lin": (0.98, 0.12, 0.14),
        "rgb": (255, 82, 82),
        "face": (56, 12, 14),
        "side": (26, 5, 7),
        "rim": (255, 132, 132),
        "spec": "Shorts/长片自适应 · 16:9封面 · 非儿童项 · 回传短链",
        "err": "重复传5遍耗时30分钟!",
        "short_spec": "Shorts自适应 · 短链回传",
    },
]


def smoothstep(e0: float, e1: float, x: float) -> float:
    if e1 <= e0:
        return 1.0 if x >= e1 else 0.0
    t = max(0.0, min(1.0, (x - e0) / (e1 - e0)))
    return t * t * (3.0 - 2.0 * t)


def ease_out_cubic(x: float) -> float:
    x = max(0.0, min(1.0, x))
    return 1.0 - (1.0 - x) ** 3


def ease_out_quint(x: float) -> float:
    x = max(0.0, min(1.0, x))
    return 1.0 - (1.0 - x) ** 5


def ease_in_out_cubic(x: float) -> float:
    x = max(0.0, min(1.0, x))
    return 4 * x * x * x if x < 0.5 else 1 - ((-2 * x + 2) ** 3) / 2


def ease_out_back(x: float, s: float = 1.40) -> float:
    x = max(0.0, min(1.0, x))
    u = x - 1.0
    return 1.0 + u * u * ((s + 1.0) * u + s)


@lru_cache(maxsize=1)
def resolve_font_path() -> str:
    for p in (
        Path(r"C:\Windows\Fonts\NotoSansSC-VF.ttf"),
        Path(r"C:\Windows\Fonts\msyhbd.ttc"),
        Path("/System/Library/Fonts/PingFang.ttc"),
        Path("/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc"),
    ):
        if p.exists():
            return str(p)
    raise FileNotFoundError("No CJK sans font found (install NotoSansSC-VF.ttf).")


@lru_cache(maxsize=128)
def get_font(size: int, weight: int = 700) -> ImageFont.FreeTypeFont:
    f = ImageFont.truetype(resolve_font_path(), size)
    try:
        f.set_variation_by_axes([weight])
    except Exception:
        pass
    return f


def text_size(draw: ImageDraw.ImageDraw, text: str, font: ImageFont.FreeTypeFont) -> tuple[int, int]:
    bb = draw.textbbox((0, 0), text, font=font)
    return bb[2] - bb[0], bb[3] - bb[1]


def draw_centered_text(draw: ImageDraw.ImageDraw, cx: float, y: float, text: str, size: int, fill, weight: int = 700):
    f = get_font(size, weight)
    tw, _ = text_size(draw, text, f)
    draw.text((cx - tw * 0.5, y), text, font=f, fill=fill)


def render_metallic_text_pil(
    text: str,
    size: int,
    weight: int = 860,
    top_rgb=(255, 255, 255),
    bot_rgb=(184, 206, 236),
    shadow_alpha: int = 135,
    max_w: int = 980,
) -> Image.Image:
    tmp = ImageDraw.Draw(Image.new("RGBA", (16, 16)))
    while size > 24:
        tw, _ = text_size(tmp, text, get_font(size, weight))
        if tw <= max_w:
            break
        size -= 2
    ss = 2
    f = get_font(size * ss, weight)
    tw, th = text_size(tmp, text, f)
    w_est = tw + 48 * ss
    h_est = th + 48 * ss
    mask = Image.new("RGBA", (w_est, h_est), (0, 0, 0, 0))
    md = ImageDraw.Draw(mask)
    bb = md.textbbox((0, 0), text, font=f)
    md.text(((w_est - (bb[2] - bb[0])) * 0.5 - bb[0], 20 * ss - bb[1]), text, font=f, fill=(255, 255, 255, 255))
    crop_box = mask.getbbox()
    if not crop_box:
        return Image.new("RGBA", (16, 16), (0, 0, 0, 0))
    pad = 12 * ss
    crop = mask.crop((max(0, crop_box[0] - pad), max(0, crop_box[1] - pad), min(w_est, crop_box[2] + pad), min(h_est, crop_box[3] + pad)))
    cw, ch = crop.size
    a = np.asarray(crop.getchannel("A"), dtype=np.float32) / 255.0
    yy = np.linspace(0.0, 1.0, ch, dtype=np.float32)[:, None, None]
    spec = np.exp(-((yy - 0.30) / 0.18) ** 2) * 32.0
    rgb = np.clip(
        np.array(top_rgb, np.float32).reshape(1, 1, 3) * (1.0 - yy)
        + np.array(bot_rgb, np.float32).reshape(1, 1, 3) * yy
        + spec,
        0, 255,
    ).astype(np.uint8)
    fg = Image.fromarray(
        np.concatenate([np.broadcast_to(rgb, (ch, cw, 3)).copy(), (a * 255.0).astype(np.uint8)[:, :, None]], axis=2),
        mode="RGBA",
    )
    if shadow_alpha > 0:
        sh = Image.new("RGBA", (cw, ch), (0, 0, 0, 0))
        sh.putalpha(crop.getchannel("A").point(lambda v: int(v * shadow_alpha / 255.0)).filter(ImageFilter.GaussianBlur(6 * ss)))
        base = Image.new("RGBA", (cw, ch + 8 * ss), (0, 0, 0, 0))
        base.alpha_composite(sh, (0, 6 * ss))
        base.alpha_composite(fg, (0, 0))
        fg = base
    return fg.resize((max(1, fg.width // ss), max(1, fg.height // ss)), Image.Resampling.LANCZOS)


def pil_pill(
    text: str,
    size: int = 26,
    weight: int = 740,
    fg=(240, 246, 255),
    bg=(12, 18, 32, 228),
    border=(120, 175, 255, 165),
    pad_x: int = 26,
    pad_y: int = 12,
    dot_col=None,
) -> Image.Image:
    tmp = ImageDraw.Draw(Image.new("RGBA", (16, 16)))
    f = get_font(size, weight)
    bb = tmp.textbbox((0, 0), text, font=f)
    tw, th = bb[2] - bb[0], bb[3] - bb[1]
    extra_l = 24 if dot_col is not None else 0
    pw = tw + pad_x * 2 + extra_l
    ph = max(th + pad_y * 2, int(size * 1.45) + pad_y)
    im = Image.new("RGBA", (pw, ph), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.rounded_rectangle((1, 1, pw - 2, ph - 2), radius=ph // 2, fill=bg, outline=border, width=2)
    if dot_col is not None:
        r = 6
        cx = pad_x + 4
        cy = ph // 2
        d.ellipse((cx - r, cy - r, cx + r, cy + r), fill=(*dot_col, 255))
    ty = (ph - th) * 0.5 - bb[1]
    d.text((pad_x + extra_l - bb[0], ty), text, font=f, fill=(*fg, 255))
    return im


def pil_text_block(text: str, size: int, weight: int = 700, fill=(242, 246, 255, 255), max_w: int = 960, align_center: bool = True) -> Image.Image:
    tmp = ImageDraw.Draw(Image.new("RGBA", (16, 16)))
    while size > 18:
        tw, _ = text_size(tmp, text, get_font(size, weight))
        if tw <= max_w:
            break
        size -= 2
    f = get_font(size, weight)
    bb = tmp.textbbox((0, 0), text, font=f)
    tw, th = bb[2] - bb[0], bb[3] - bb[1]
    iw = tw + 24
    ih = th + 20
    im = Image.new("RGBA", (iw, ih), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    tx = (iw - tw) * 0.5 - bb[0] if align_center else 8 - bb[0]
    ty = (ih - th) * 0.5 - bb[1]
    d.text((tx, ty), text, font=f, fill=fill)
    return im


def pil_to_lin_rgba(im: Image.Image) -> tuple[np.ndarray, np.ndarray]:
    arr = np.asarray(im.convert("RGBA"), dtype=np.float32) * (1.0 / 255.0)
    rgb = np.power(arr[:, :, :3], 2.2)
    a = arr[:, :, 3:4]
    return rgb, a


def build_crystal_face_pil(
    w: int,
    h: int,
    face_rgb: tuple[int, int, int],
    rim_rgb: tuple[int, int, int],
    draw_content_fn,
    radius: int = 44,
) -> Image.Image:
    im = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    yy = np.linspace(-1.0, 1.0, h, dtype=np.float32)[:, None]
    xx = np.linspace(-1.0, 1.0, w, dtype=np.float32)[None, :]
    grad = np.clip(1.08 - 0.30 * yy - 0.14 * xx, 0.54, 1.24)[:, :, None]
    softbox = np.exp(-((xx * 0.55 + yy * 0.85 + 0.52) * 1.65) ** 2)[:, :, None] * 42.0
    base = np.array(face_rgb, dtype=np.float32).reshape(1, 1, 3) * grad + softbox
    base = np.clip(base, 0, 255).astype(np.uint8)

    mask = Image.new("L", (w, h), 0)
    ImageDraw.Draw(mask).rounded_rectangle((2, 2, w - 3, h - 3), radius=radius, fill=255)

    surf = Image.fromarray(base, mode="RGB").convert("RGBA")
    surf.putalpha(mask)
    im.alpha_composite(surf)

    d = ImageDraw.Draw(im)
    d.rounded_rectangle((2, 2, w - 3, h - 3), radius=radius, outline=(*rim_rgb, 220), width=4)
    d.rounded_rectangle((6, 6, w - 7, h - 7), radius=max(4, radius - 4), outline=(255, 255, 255, 70), width=2)
    draw_content_fn(im, d)
    return im


class Camera3D:
    def __init__(self, cx: float, cy: float, dist: float = 1360.0, focal: float = 1360.0, yaw_deg: float = 0.0, pitch_deg: float = 13.0):
        self.cx, self.cy = cx, cy
        self.dist, self.focal = dist, focal
        self.yaw = math.radians(yaw_deg)
        self.pitch = math.radians(pitch_deg)
        self._cy, self._sy = math.cos(self.yaw), math.sin(self.yaw)
        self._cp, self._sp = math.cos(self.pitch), math.sin(self.pitch)

    def project(self, x: float, y: float, z: float) -> tuple[float, float, float]:
        y1 = y * self._cp - z * self._sp
        z1 = y * self._sp + z * self._cp
        x2 = x * self._cy + z1 * self._sy
        z2 = -x * self._sy + z1 * self._cy
        depth = max(120.0, self.dist - z2)
        s = self.focal / depth
        return self.cx + x2 * s, self.cy + y1 * s, depth


class KeynoteEngineCV:
    """High-Speed Linear-Light HDR OpenCV+NumPy Engine (Deep Obsidian Keynote 2026 + 12-bit Gamma LUT)."""

    def __init__(self, width: int = W, height: int = H):
        self.W = width
        self.H = height
        self.canvas = np.zeros((height, width, 3), dtype=np.float32)

        # Quarter-res background grid (16x faster smooth obsidian studio lighting!)
        self.bw, self.bh = width // 4, height // 4
        by = np.linspace(-1.0, 1.0, self.bh, dtype=np.float32)[:, None]
        bx = np.linspace(-1.0, 1.0, self.bw, dtype=np.float32)[None, :]
        self._bx, self._by = bx, by
        self._by_u = np.linspace(0.0, 1.0, self.bh, dtype=np.float32)[:, None]
        floor_t = np.clip((self._by_u - 0.56) / 0.44, 0.0, 1.0)
        self._floor_glow = (floor_t ** 1.8) * np.exp(-(bx ** 2) * 1.4)
        self._vignette = np.clip(1.0 - 0.30 * (bx ** 2 + (by * 0.85) ** 2), 0.56, 1.0)

        rng = np.random.default_rng(20261128)
        self.n_motes = 34
        self.mote_x = rng.uniform(0.05, 0.95, self.n_motes).astype(np.float32)
        self.mote_y = rng.uniform(0.05, 0.93, self.n_motes).astype(np.float32)
        self.mote_r = rng.uniform(2.2, 6.5, self.n_motes).astype(np.float32)
        self.mote_vy = rng.uniform(-0.014, -0.005, self.n_motes).astype(np.float32)
        self.mote_ph = rng.uniform(0, 6.283, self.n_motes).astype(np.float32)
        self.mote_col = np.array([[0.96, 0.84, 0.58] if i % 2 == 0 else [0.52, 0.78, 1.00] for i in range(self.n_motes)], dtype=np.float32)

        # 12-bit precomputed ACES + sRGB gamma LUT -> 40x faster than per-pixel np.power!
        x_lut = np.linspace(0.0, 3.0, 8192, dtype=np.float32)
        h_lut = x_lut * 1.12
        aces = np.clip((h_lut * (2.51 * h_lut + 0.03)) / (h_lut * (2.43 * h_lut + 0.59) + 0.14), 0.0, 1.0)
        self._lut = np.clip(np.power(aces, 1.0 / 2.2) * 255.0 + 0.5, 0.0, 255.0).astype(np.uint8)
        self._lut_scale = np.float32(8191.0 / 3.0)
        # Reusable buffers -> zero 25MB per-frame malloc spikes!
        self._bloom_full = np.empty((height, width, 3), dtype=np.float32)
        self._idx_buf = np.empty((height, width, 3), dtype=np.int32)

    def render_keynote_bg(self, t: float, accent: tuple[float, float, float], warmth: float = 0.30):
        y_u = self._by_u
        bx, by = self._bx, self._by
        # Deep luxury Apple Keynote obsidian (#020409)
        base_r = 0.0014 + 0.0026 * (1.0 - y_u)
        base_g = 0.0020 + 0.0040 * (1.0 - y_u)
        base_b = 0.0048 + 0.0086 * (1.0 - y_u)

        kx1 = -0.16 + 0.20 * math.sin(t * 0.22)
        ky1 = -0.32 + 0.06 * math.cos(t * 0.17)
        soft1 = np.exp(-(((bx - kx1) * 1.08) ** 2 + ((by - ky1) * 1.24) ** 2) * 2.4) * 0.056

        kx2 = 0.38 + 0.16 * math.cos(t * 0.18)
        ky2 = 0.22 + 0.08 * math.sin(t * 0.14)
        soft2 = np.exp(-(((bx - kx2) * 1.15) ** 2 + ((by - ky2) * 1.10) ** 2) * 2.7) * (0.032 * warmth)

        spot = np.exp(-((bx * 1.18) ** 2 + ((by + 0.12) * 1.26) ** 2) * 2.9) * 0.026
        horizon = np.exp(-(((y_u - 0.59) / 0.058) ** 2)) * np.exp(-(bx ** 2) * 1.9) * 0.018

        bg = np.empty((self.bh, self.bw, 3), dtype=np.float32)
        bg[:, :, 0] = (base_r + soft1 * accent[0] + soft2 * 0.96 + spot * 0.40 + horizon * 0.36 + self._floor_glow * 0.008) * self._vignette
        bg[:, :, 1] = (base_g + soft1 * accent[1] + soft2 * 0.72 + spot * 0.56 + horizon * 0.54 + self._floor_glow * 0.011) * self._vignette
        bg[:, :, 2] = (base_b + soft1 * accent[2] + soft2 * 0.34 + spot * 0.90 + horizon * 0.92 + self._floor_glow * 0.020) * self._vignette

        motes = np.zeros_like(bg)
        for i in range(self.n_motes):
            mx = int(((self.mote_x[i] + 0.014 * math.sin(t * 0.4 + self.mote_ph[i])) % 1.0) * self.bw)
            my = int(((self.mote_y[i] + self.mote_vy[i] * t) % 1.0) * self.bh)
            tw = (0.35 + 0.65 * (0.5 + 0.5 * math.sin(t * 1.3 + self.mote_ph[i]))) * 0.22
            col = tuple(float(c * tw) for c in self.mote_col[i])
            cv2.circle(motes, (mx, my), max(1, int(self.mote_r[i] * 0.36)), col, -1, lineType=cv2.LINE_AA)
        motes = cv2.GaussianBlur(motes, (0, 0), sigmaX=1.8, sigmaY=1.8)
        bg += motes
        self.canvas = cv2.resize(bg, (self.W, self.H), interpolation=cv2.INTER_LINEAR)

    def add_studio_flare(self, cx: float, cy: float, rx: float, ry: float, color: tuple[float, float, float], intensity: float = 0.28):
        if intensity <= 1e-4 or rx < 1 or ry < 1:
            return
        x0, x1 = max(0, int(cx - rx * 2.2)), min(self.W, int(cx + rx * 2.2) + 1)
        y0, y1 = max(0, int(cy - ry * 2.2)), min(self.H, int(cy + ry * 2.2) + 1)
        if x1 <= x0 or y1 <= y0:
            return
        # Fast separable 1D outer product (10x fewer exp calls!)
        ex = np.exp(-(((np.arange(x0, x1, dtype=np.float32) - cx) / rx) ** 2) * 1.30)
        ey = np.exp(-(((np.arange(y0, y1, dtype=np.float32) - cy) / ry) ** 2) * 1.30)
        g = np.outer(ey, ex) * intensity
        self.canvas[y0:y1, x0:x1] += g[:, :, None] * np.array(color, dtype=np.float32).reshape(1, 1, 3)

    def draw_shockwave(self, cx: float, cy: float, radius: float, thickness: float, color: tuple[float, float, float], alpha: float = 0.7):
        if alpha <= 1e-3 or radius <= 2:
            return
        pad = int(radius + thickness * 2.8) + 4
        x0, x1 = max(0, int(cx - pad)), min(self.W, int(cx + pad) + 1)
        y0, y1 = max(0, int(cy - pad)), min(self.H, int(cy + pad) + 1)
        if x1 <= x0 or y1 <= y0:
            return
        rw, rh = x1 - x0, y1 - y0
        sw, sh = max(4, rw // 2), max(4, rh // 2)
        gx = np.linspace(x0, x1 - 1, sw, dtype=np.float32)[None, :] - cx
        gy = np.linspace(y0, y1 - 1, sh, dtype=np.float32)[:, None] - cy
        d = np.sqrt(gx * gx + gy * gy + 1e-5)
        ring = np.exp(-((d - radius) / max(1.0, thickness)) ** 2) * alpha
        ring_full = cv2.resize(ring, (rw, rh), interpolation=cv2.INTER_LINEAR)
        self.canvas[y0:y1, x0:x1] += ring_full[:, :, None] * np.array(color, dtype=np.float32).reshape(1, 1, 3)

    def draw_solid_bar(self, x0: float, y0: float, x1: float, y1: float, color: tuple[float, float, float], alpha: float = 1.0):
        ix0, ix1 = max(0, int(round(x0))), min(self.W, int(round(x1)))
        iy0, iy1 = max(0, int(round(y0))), min(self.H, int(round(y1)))
        if ix1 <= ix0 or iy1 <= iy0 or alpha <= 1e-4:
            return
        c = np.array(color, dtype=np.float32).reshape(1, 1, 3)
        roi = self.canvas[iy0:iy1, ix0:ix1]
        self.canvas[iy0:iy1, ix0:ix1] = roi * (1.0 - alpha) + c * alpha

    def draw_vision_glass(
        self,
        x0: float,
        y0: float,
        x1: float,
        y1: float,
        radius: float = 28.0,
        tint: tuple[float, float, float] = (0.026, 0.034, 0.056),
        tint_alpha: float = 0.84,
        rim_col: tuple[float, float, float] = (0.85, 0.90, 1.00),
        rim_alpha: float = 0.42,
        accent_bar_col: tuple[float, float, float] | None = None,
        card_alpha: float = 1.0,
    ):
        if card_alpha <= 1e-3:
            return
        pad = 20
        ix0, ix1 = max(0, int(x0 - pad)), min(self.W, int(x1 + pad) + 1)
        iy0, iy1 = max(0, int(y0 - pad)), min(self.H, int(y1 + pad) + 1)
        if ix1 <= ix0 or iy1 <= iy0:
            return
        rw, rh = ix1 - ix0, iy1 - iy0
        cx, cy = 0.5 * (x0 + x1), 0.5 * (y0 + y1)
        hw, hh = max(2.0, 0.5 * (x1 - x0)), max(2.0, 0.5 * (y1 - y0))
        r = min(radius, hw - 1.0, hh - 1.0)

        # Half-res SDF (4x faster, buttery AA edges!)
        sw, sh = max(8, rw // 2), max(8, rh // 2)
        gx = np.linspace(ix0, ix1 - 1, sw, dtype=np.float32)[None, :] - cx
        gy = np.linspace(iy0, iy1 - 1, sh, dtype=np.float32)[:, None] - cy
        qx = np.abs(gx) - (hw - r)
        qy = np.abs(gy) - (hh - r)
        sd = np.sqrt(np.maximum(qx, 0.0) ** 2 + np.maximum(qy, 0.0) ** 2) + np.minimum(np.maximum(qx, qy), 0.0) - r

        fill_s = np.clip(0.5 - sd * 0.72, 0.0, 1.0) * card_alpha
        sh_s = np.exp(-((np.maximum(sd, 0.0) / 14.0) ** 2)) * (1.0 - fill_s) * 0.46 * card_alpha
        ux = np.clip(gx / hw, -1.0, 1.0)
        uy = np.clip(gy / hh, -1.0, 1.0)
        sheen_s = np.clip(0.55 - 0.35 * uy - 0.18 * ux, 0.0, 1.0) * 0.036
        rim_s = np.exp(-((sd + 0.5) / 1.45) ** 2) * np.clip(0.80 - 0.42 * uy - 0.28 * ux, 0.20, 1.38) * rim_alpha * card_alpha

        fill_m = cv2.resize(fill_s, (rw, rh), interpolation=cv2.INTER_LINEAR)
        sh_m = cv2.resize(sh_s, (rw, rh), interpolation=cv2.INTER_LINEAR)
        sheen = cv2.resize(sheen_s, (rw, rh), interpolation=cv2.INTER_LINEAR)
        rim_m = cv2.resize(rim_s, (rw, rh), interpolation=cv2.INTER_LINEAR)

        roi = self.canvas[iy0:iy1, ix0:ix1]
        if rw >= 16 and rh >= 16:
            sm = cv2.resize(roi, (max(4, rw // 4), max(4, rh // 4)), interpolation=cv2.INTER_AREA)
            sm = cv2.GaussianBlur(sm, (0, 0), sigmaX=3.2, sigmaY=3.2)
            blurred = cv2.resize(sm, (rw, rh), interpolation=cv2.INTER_LINEAR)
        else:
            blurred = roi

        tint_arr = np.array(tint, dtype=np.float32).reshape(1, 1, 3)
        glass = blurred * (1.0 - tint_alpha) + tint_arr * tint_alpha + sheen[:, :, None]
        out = roi * (1.0 - sh_m[:, :, None])
        out = out * (1.0 - fill_m[:, :, None]) + glass * fill_m[:, :, None]
        out += rim_m[:, :, None] * np.array(rim_col, dtype=np.float32).reshape(1, 1, 3)

        if accent_bar_col is not None:
            bx0 = max(0, int(round(x0 + 20)) - ix0)
            bx1 = min(rw, int(round(x0 + 26)) - ix0)
            by0 = max(0, int(round(y0 + 24)) - iy0)
            by1 = min(rh, int(round(y1 - 24)) - iy0)
            if bx1 > bx0 and by1 > by0:
                ac = np.array(accent_bar_col, dtype=np.float32).reshape(1, 1, 3)
                out[by0:by1, bx0:bx1] = out[by0:by1, bx0:bx1] * (1.0 - card_alpha * 0.9) + ac * card_alpha

        self.canvas[iy0:iy1, ix0:ix1] = out

    def draw_bezier_glow(
        self,
        p0: tuple[float, float],
        p1: tuple[float, float],
        p2: tuple[float, float],
        color: tuple[float, float, float],
        progress: float = 1.0,
        width: float = 3.2,
        alpha: float = 0.85,
    ):
        if progress <= 0.01 or alpha <= 0.01:
            return
        ts = np.linspace(0.0, min(1.0, progress), 24, dtype=np.float32)
        xs = (1 - ts) ** 2 * p0[0] + 2 * (1 - ts) * ts * p1[0] + ts ** 2 * p2[0]
        ys = (1 - ts) ** 2 * p0[1] + 2 * (1 - ts) * ts * p1[1] + ts ** 2 * p2[1]
        pad = int(width * 5 + 18)
        x0 = max(0, int(xs.min()) - pad)
        x1 = min(self.W, int(xs.max()) + pad + 1)
        y0 = max(0, int(ys.min()) - pad)
        y1 = min(self.H, int(ys.max()) + pad + 1)
        if x1 <= x0 or y1 <= y0:
            return
        rw, rh = x1 - x0, y1 - y0
        # Half-res glow pass (4x faster + buttery smooth!)
        sw, sh = max(4, rw // 2), max(4, rh // 2)
        pts = np.stack([(xs - x0) * (sw / max(1, rw)), (ys - y0) * (sh / max(1, rh))], axis=1).astype(np.int32).reshape(-1, 1, 2)
        mask = np.zeros((sh, sw), dtype=np.float32)
        cv2.polylines(mask, [pts], False, 1.0, thickness=max(1, int(round(width * 0.60))), lineType=cv2.LINE_AA)
        halo = cv2.GaussianBlur(mask, (0, 0), sigmaX=max(1.5, width * 1.15), sigmaY=max(1.5, width * 1.15))
        core = cv2.GaussianBlur(mask, (0, 0), sigmaX=0.65, sigmaY=0.65)
        halo_f = cv2.resize(halo, (rw, rh), interpolation=cv2.INTER_LINEAR)
        core_f = cv2.resize(core, (rw, rh), interpolation=cv2.INTER_LINEAR)
        c = np.array(color, dtype=np.float32).reshape(1, 1, 3)
        self.canvas[y0:y1, x0:x1] += (c * (core_f * 0.80 + halo_f * 0.82)[:, :, None] + core_f[:, :, None] * 0.24) * alpha

    def draw_3d_frame(
        self,
        cam: Camera3D,
        x0: float,
        y0: float,
        x1: float,
        y1: float,
        z: float = 36.0,
        color: tuple[float, float, float] = (1.00, 0.84, 0.48),
        progress: float = 1.0,
        t: float = 0.0,
        alpha: float = 0.88,
        width: float = 2.8,
    ):
        if progress <= 1e-3 or alpha <= 1e-3:
            return
        pts2 = [cam.project(*p)[:2] for p in [(x0, y0, z), (x1, y0, z), (x1, y1, z), (x0, y1, z)]]
        edges = [(pts2[0], pts2[1]), (pts2[1], pts2[2]), (pts2[2], pts2[3]), (pts2[3], pts2[0])]
        p_tot = progress * 4.0
        for ei, (a, b) in enumerate(edges):
            ep = max(0.0, min(1.0, p_tot - ei))
            if ep <= 1e-3:
                continue
            end_pt = (a[0] + (b[0] - a[0]) * ep, a[1] + (b[1] - a[1]) * ep)
            mid_pt = ((a[0] + end_pt[0]) * 0.5, (a[1] + end_pt[1]) * 0.5)
            self.draw_bezier_glow(a, mid_pt, end_pt, color=color, progress=1.0, width=width, alpha=alpha * 0.78)
        if progress > 0.25:
            for ci, p in enumerate(pts2):
                if p_tot >= ci:
                    self.add_studio_flare(p[0], p[1], 10, 10, (1.0, 0.98, 0.92), intensity=0.40 * alpha)
                    self.add_studio_flare(p[0], p[1], 20, 20, color, intensity=0.18 * alpha)
        if progress >= 0.96:
            u = (t * 0.55) % 4.0
            ei = int(u) % 4
            frac = u - int(u)
            a, b = edges[ei]
            self.add_studio_flare(a[0] + (b[0] - a[0]) * frac, a[1] + (b[1] - a[1]) * frac, 22, 22, (1.0, 0.99, 0.94), intensity=0.62 * alpha)

    def draw_3d_slab(
        self,
        cam: Camera3D,
        cx: float,
        cy: float,
        cz: float,
        hw: float,
        hh: float,
        thk: float,
        flip_rad: float,
        face_lin: tuple[np.ndarray, np.ndarray],
        side_col: tuple[float, float, float],
        glow_col: tuple[float, float, float],
        glow_amt: float = 0.32,
        alpha: float = 1.0,
        floor_z: float = -85.0,
    ):
        """True 3D Perspective Rounded-Corner Extruded Crystal Slab (zero sharp corner artifacts!)."""
        if alpha <= 1e-3 or hw < 4 or hh < 4:
            return
        # Grounded contact shadow on studio plinth (fast separable 1D outer product!)
        lift = max(0.0, cz - floor_z)
        su, sv, sd = cam.project(cx, cy + lift * 0.14, floor_z)
        sc = cam.focal / sd
        srx = max(10.0, hw * sc * (1.0 + lift * 0.004) * 1.15)
        sry = max(8.0, hh * sc * (1.0 + lift * 0.004) * max(0.35, math.cos(cam.pitch)) * 1.15)
        sx0, sx1 = max(0, int(su - srx * 1.7)), min(self.W, int(su + srx * 1.7) + 1)
        sy0, sy1 = max(0, int(sv - sry * 1.7)), min(self.H, int(sv + sry * 1.7) + 1)
        if sx1 > sx0 and sy1 > sy0:
            ex = np.exp(-(((np.arange(sx0, sx1, dtype=np.float32) - su) / srx) ** 2) * 1.35)
            ey = np.exp(-(((np.arange(sy0, sy1, dtype=np.float32) - sv) / sry) ** 2) * 1.35)
            sh = np.outer(ey, ex) * (0.46 * alpha / (1.0 + lift * 0.008))
            self.canvas[sy0:sy1, sx0:sx1] *= (1.0 - sh[:, :, None])

        cf, sf = math.cos(flip_rad), math.sin(flip_rad)
        c_vis = abs(cf)
        c_eff = max(0.10, c_vis) * (1.0 if cf >= 0 else -1.0)
        sign_n = 1.0 if cf >= 0 else -1.0
        ex_x = -sf * thk * sign_n
        ex_z = -c_vis * thk

        corners = [(-hw, -hh), (hw, -hh), (hw, hh), (-hw, hh)]
        pf = np.zeros((4, 2), dtype=np.float32)
        pr = np.zeros((4, 2), dtype=np.float32)
        for i, (lx, ly) in enumerate(corners):
            wx = cx + lx * c_eff
            wy = cy + ly
            wz = cz - lx * sf * sign_n
            pf[i] = cam.project(wx, wy, wz)[:2]
            pr[i] = cam.project(wx + ex_x, wy, wz + ex_z)[:2]

        if glow_amt > 0.05:
            mcx, mcy = float(pf[:, 0].mean()), float(pf[:, 1].mean())
            rx = max(20.0, float(pf[:, 0].max() - pf[:, 0].min()) * 0.56)
            ry = max(20.0, float(pf[:, 1].max() - pf[:, 1].min()) * 0.56)
            self.add_studio_flare(mcx, mcy, rx, ry, glow_col, intensity=glow_amt * 0.24 * alpha)

        all_p = np.vstack([pf, pr])
        x0 = max(0, int(math.floor(all_p[:, 0].min())) - 6)
        x1 = min(self.W, int(math.ceil(all_p[:, 0].max())) + 6)
        y0 = max(0, int(math.floor(all_p[:, 1].min())) - 6)
        y1 = min(self.H, int(math.ceil(all_p[:, 1].max())) + 6)
        if x1 <= x0 or y1 <= y0:
            return
        rw, rh = x1 - x0, y1 - y0
        pf_loc = pf - np.array([x0, y0], dtype=np.float32)
        pr_loc = pr - np.array([x0, y0], dtype=np.float32)

        rgb_tex, a_tex = face_lin
        th_t, tw_t = rgb_tex.shape[:2]
        src_pts = np.array([[0, 0], [tw_t - 1, 0], [tw_t - 1, th_t - 1], [0, th_t - 1]], dtype=np.float32)
        a_2d = a_tex[:, :, 0]

        # Smooth ROUNDED-CORNER 3D extrusion by warping rounded alpha mask along depth slices!
        side_mask = np.zeros((rh, rw), dtype=np.float32)
        for frac in (1.0, 0.66, 0.33):
            p_mid = pf_loc * (1.0 - frac) + pr_loc * frac
            M_s = cv2.getPerspectiveTransform(src_pts, p_mid)
            wa = cv2.warpPerspective(a_2d, M_s, (rw, rh), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_CONSTANT, borderValue=0)
            np.maximum(side_mask, wa, out=side_mask)

        side_m = (side_mask * alpha)[:, :, None]
        sc_arr = np.array(side_col, dtype=np.float32).reshape(1, 1, 3)
        roi = self.canvas[y0:y1, x0:x1]
        roi = roi * (1.0 - side_m) + sc_arr * side_m

        M = cv2.getPerspectiveTransform(src_pts, pf_loc)
        w_rgb = cv2.warpPerspective(rgb_tex, M, (rw, rh), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_CONSTANT, borderValue=(0, 0, 0))
        w_a = cv2.warpPerspective(a_2d, M, (rw, rh), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_CONSTANT, borderValue=0)
        fm = np.clip(w_a * alpha, 0.0, 1.0)[:, :, None]
        roi = roi * (1.0 - fm) + w_rgb * fm
        self.canvas[y0:y1, x0:x1] = roi

    def composite(self, tex: tuple[np.ndarray, np.ndarray], x: int, y: int, opacity: float = 1.0):
        if opacity <= 1e-3:
            return
        rgb, a = tex
        th, tw = rgb.shape[:2]
        x0, y0 = max(0, x), max(0, y)
        x1, y1 = min(self.W, x + tw), min(self.H, y + th)
        if x1 <= x0 or y1 <= y0:
            return
        sx0, sy0 = x0 - x, y0 - y
        sx1, sy1 = sx0 + (x1 - x0), sy0 + (y1 - y0)
        pa = a[sy0:sy1, sx0:sx1] * opacity
        roi = self.canvas[y0:y1, x0:x1]
        self.canvas[y0:y1, x0:x1] = roi * (1.0 - pa) + rgb[sy0:sy1, sx0:sx1] * pa

    def blit_centered(self, tex: tuple[np.ndarray, np.ndarray], cx: float, cy: float, opacity: float = 1.0):
        th, tw = tex[0].shape[:2]
        self.composite(tex, int(round(cx - tw * 0.5)), int(round(cy - th * 0.5)), opacity=opacity)

    def add_reflection(self, src_y0: int, src_y1: int, mirror_y: int, refl_h: int = 135, strength: float = 0.13):
        src_y0, src_y1 = max(0, src_y0), min(self.H, src_y1)
        dst_y0, dst_y1 = max(0, mirror_y), min(self.H, mirror_y + refl_h)
        h_dst = dst_y1 - dst_y0
        if src_y1 - src_y0 < 16 or h_dst < 8:
            return
        strip = self.canvas[src_y0:src_y1, :, :][::-1]
        sm = cv2.resize(strip, (self.W // 4, max(4, h_dst // 4)), interpolation=cv2.INTER_AREA)
        sm = cv2.GaussianBlur(sm, (0, 0), sigmaX=2.4, sigmaY=2.4)
        refl = cv2.resize(sm, (self.W, h_dst), interpolation=cv2.INTER_LINEAR)
        fade = (np.exp(-np.linspace(0.0, 2.8, h_dst, dtype=np.float32)) * strength)[:, None, None]
        self.canvas[dst_y0:dst_y1] += refl * fade

    def postprocess_to_rgb8(self) -> np.ndarray:
        """2-level linear HDR specular bloom + zero-malloc in-place 12-bit ACES/sRGB LUT!"""
        img = self.canvas
        qw, qh = self.W // 4, self.H // 4
        q = cv2.resize(img, (qw, qh), interpolation=cv2.INTER_AREA)
        lum = 0.2126 * q[:, :, 0] + 0.7152 * q[:, :, 1] + 0.0722 * q[:, :, 2]
        bright = q * np.clip((lum - 0.64) / 0.40, 0.0, 1.0)[:, :, None]
        b1 = cv2.GaussianBlur(bright, (0, 0), sigmaX=2.8, sigmaY=2.8)
        b2 = cv2.GaussianBlur(cv2.resize(b1, (self.W // 8, self.H // 8), interpolation=cv2.INTER_AREA), (0, 0), sigmaX=4.0, sigmaY=4.0)
        # Combine bloom at quarter-res BEFORE a single upscale into preallocated buffer!
        bloom_q = b1 * 0.22 + cv2.resize(b2, (qw, qh), interpolation=cv2.INTER_LINEAR) * 0.14
        cv2.resize(bloom_q, (self.W, self.H), dst=self._bloom_full, interpolation=cv2.INTER_LINEAR)
        np.add(img, self._bloom_full, out=self._bloom_full)
        np.clip(self._bloom_full, 0.0, 3.0, out=self._bloom_full)
        np.multiply(self._bloom_full, self._lut_scale, out=self._bloom_full)
        np.copyto(self._idx_buf, self._bloom_full, casting="unsafe")
        return self._lut[self._idx_buf]


class PromoAssets:
    def __init__(self, timeline: dict):
        self.tl = timeline
        self.hud_pill = pil_to_lin_rgba(
            pil_pill("OMNI-VIDEO-PUBLISHER  ·  OPEN-SOURCE SKILL", size=22, weight=760,
                     fg=(235, 242, 255), bg=(8, 12, 24, 215), border=(115, 165, 255, 140),
                     pad_x=24, pad_y=10, dot_col=(64, 245, 168))
        )
        self.beat_badges = [
            pil_to_lin_rgba(
                pil_pill(f"0{i+1} / 06", size=20, weight=780, fg=(255, 226, 154),
                         bg=(20, 14, 8, 205), border=(255, 206, 118, 150), pad_x=18, pad_y=8)
            )
            for i in range(6)
        ]
        self.captions = []
        for cap in timeline["captions"]:
            im = pil_text_block(cap["text"], size=34, weight=760, fill=(248, 250, 255, 255), max_w=910)
            self.captions.append((cap["start"], cap["end"], pil_to_lin_rgba(im), im.width))

        # BEAT 1
        self.b1_title = pil_to_lin_rgba(render_metallic_text_pil("还在手动传 5 个平台？", 72, 880, (255, 244, 244), (255, 152, 164)))
        self.b1_sub = pil_to_lin_rgba(pil_text_block("改标题 · 换封面 · 删外链 · 调格式 · 重复 5 遍", 30, 660, (230, 206, 214, 238), max_w=940))
        self.plat_slabs = []
        for p in PLATFORMS:
            def _make_fn(pl=p):
                def _fn(im, d):
                    W0, H0 = im.size
                    sz = 64 if len(pl["name"]) <= 4 else 48
                    draw_centered_text(d, W0 * 0.5, H0 * 0.27, pl["name"], sz, (255, 255, 255, 255), weight=880)
                    draw_centered_text(d, W0 * 0.5, H0 * 0.60, pl["en"], 28, (*pl["rim"], 235), weight=680)
                return _fn
            self.plat_slabs.append(pil_to_lin_rgba(build_crystal_face_pil(320, 320, p["face"], p["rim"], _make_fn(), radius=48)))
        self.err_pills = [
            pil_to_lin_rgba(
                pil_pill(f"✕  {p['err']}", size=24, weight=780, fg=(255, 230, 234),
                         bg=(78, 10, 22, 238), border=(255, 92, 118, 215), pad_x=20, pad_y=8)
            )
            for p in PLATFORMS
        ]

        # BEAT 2
        self.b2_eyebrow = pil_to_lin_rgba(
            pil_pill("UNIVERSAL 5-PLATFORM AGENT SKILL", size=22, weight=780, fg=(255, 224, 146),
                     bg=(32, 22, 8, 218), border=(255, 204, 106, 180), pad_x=24, pad_y=10)
        )
        self.b2_title_a = pil_to_lin_rgba(render_metallic_text_pil("一份视频 · 一份文案", 68, 880, (255, 255, 255), (186, 214, 255)))
        self.b2_title_b = pil_to_lin_rgba(render_metallic_text_pil("一句话全网自动发布", 68, 880, (255, 244, 204), (255, 192, 92)))
        self.hero_slab = pil_to_lin_rgba(build_crystal_face_pil(
            740, 380, (20, 30, 54), (255, 218, 132),
            lambda im, d: (
                draw_centered_text(d, 370, 52, "OMNI", 104, (255, 240, 192, 255), weight=900),
                draw_centered_text(d, 370, 182, "VIDEO PUBLISHER", 46, (238, 246, 255, 250), weight=840),
                d.rounded_rectangle((140, 258, 600, 263), radius=2, fill=(255, 214, 130, 190)),
                draw_centered_text(d, 370, 286, "通用开源 Skill  ·  5 大平台一键直发", 30, (186, 222, 255, 240), weight=720),
            ),
            radius=48,
        ))
        self.in_mp4_slab = pil_to_lin_rgba(build_crystal_face_pil(
            320, 240, (18, 48, 82), (132, 210, 255),
            lambda im, d: (
                draw_centered_text(d, 160, 42, "MP4", 74, (176, 232, 255, 255), weight=900),
                draw_centered_text(d, 160, 146, "任意本地视频", 30, (232, 244, 255, 235), weight=700),
            ),
            radius=38,
        ))
        self.in_md_slab = pil_to_lin_rgba(build_crystal_face_pil(
            320, 240, (70, 46, 16), (255, 218, 128),
            lambda im, d: (
                draw_centered_text(d, 160, 42, "MD", 74, (255, 232, 166, 255), weight=900),
                draw_centered_text(d, 160, 146, "一份通用文案", 30, (255, 244, 220, 235), weight=700),
            ),
            radius=38,
        ))
        self.b2_mcp_pill = pil_to_lin_rgba(
            pil_pill("chrome-devtools MCP  --autoConnect", size=28, weight=780, fg=(156, 250, 208),
                     bg=(8, 32, 24, 232), border=(72, 238, 168, 190), pad_x=28, pad_y=14, dot_col=(72, 248, 168))
        )
        self.b2_mcp_sub = pil_to_lin_rgba(
            pil_text_block("0 API 密钥  ·  零重复登录  ·  直连你已登录的 Chrome", 28, 680, (214, 228, 248, 238), max_w=920)
        )

        # BEAT 3
        self.b3_title = pil_to_lin_rgba(render_metallic_text_pil("五大平台原生规则 · 自动适配", 58, 880, (255, 255, 255), (176, 212, 255)))
        self.b3_core_slab = pil_to_lin_rgba(build_crystal_face_pil(
            360, 190, (72, 48, 16), (255, 224, 138),
            lambda im, d: (
                draw_centered_text(d, 180, 24, "OMNI", 68, (255, 242, 196, 255), weight=900),
                draw_centered_text(d, 180, 114, "MP4  +  COPY.MD", 28, (255, 234, 186, 235), weight=740),
            ),
            radius=34,
        ))
        self.b3_cards = []
        for p in PLATFORMS:
            cw, ch = 890, 146
            im = Image.new("RGBA", (cw, ch), (0, 0, 0, 0))
            d = ImageDraw.Draw(im)
            r, g, b = p["rgb"]
            d.rounded_rectangle((50, 34, 164, 110), radius=20, fill=(int(r * 0.24), int(g * 0.24), int(b * 0.24), 242), outline=(r, g, b, 230), width=2)
            draw_centered_text(d, 107, 50, p["badge"], 32, (255, 255, 255, 255), weight=880)
            f_name = get_font(38, 840)
            d.text((190, 22), p["name"], font=f_name, fill=(252, 254, 255, 255))
            nw, _ = text_size(d, p["name"], f_name)
            d.text((208 + nw, 35), p["en"], font=get_font(23, 680), fill=(r, g, b, 235))
            d.text((190, 82), p["spec"], font=get_font(25, 640), fill=(220, 232, 248, 242))
            self.b3_cards.append(pil_to_lin_rgba(im))

        # BEAT 4
        self.b4_title = pil_to_lin_rgba(render_metallic_text_pil("全自动上传引擎 · 工程级防护", 56, 880, (255, 255, 255), (146, 238, 212)))
        self.b4_hdr = pil_to_lin_rgba(pil_text_block("OMNI AUTONOMOUS PIPELINE  ·  prepare_package.py → Chrome MCP", 24, 720, (148, 224, 255, 238), max_w=880))
        self.b4_names = [pil_to_lin_rgba(pil_text_block(p["name"], 30, 820, (248, 250, 255, 255), max_w=220, align_center=False)) for p in PLATFORMS]
        self.b4_specs = [pil_to_lin_rgba(pil_text_block(p["short_spec"], 22, 640, (186, 208, 234, 225), max_w=340, align_center=False)) for p in PLATFORMS]
        self.b4_verified = pil_to_lin_rgba(
            pil_pill("✓ VERIFIED", size=22, weight=840, fg=(134, 255, 198), bg=(10, 52, 34, 240), border=(64, 245, 168, 220), pad_x=16, pad_y=6)
        )
        self.b4_uploading = pil_to_lin_rgba(
            pil_pill("UPLOADING", size=20, weight=780, fg=(255, 226, 144), bg=(48, 34, 10, 235), border=(255, 196, 92, 190), pad_x=14, pad_y=6)
        )
        guards = [
            ("ffprobe 自动预检", "编码 / 时长 / 分辨率 / Shorts"),
            ("单通道上传锁", "严格串行 · 零并发冲突死锁"),
            ("三比例智能封面", "自动补全 3:4 · 4:3 · 16:9"),
            ("发布后截图复检", "逐页目视核验 · 告别黑屏封面"),
        ]
        self.b4_guards = []
        for gt, gs in guards:
            im = Image.new("RGBA", (432, 122), (0, 0, 0, 0))
            d = ImageDraw.Draw(im)
            d.text((38, 22), f"✓  {gt}", font=get_font(28, 820), fill=(148, 255, 208, 255))
            d.text((38, 68), gs, font=get_font(22, 620), fill=(210, 226, 244, 235))
            self.b4_guards.append(pil_to_lin_rgba(im))

        # BEAT 5
        self.b5_title = pil_to_lin_rgba(render_metallic_text_pil("为 AI 创作者而生的开源标准", 56, 880, (255, 248, 228), (255, 202, 118)))
        self.b5_n5 = pil_to_lin_rgba(render_metallic_text_pil("5 大平台", 104, 900, (255, 248, 212), (255, 188, 78)))
        self.b5_s5 = pil_to_lin_rgba(pil_text_block("小红书  ·  B站  ·  抖音  ·  X  ·  YouTube  全打通", 30, 740, (234, 242, 255, 246), max_w=860))
        self.b5_n1 = pil_to_lin_rgba(render_metallic_text_pil("1 句指令", 72, 900, (240, 248, 255), (124, 198, 255)))
        self.b5_s1 = pil_to_lin_rgba(pil_text_block("告别 30 分钟机械点选", 26, 680, (214, 230, 250, 240), max_w=400))
        self.b5_n0 = pil_to_lin_rgba(render_metallic_text_pil("0 密钥配置", 72, 900, (232, 255, 244), (92, 242, 178)))
        self.b5_s0 = pil_to_lin_rgba(pil_text_block("复用已登录 Chrome", 26, 680, (214, 246, 232, 240), max_w=400))
        self.b5_agents = pil_to_lin_rgba(
            pil_pill("Antigravity  ·  Claude Code  ·  Codex  ·  Gemini CLI", size=26, weight=760,
                     fg=(244, 248, 255), bg=(12, 18, 34, 232), border=(130, 182, 255, 180), pad_x=30, pad_y=14)
        )

        # BEAT 6
        self.b6_slab = pil_to_lin_rgba(build_crystal_face_pil(
            620, 280, (20, 30, 54), (255, 224, 140),
            lambda im, d: (
                draw_centered_text(d, 310, 38, "OMNI", 98, (255, 240, 192, 255), weight=900),
                draw_centered_text(d, 310, 162, "VIDEO PUBLISHER", 42, (234, 244, 255, 248), weight=840),
            ),
            radius=44,
        ))
        self.b6_s1 = pil_to_lin_rgba(render_metallic_text_pil("把创作交给灵感", 74, 880, (255, 255, 255), (190, 218, 255)))
        self.b6_s2 = pil_to_lin_rgba(render_metallic_text_pil("把发布交给 Skill", 74, 880, (255, 244, 200), (255, 190, 84)))
        self.b6_repo = pil_to_lin_rgba(
            pil_pill("omni-video-publisher  ·  MIT Open Source", size=28, weight=780,
                     fg=(255, 234, 172), bg=(24, 18, 10, 235), border=(255, 206, 112, 190), pad_x=30, pad_y=14, dot_col=(72, 248, 168))
        )
        self.b6_credit = pil_to_lin_rgba(
            pil_text_block("Music: 'Signal to Noise' by Scott Buckley (CC BY 4.0)", 22, 580, (172, 186, 210, 215), max_w=880)
        )


def render_frame(eng: KeynoteEngineCV, A: PromoAssets, t: float) -> np.ndarray:
    beats = A.tl["beats"]
    b_idx = 0
    for i, b in enumerate(beats):
        if t >= b["scene_start"]:
            b_idx = i
    b = beats[b_idx]
    b_id = b["id"]
    b_dur = max(0.2, b["scene_end"] - b["scene_start"])
    lt = max(0.0, t - b["scene_start"])
    u = min(1.0, lt / b_dur)
    env_in = ease_out_cubic(min(1.0, lt / 0.34))
    env_out = 1.0 if b_idx == 5 else (1.0 - smoothstep(b_dur - 0.22, b_dur, lt))
    env = env_in * env_out

    accents = [
        (0.56, 0.14, 0.24),
        (0.22, 0.44, 0.94),
        (0.18, 0.50, 0.90),
        (0.10, 0.58, 0.48),
        (0.36, 0.34, 0.84),
        (0.26, 0.42, 0.88),
    ]
    warmths = [0.22, 0.46, 0.34, 0.22, 0.48, 0.54]
    eng.render_keynote_bg(t, accent=accents[b_idx], warmth=warmths[b_idx])

    if b_id == "hook":
        eng.add_studio_flare(W * 0.5, 900, 400, 320, (0.95, 0.20, 0.28), intensity=0.18 * env)
        eng.blit_centered(A.b1_title, W * 0.5, 286 + (1.0 - env_in) * 26, env)
        eng.blit_centered(A.b1_sub, W * 0.5, 384 + (1.0 - env_in) * 18, env * smoothstep(0.14, 0.52, lt))

        cam = Camera3D(W * 0.5, 905, dist=1340, focal=1340, yaw_deg=-10.0 + 18.0 * u, pitch_deg=14.0 + 3.2 * math.sin(lt * 1.6))
        shatter = smoothstep(b_dur - 0.52, b_dur, lt)
        offsets = [(-276, -242, 10), (268, -206, 35), (-254, 128, 60), (264, 152, 25), (0, -34, 100)]
        for i, (ox, oy, oz) in enumerate(offsets):
            pop = ease_out_back(min(1.0, max(0.0, (lt - i * 0.13) / 0.40)))
            jx = math.sin(lt * (11.0 + i * 2.1) + i) * (5.0 + 14.0 * shatter)
            jy = math.cos(lt * (9.5 + i * 1.8) + i) * 4.5
            cx = ox * (1.0 + shatter * 1.35) + jx
            cy = oy * (1.0 + shatter * 1.15) + jy
            cz = oz + 16.0 * math.sin(lt * 2.2 + i * 1.3) + shatter * 170.0
            flip = math.radians(-14 + i * 7) + shatter * 0.65 * (1 if i % 2 == 0 else -1)
            sc = tuple(c / 255.0 for c in PLATFORMS[i]["side"])
            eng.draw_3d_slab(cam, cx, cy, cz, 118 * pop, 118 * pop, 22.0, flip, A.plat_slabs[i], sc, PLATFORMS[i]["lin"], 0.30, pop * env)
            u2, v2, _ = cam.project(cx, cy + 142, cz + 25)
            p_in = smoothstep(0.36 + i * 0.20, 0.74 + i * 0.20, lt) * env
            eng.blit_centered(A.err_pills[i], max(195, min(W - 195, u2)), v2, p_in)
        if shatter > 0.05:
            eng.draw_shockwave(W * 0.5, 905, 60 + shatter * 760, 22, (1.00, 0.84, 0.46), (1.0 - shatter) * 0.85)
        eng.add_reflection(1100, 1290, 1300, 130, 0.12)

    elif b_id == "hero":
        burst = max(0.0, 1.0 - lt / 0.85)
        if burst > 0.01:
            eng.draw_shockwave(W * 0.5, 745, 80 + (1.0 - burst) * 680, 24, (1.00, 0.84, 0.46), burst * 0.85)
            eng.add_studio_flare(W * 0.5, 745, 360, 320, (1.00, 0.88, 0.62), intensity=burst * 0.40)
        eng.add_studio_flare(W * 0.5, 745, 420, 240, (0.34, 0.66, 1.00), intensity=0.22 * env)
        eng.blit_centered(A.b2_eyebrow, W * 0.5, 220 + (1.0 - env_in) * 18, env)
        eng.blit_centered(A.b2_title_a, W * 0.5, 315 + (1.0 - env_in) * 24, env)
        eng.blit_centered(A.b2_title_b, W * 0.5, 408 + (1.0 - env_in) * 24, env * smoothstep(0.16, 0.52, lt))

        cam = Camera3D(W * 0.5, 760, dist=1380, focal=1380, yaw_deg=math.sin(lt * 0.85) * 9.0, pitch_deg=11.0 + math.cos(lt * 0.7) * 2.5)
        pop_m = ease_out_back(min(1.0, lt / 0.56))
        eng.draw_3d_slab(cam, 0, 0, 28 + 9.0 * math.sin(lt * 1.9), 345 * pop_m, 174 * pop_m, 30.0,
                         math.radians(math.sin(lt * 0.9) * 8.0), A.hero_slab, (0.16, 0.13, 0.06), (0.45, 0.75, 1.00), 0.42, env)
        eng.draw_3d_frame(cam, -368, -198, 368, 198, z=44, color=(1.00, 0.85, 0.48),
                          progress=ease_out_cubic(min(1.0, lt / 0.82)), t=t, alpha=env * 0.88, width=2.8)

        in_p = ease_out_cubic(min(1.0, max(0.0, (lt - 0.60) / 0.55)))
        if in_p > 0.01:
            cam_in = Camera3D(W * 0.5, 1142, dist=1360, focal=1360, yaw_deg=math.sin(lt * 0.7) * 5.0, pitch_deg=13.0)
            for idx_in, (ix, slab, sc, gc) in enumerate([
                (-215, A.in_mp4_slab, (0.04, 0.10, 0.18), (0.34, 0.74, 1.00)),
                (215, A.in_md_slab, (0.15, 0.10, 0.03), (1.00, 0.80, 0.36)),
            ]):
                cz_i = 20.0 * in_p + 8.0 * math.sin(lt * 2.5 + idx_in * 2.0)
                eng.draw_3d_slab(cam_in, ix, 0, cz_i, 126 * in_p, 92 * in_p, 20.0, math.radians(-6 if idx_in == 0 else 6),
                                 slab, sc, gc, 0.34, in_p * env)
                u_s, v_s, _ = cam_in.project(ix, -92, cz_i)
                ctrl = (W * 0.5 + ix * 0.36, 985.0)
                beam_p = smoothstep(0.90, 1.55, lt)
                eng.draw_bezier_glow((u_s, v_s), ctrl, (W * 0.5 + ix * 0.18, 932), gc, progress=beam_p, width=3.4, alpha=0.88 * env)
                if beam_p > 0.85:
                    ph = (lt * 1.15 + idx_in * 0.5) % 1.0
                    px = (1 - ph) ** 2 * u_s + 2 * (1 - ph) * ph * ctrl[0] + ph ** 2 * (W * 0.5 + ix * 0.18)
                    py = (1 - ph) ** 2 * v_s + 2 * (1 - ph) * ph * ctrl[1] + ph ** 2 * 932.0
                    eng.add_studio_flare(px, py, 22, 22, (1.0, 0.98, 0.92), intensity=0.76 * env)

        mcp_p = smoothstep(1.35, 1.95, lt) * env
        eng.blit_centered(A.b2_mcp_pill, W * 0.5, 1345 + (1.0 - mcp_p) * 18, mcp_p)
        eng.blit_centered(A.b2_mcp_sub, W * 0.5, 1426 + (1.0 - mcp_p) * 14, mcp_p)
        eng.add_reflection(860, 1020, 1028, 120, 0.11)

    elif b_id == "fanout":
        eng.blit_centered(A.b3_title, W * 0.5, 224 + (1.0 - env_in) * 20, env)
        cam_c = Camera3D(W * 0.5, 396, dist=1340, focal=1340, yaw_deg=math.sin(lt * 1.1) * 9.0, pitch_deg=13.0)
        c_pop = ease_out_back(min(1.0, lt / 0.45))
        eng.draw_3d_slab(cam_c, 0, 0, 24, 162 * c_pop, 84 * c_pop, 20.0, math.radians(math.sin(lt * 1.2) * 9.0),
                         A.b3_core_slab, (0.16, 0.11, 0.03), (1.00, 0.80, 0.36), 0.48, env)
        eng.draw_3d_frame(cam_c, -176, -98, 176, 98, z=32, color=(1.00, 0.85, 0.48), progress=1.0, t=t, alpha=env * 0.82, width=2.4)
        eng.add_studio_flare(W * 0.5, 396, 240, 125, (1.00, 0.80, 0.36), intensity=0.18 * env)

        active_f = (lt - 0.55) / max(0.5, (b_dur - 1.0) / 5.0)
        card_x0, card_x1 = 95.0, W - 95.0
        card_h, gap_y, start_y = 146.0, 24.0, 568.0
        src_pt = (W * 0.5, 488.0)

        for i, p in enumerate(PLATFORMS):
            cy = start_y + i * (card_h + gap_y) + card_h * 0.5
            reveal = smoothstep(0.16 + i * 0.36, 0.58 + i * 0.36, lt)
            if reveal <= 0.01:
                continue
            side = -1 if i % 2 == 0 else 1
            dst_pt = (card_x0 + 8 if side < 0 else card_x1 - 8, cy)
            ctrl_pt = (W * 0.5 + side * (360 + i * 32), 495.0 + i * 105.0)
            is_hi = max(0.0, 1.0 - abs(active_f - (i + 0.5)) * 1.15)
            eng.draw_bezier_glow(src_pt, ctrl_pt, dst_pt, p["lin"], progress=reveal, width=2.8 + 2.0 * is_hi, alpha=(0.55 + 0.42 * is_hi) * env)
            if reveal > 0.85:
                ph = (lt * 0.95 + i * 0.21) % 1.0
                px = (1 - ph) ** 2 * src_pt[0] + 2 * (1 - ph) * ph * ctrl_pt[0] + ph ** 2 * dst_pt[0]
                py = (1 - ph) ** 2 * src_pt[1] + 2 * (1 - ph) * ph * ctrl_pt[1] + ph ** 2 * dst_pt[1]
                eng.add_studio_flare(px, py, 18, 18, (1.0, 0.98, 0.95), intensity=(0.55 + 0.35 * is_hi) * env)

        for i, p in enumerate(PLATFORMS):
            y0 = start_y + i * (card_h + gap_y)
            y1 = y0 + card_h
            reveal = ease_out_quint(min(1.0, max(0.0, (lt - (0.26 + i * 0.34)) / 0.46)))
            if reveal <= 0.01:
                continue
            is_hi = max(0.0, 1.0 - abs(active_f - (i + 0.5)) * 1.15)
            sx = (1.0 - reveal) * (-56.0 if i % 2 == 0 else 56.0)
            cx0, cx1 = card_x0 + sx, card_x1 + sx
            if is_hi > 0.05:
                eng.add_studio_flare(W * 0.5, (y0 + y1) * 0.5, 420, 88, p["lin"], intensity=0.20 * is_hi * env)
            eng.draw_vision_glass(
                cx0, y0, cx1, y1, radius=26.0,
                tint=(0.028 + 0.030 * is_hi * p["lin"][0], 0.034 + 0.030 * is_hi * p["lin"][1], 0.056 + 0.030 * is_hi * p["lin"][2]),
                tint_alpha=0.86,
                rim_col=p["lin"] if is_hi > 0.25 else (0.78, 0.86, 1.00),
                rim_alpha=0.38 + 0.46 * is_hi,
                accent_bar_col=p["lin"],
                card_alpha=reveal * env,
            )
            eng.composite(A.b3_cards[i], int(round(cx0)), int(round(y0)), opacity=reveal * env)

    elif b_id == "cockpit":
        eng.blit_centered(A.b4_title, W * 0.5, 232 + (1.0 - env_in) * 20, env)
        eng.add_studio_flare(W * 0.5, 650, 420, 320, (0.16, 0.72, 0.62), intensity=0.17 * env)

        cx0, cy0, cx1, cy1 = 82.0, 315.0, W - 82.0, 1020.0
        eng.draw_vision_glass(cx0, cy0, cx1, cy1, radius=32.0, tint=(0.022, 0.034, 0.054), tint_alpha=0.88,
                              rim_col=(0.56, 0.94, 0.84), rim_alpha=0.44, card_alpha=env)
        cam_f = Camera3D(W * 0.5, 668, dist=1400, focal=1400, yaw_deg=0.0, pitch_deg=0.0)
        eng.draw_3d_frame(cam_f, -(W * 0.5 - cx0), -(668 - cy0), (W * 0.5 - cx0), (cy1 - 668), z=0.0,
                          color=(0.38, 0.92, 0.78), progress=ease_out_cubic(min(1.0, lt / 0.72)), t=t, alpha=env * 0.76, width=2.4)
        eng.blit_centered(A.b4_hdr, W * 0.5, cy0 + 46, env)
        eng.draw_solid_bar(cx0 + 36, cy0 + 78, cx1 - 36, cy0 + 80, (0.38, 0.54, 0.72), alpha=0.38 * env)

        for i, p in enumerate(PLATFORMS):
            ry = cy0 + 112 + i * 116
            prog = ease_in_out_cubic(min(1.0, max(0.0, (lt - 0.12 - i * 0.22) / 1.25)))
            done = prog >= 0.995
            eng.composite(A.b4_names[i], int(cx0 + 40), int(ry - 6), opacity=env)
            eng.composite(A.b4_specs[i], int(cx0 + 258), int(ry + 2), opacity=env)

            bx0, bx1 = cx0 + 44, cx1 - 215
            by0, by1 = ry + 48, ry + 64
            eng.draw_solid_bar(bx0, by0, bx1, by1, (0.12, 0.16, 0.24), alpha=0.88 * env)
            fx = bx0 + (bx1 - bx0) * prog
            bcol = (0.28, 0.96, 0.66) if done else p["lin"]
            if fx > bx0 + 2:
                eng.draw_solid_bar(bx0, by0, fx, by1, bcol, alpha=0.96 * env)
                eng.add_studio_flare(fx, (by0 + by1) * 0.5, 24, 14, bcol, intensity=(0.58 if not done else 0.30) * env)
            eng.blit_centered(A.b4_verified if done else A.b4_uploading, cx1 - 114, ry + 42, env)

        for gi in range(4):
            gp = ease_out_back(min(1.0, max(0.0, (lt - (0.55 + gi * 0.34)) / 0.42)))
            if gp <= 0.01:
                continue
            col_i, row_i = gi % 2, gi // 2
            gx0 = 82.0 + col_i * 468.0
            gy0 = 1072.0 + row_i * 150.0 + (1.0 - gp) * 24.0
            eng.draw_vision_glass(gx0, gy0, gx0 + 448.0, gy0 + 126.0, radius=24.0,
                                  tint=(0.024, 0.044, 0.056), tint_alpha=0.86,
                                  rim_col=(0.42, 0.94, 0.78), rim_alpha=0.42,
                                  accent_bar_col=(0.30, 0.94, 0.72), card_alpha=gp * env)
            eng.composite(A.b4_guards[gi], int(gx0 + 10), int(gy0 + 2), opacity=gp * env)

    elif b_id == "bento":
        eng.blit_centered(A.b5_title, W * 0.5, 240 + (1.0 - env_in) * 22, env)
        eng.add_studio_flare(W * 0.5, 580, 440, 280, (0.98, 0.76, 0.34), intensity=0.18 * env)
        eng.add_studio_flare(310, 1020, 300, 240, (0.34, 0.72, 1.00), intensity=0.16 * env)
        eng.add_studio_flare(770, 1020, 300, 240, (0.28, 0.92, 0.68), intensity=0.16 * env)

        p1 = ease_out_back(min(1.0, lt / 0.50))
        y1_o = (1.0 - p1) * 38.0
        eng.draw_vision_glass(86, 360 + y1_o, W - 86, 750 + y1_o, radius=36.0,
                              tint=(0.038, 0.032, 0.024), tint_alpha=0.88,
                              rim_col=(1.00, 0.84, 0.48), rim_alpha=0.58, card_alpha=p1 * env)
        eng.blit_centered(A.b5_n5, W * 0.5, 512 + y1_o, p1 * env)
        eng.blit_centered(A.b5_s5, W * 0.5, 650 + y1_o, p1 * env)

        p2 = ease_out_back(min(1.0, max(0.0, (lt - 0.50) / 0.48)))
        if p2 > 0.01:
            y2_o = (1.0 - p2) * 38.0
            eng.draw_vision_glass(86, 790 + y2_o, 522, 1170 + y2_o, radius=34.0,
                                  tint=(0.022, 0.036, 0.068), tint_alpha=0.88,
                                  rim_col=(0.54, 0.84, 1.00), rim_alpha=0.54, card_alpha=p2 * env)
            eng.blit_centered(A.b5_n1, 304, 940 + y2_o, p2 * env)
            eng.blit_centered(A.b5_s1, 304, 1072 + y2_o, p2 * env)

        p3 = ease_out_back(min(1.0, max(0.0, (lt - 1.02) / 0.48)))
        if p3 > 0.01:
            y3_o = (1.0 - p3) * 38.0
            eng.draw_vision_glass(558, 790 + y3_o, W - 86, 1170 + y3_o, radius=34.0,
                                  tint=(0.020, 0.052, 0.042), tint_alpha=0.88,
                                  rim_col=(0.48, 0.98, 0.80), rim_alpha=0.54, card_alpha=p3 * env)
            eng.blit_centered(A.b5_n0, 776, 940 + y3_o, p3 * env)
            eng.blit_centered(A.b5_s0, 776, 1072 + y3_o, p3 * env)

        pa = smoothstep(1.45, 1.95, lt) * env
        eng.blit_centered(A.b5_agents, W * 0.5, 1300 + (1.0 - pa) * 18, pa)
        eng.add_reflection(1040, 1170, 1178, 115, 0.11)

    else:  # outro
        burst = max(0.0, 1.0 - lt / 0.88)
        if burst > 0.01:
            eng.draw_shockwave(W * 0.5, 645, 70 + (1.0 - burst) * 620, 22, (1.00, 0.86, 0.52), burst * 0.78)
        eng.add_studio_flare(W * 0.5, 640, 440, 280, (0.98, 0.78, 0.38), intensity=0.22 * env_in)
        eng.add_studio_flare(W * 0.5, 680, 480, 240, (0.34, 0.64, 1.00), intensity=0.16 * env_in)

        cam_e = Camera3D(W * 0.5, 640, dist=1360, focal=1360, yaw_deg=math.sin(lt * 0.9) * 10.0, pitch_deg=10.0)
        ep = ease_out_back(min(1.0, lt / 0.52))
        eng.draw_3d_slab(cam_e, 0, 0, 30 + 8.0 * math.sin(lt * 1.8), 296 * ep, 134 * ep, 28.0,
                         math.radians(math.sin(lt * 1.1) * 9.0), A.b6_slab, (0.18, 0.14, 0.06), (1.00, 0.78, 0.36), 0.46, env_in)
        eng.draw_3d_frame(cam_e, -316, -154, 316, 154, z=44, color=(1.00, 0.86, 0.50),
                          progress=ease_out_cubic(min(1.0, lt / 0.68)), t=t, alpha=env_in * 0.90, width=2.8)
        eng.add_reflection(740, 880, 892, 125, 0.12)

        p_s1 = smoothstep(0.16, 0.58, lt)
        p_s2 = smoothstep(0.48, 0.96, lt)
        p_r = smoothstep(0.85, 1.32, lt)
        eng.blit_centered(A.b6_s1, W * 0.5, 1055 + (1.0 - p_s1) * 22, p_s1)
        eng.blit_centered(A.b6_s2, W * 0.5, 1154 + (1.0 - p_s2) * 22, p_s2)
        eng.blit_centered(A.b6_repo, W * 0.5, 1296 + (1.0 - p_r) * 16, p_r)
        eng.blit_centered(A.b6_credit, W * 0.5, 1388, p_r * 0.92)

    eng.blit_centered(A.hud_pill, W * 0.5 - 66, 108, 0.96)
    eng.blit_centered(A.beat_badges[b_idx], W - 122, 108, 0.96)

    for s0, s1, ctex, cw in A.captions:
        if s0 - 0.08 <= t <= s1 + 0.14:
            ca = max(0.0, min(1.0, (t - (s0 - 0.08)) / 0.14) * min(1.0, ((s1 + 0.14) - t) / 0.14))
            pw = max(cw + 64, 460)
            eng.draw_vision_glass(W * 0.5 - pw * 0.5, 1550, W * 0.5 + pw * 0.5, 1648,
                                  radius=24.0, tint=(0.020, 0.028, 0.048), tint_alpha=0.86,
                                  rim_col=(0.82, 0.88, 1.00), rim_alpha=0.38, card_alpha=ca)
            eng.blit_centered(ctex, W * 0.5, 1599, ca)
            break

    bx0, bx1, gap = 104.0, W - 104.0, 12.0
    sw = (bx1 - bx0 - gap * 5.0) / 6.0
    for si, sb in enumerate(beats):
        sx0 = bx0 + si * (sw + gap)
        eng.draw_solid_bar(sx0, 1726, sx0 + sw, 1732, (0.28, 0.34, 0.44), 0.45)
        if t >= sb["scene_end"]:
            eng.draw_solid_bar(sx0, 1726, sx0 + sw, 1732, (1.00, 0.84, 0.46), 0.92)
        elif t > sb["scene_start"]:
            frac = (t - sb["scene_start"]) / max(0.1, sb["scene_end"] - sb["scene_start"])
            eng.draw_solid_bar(sx0, 1726, sx0 + sw * frac, 1732, (0.52, 0.86, 1.00), 0.98)

    if t > TOTAL_DUR - 0.35:
        eng.canvas *= max(0.0, (TOTAL_DUR - t) / 0.35)

    return eng.postprocess_to_rgb8()


def render_custom_covers():
    specs = [
        ("cover-3x4.jpg", 1080, 1440, "vertical"),
        ("cover-4x3.jpg", 1440, 1080, "classic"),
        ("cover-16x9.jpg", 1920, 1080, "wide"),
    ]
    for fname, cw, ch, mode in specs:
        eng = KeynoteEngineCV(cw, ch)
        eng.render_keynote_bg(12.4, accent=(0.20, 0.44, 0.92), warmth=0.46)
        eng.add_studio_flare(cw * 0.5, ch * 0.45, cw * 0.40, ch * 0.26, (0.98, 0.78, 0.38), 0.20)
        eng.add_studio_flare(cw * 0.5, ch * 0.64, cw * 0.42, ch * 0.24, (0.28, 0.66, 1.00), 0.16)

        cam_cy = ch * (0.50 if mode == "vertical" else 0.55)
        cam = Camera3D(cw * 0.5, cam_cy, dist=1380, focal=1380, yaw_deg=-7.0, pitch_deg=11.0)
        m_hw = 335 if mode == "vertical" else (420 if mode == "classic" else 480)
        m_hh = 152 if mode == "vertical" else 156

        slab = pil_to_lin_rgba(build_crystal_face_pil(
            760, 350, (18, 28, 52), (255, 222, 138),
            lambda im, d: (
                draw_centered_text(d, 380, 42, "OMNI", 100, (255, 240, 192, 255), weight=900),
                draw_centered_text(d, 380, 166, "VIDEO PUBLISHER", 46, (238, 246, 255, 250), weight=840),
                d.rounded_rectangle((165, 236, 595, 240), radius=2, fill=(255, 214, 130, 190)),
                draw_centered_text(d, 380, 260, "CHROME MCP  ·  0 API KEYS", 28, (148, 248, 208, 245), weight=780),
            ),
            radius=48,
        ))
        eng.draw_3d_slab(cam, 0, 0, 26, m_hw, m_hh, 28.0, math.radians(-6), slab, (0.18, 0.14, 0.06), (0.45, 0.76, 1.00), 0.46, 1.0)
        eng.draw_3d_frame(cam, -(m_hw + 22), -(m_hh + 20), m_hw + 22, m_hh + 20, z=40, color=(1.00, 0.86, 0.50), progress=1.0, t=2.1, alpha=0.88, width=3.0)

        pill_y = ch * (0.765 if mode == "vertical" else 0.825)
        spread = cw * (0.40 if mode == "vertical" else 0.39)
        xs = np.linspace(cw * 0.5 - spread, cw * 0.5 + spread, 5)
        for i, p in enumerate(PLATFORMS):
            tx = float(xs[i])
            eng.draw_bezier_glow((cw * 0.5, cam_cy + m_hh * 0.85), ((cw * 0.5 + tx) * 0.5, (cam_cy + m_hh * 0.85 + pill_y) * 0.52),
                                 (tx, pill_y - 30), p["lin"], progress=1.0, width=3.6, alpha=0.90)
            r, g, b = p["rgb"]
            pp = pil_to_lin_rgba(
                pil_pill(p["name"], size=26 if mode == "vertical" else 34, weight=840,
                         fg=(255, 255, 255), bg=(int(r * 0.24), int(g * 0.24), int(b * 0.24), 240),
                         border=(r, g, b, 240), pad_x=18 if mode == "vertical" else 28, pad_y=12)
            )
            eng.blit_centered(pp, tx, pill_y, 1.0)

        top_b = pil_to_lin_rgba(
            pil_pill("OPEN-SOURCE AI AGENT SKILL  ·  0 API 密钥", size=24 if mode == "vertical" else 26, weight=800,
                     fg=(255, 228, 152), bg=(26, 20, 10, 228), border=(255, 206, 112, 190), pad_x=26, pad_y=10, dot_col=(68, 248, 168))
        )
        eng.blit_centered(top_b, cw * 0.5, ch * (0.095 if mode == "vertical" else 0.105), 1.0)

        h1_sz = 88 if mode == "vertical" else (86 if mode == "classic" else 96)
        h2_sz = 54 if mode == "vertical" else 52
        h1 = pil_to_lin_rgba(render_metallic_text_pil("1个视频 自动发5平台", h1_sz, 900, (255, 255, 255), (255, 204, 102), max_w=int(cw * 0.90)))
        h2 = pil_to_lin_rgba(render_metallic_text_pil("一份视频 + 一份文案 · 一句话全网发布", h2_sz, 820, (238, 246, 255), (160, 206, 255), max_w=int(cw * 0.90)))
        eng.blit_centered(h1, cw * 0.5, ch * (0.205 if mode == "vertical" else 0.220), 1.0)
        eng.blit_centered(h2, cw * 0.5, ch * (0.295 if mode == "vertical" else 0.320), 1.0)

        foot = pil_to_lin_rgba(
            pil_pill("Antigravity  ·  Claude Code  ·  Codex  ·  Gemini CLI 通用", size=24 if mode == "vertical" else 26, weight=760,
                     fg=(232, 242, 255), bg=(10, 16, 30, 228), border=(112, 168, 255, 165), pad_x=28, pad_y=12)
        )
        eng.blit_centered(foot, cw * 0.5, ch * (0.895 if mode == "vertical" else 0.935), 1.0)

        out_p = ROOT / fname
        Image.fromarray(eng.postprocess_to_rgb8()).save(str(out_p), quality=94, optimize=True)
        print(f"Rendered cover: {out_p} ({cw}x{ch}, {out_p.stat().st_size / 1024:.1f} KB)")


def render_preview(eng: KeynoteEngineCV, A: PromoAssets):
    beats = A.tl["beats"]
    picks = [
        (0, 0.30), (0, 0.72), (0, 0.94),
        (1, 0.25), (1, 0.62), (1, 0.88),
        (2, 0.20), (2, 0.52), (2, 0.84),
        (3, 0.35), (3, 0.78),
        (4, 0.30), (4, 0.78),
        (5, 0.32), (5, 0.65), (5, 0.88),
    ]
    tw, th = 360, 640
    sheet = Image.new("RGB", (tw * 4, th * 4), (4, 6, 12))
    d = ImageDraw.Draw(sheet)
    t0 = time.perf_counter()
    for idx, (bi, frac) in enumerate(picks):
        b = beats[bi]
        ts = b["scene_start"] + frac * (b["scene_end"] - b["scene_start"])
        rgb = render_frame(eng, A, ts)
        im = Image.fromarray(rgb).resize((tw, th), Image.Resampling.LANCZOS)
        r, c = divmod(idx, 4)
        sheet.paste(im, (c * tw, r * th))
        d.rectangle((c * tw + 8, r * th + 8, c * tw + 138, r * th + 38), fill=(0, 0, 0))
        d.text((c * tw + 14, r * th + 12), f"#{idx+1:02d} {ts:5.2f}s", fill=(255, 224, 140), font=get_font(18, 700))
    dt = time.perf_counter() - t0
    out_sheet = ROOT / "review_sheet.jpg"
    sheet.save(str(out_sheet), quality=92)
    print(f"Saved 16-panel review sheet: {out_sheet} ({dt:.2f}s for 16 frames = {16/max(0.01,dt):.1f} fps)")


def _render_chunk_worker(chunk_id: int, f_start: int, f_end: int, chunk_mp4: str, timeline_path: str) -> str:
    import gc
    cv2.setNumThreads(6)
    tl = json.loads(Path(timeline_path).read_text(encoding="utf-8"))
    eng = KeynoteEngineCV(W, H)
    A = PromoAssets(tl)
    ff = imageio_ffmpeg.get_ffmpeg_exe()
    log_p = Path(chunk_mp4).with_suffix(".log")
    cmd = [
        ff, "-y", "-loglevel", "warning",
        "-f", "rawvideo", "-vcodec", "rawvideo", "-pix_fmt", "rgb24",
        "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
        "-c:v", "libx264", "-preset", "veryfast", "-crf", "17",
        "-x264-params", "rc-lookahead=15",
        "-profile:v", "high", "-pix_fmt", "yuv420p",
        "-color_primaries", "bt709", "-color_trc", "bt709", "-colorspace", "bt709",
        str(chunk_mp4),
    ]
    t0 = time.perf_counter()
    with open(log_p, "wb") as lf:
        proc = subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=lf)
        assert proc.stdin is not None
        for f_idx in range(f_start, f_end):
            rgb = render_frame(eng, A, f_idx / float(FPS))
            proc.stdin.write(rgb.tobytes())
            if (f_idx - f_start + 1) % 75 == 0:
                gc.collect()
        proc.stdin.close()
        rc = proc.wait()
    if rc != 0:
        raise RuntimeError(f"Chunk {chunk_id} failed: {log_p.read_text(encoding='utf-8', errors='replace')}")
    dt = time.perf_counter() - t0
    n = f_end - f_start
    return f"Chunk {chunk_id:02d} [{f_start:4d}..{f_end:4d}] done in {dt:5.1f}s ({n/max(0.01,dt):4.1f} fps)"


def _chunk_has_frames(ff: str, path: Path, expected_frames: int) -> bool:
    import re
    if not path.is_file() or path.stat().st_size < 10_000:
        return False
    r = subprocess.run([ff, "-v", "info", "-i", str(path), "-f", "null", "-"], capture_output=True, text=True, encoding="utf-8", errors="replace")
    if r.returncode != 0:
        return False
    matches = re.findall(r"frame=\s*(\d+)", r.stderr)
    return bool(matches and int(matches[-1]) == expected_frames)


def render_full_video_parallel(workers: int = 1):
    tl = json.loads(TIMELINE_PATH.read_text(encoding="utf-8"))
    ff = imageio_ffmpeg.get_ffmpeg_exe()
    wav_path = Path(tl["master_wav"])
    chunks_dir = WORK / "chunks"
    chunks_dir.mkdir(parents=True, exist_ok=True)

    # Split 1800 frames cleanly into 6 balanced chunks (300 frames = 5.0s each)
    num_chunks = 6
    per = TOTAL_FRAMES // num_chunks
    jobs = []
    chunk_files = []
    for k in range(num_chunks):
        s = k * per
        e = TOTAL_FRAMES if k == num_chunks - 1 else (k + 1) * per
        cp = chunks_dir / f"chunk_{k:02d}.mp4"
        chunk_files.append(cp)
        if _chunk_has_frames(ff, cp, e - s):
            print(f"  Chunk {k:02d} [{s:4d}..{e:4d}] already verified ({e - s} frames) -> reusing!", flush=True)
        else:
            jobs.append((k, s, e, str(cp), str(TIMELINE_PATH)))

    t0 = time.perf_counter()
    if jobs:
        print(f"Rendering {len(jobs)} remaining chunk(s) with workers={workers}...", flush=True)
        if workers <= 1:
            for j in jobs:
                print(" ", _render_chunk_worker(*j), flush=True)
        else:
            with concurrent.futures.ProcessPoolExecutor(max_workers=workers) as ex:
                futs = [ex.submit(_render_chunk_worker, *j) for j in jobs]
                for fut in concurrent.futures.as_completed(futs):
                    print(" ", fut.result(), flush=True)
    dt_tot = time.perf_counter() - t0
    print(f"All {TOTAL_FRAMES} frames ready in {dt_tot:.1f}s!", flush=True)

    # Lossless concat + mux master AAC 256k audio
    concat_txt = chunks_dir / "concat.txt"
    concat_txt.write_text("\n".join(f"file '{str(p).replace(chr(92), '/')}'" for p in chunk_files) + "\n", encoding="utf-8")

    final_mp4 = ROOT / "omni-video-publisher_Promo_30s_60fps.mp4"
    share_mp4 = ROOT / "omni-video-publisher_Promo_30s_60fps_Share.mp4"

    subprocess.run([
        ff, "-y", "-loglevel", "warning",
        "-f", "concat", "-safe", "0", "-i", str(concat_txt),
        "-i", str(wav_path),
        "-c:v", "copy", "-c:a", "aac", "-b:a", "256k", "-ar", "48000", "-ac", "2",
        "-shortest", "-movflags", "+faststart",
        str(final_mp4),
    ], check=True)

    subprocess.run([
        ff, "-y", "-loglevel", "warning", "-i", str(final_mp4),
        "-c:v", "libx264", "-preset", "fast", "-crf", "22",
        "-profile:v", "high", "-pix_fmt", "yuv420p",
        "-color_primaries", "bt709", "-color_trc", "bt709", "-colorspace", "bt709",
        "-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-ac", "2",
        "-movflags", "+faststart", str(share_mp4),
    ], check=True)

    chk = subprocess.run(
        [ff, "-v", "info", "-i", str(final_mp4), "-af", "volumedetect", "-f", "null", "-"],
        capture_output=True, text=True, encoding="utf-8", errors="replace",
    )
    if chk.returncode != 0:
        raise RuntimeError(f"Decode QA FAILED:\n{chk.stderr[-1500:]}")
    print(f"\n=== FINAL MP4 QA PASSED ===")
    print(f"  Master: {final_mp4} ({final_mp4.stat().st_size / (1024*1024):.2f} MB)")
    print(f"  Share : {share_mp4} ({share_mp4.stat().st_size / (1024*1024):.2f} MB)")
    for ln in chk.stderr.splitlines():
        if any(k in ln for k in ("Duration:", "Stream #0:", "mean_volume:", "max_volume:")):
            print(" ", ln.strip())


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--preview", action="store_true")
    ap.add_argument("--render", action="store_true")
    ap.add_argument("--covers-only", action="store_true")
    ap.add_argument("--workers", type=int, default=4)
    args = ap.parse_args()

    if args.covers_only:
        render_custom_covers()
        return

    if args.preview:
        tl = json.loads(TIMELINE_PATH.read_text(encoding="utf-8"))
        eng = KeynoteEngineCV(W, H)
        assets = PromoAssets(tl)
        render_preview(eng, assets)
        render_custom_covers()
    elif args.render:
        render_full_video_parallel(workers=args.workers)
    else:
        tl = json.loads(TIMELINE_PATH.read_text(encoding="utf-8"))
        eng = KeynoteEngineCV(W, H)
        assets = PromoAssets(tl)
        render_preview(eng, assets)
        render_custom_covers()
        render_full_video_parallel(workers=args.workers)


if __name__ == "__main__":
    main()
