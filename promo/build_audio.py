#!/usr/bin/env python3
"""
Synthesizes the 30.00-second Apple Keynote voiceover (edge-tts Neural Mandarin),
selects the most energetic 30s segment of Scott Buckley's 'Signal to Noise' (CC BY 4.0),
adds spatial Apple Keynote SFX per beat, sidechain-ducks, and masters to exact 30.000s @ -14 LUFS.
"""
from __future__ import annotations

import asyncio
import json
import math
import subprocess
import sys
import wave
from pathlib import Path

import edge_tts
import imageio_ffmpeg
import numpy as np
from scipy import signal

sys.path.insert(0, r"E:\自媒体\ai-frontier-video-studio\engine")
from keynote_kit import load_audio_stereo_48k, resolve_official_bgm, sfx_glass_chime, sfx_velvet_sub, sidechain_duck_fast

SR = 48000
TOTAL_DUR = 30.0
TOTAL_SAMPLES = int(SR * TOTAL_DUR)
VOICE = "zh-CN-YunyangNeural"
RATE_STR = "+26%"

ROOT = Path(r"E:\自媒体\omni-video-publisher\promo")
WORK = ROOT / "work"
WORK.mkdir(parents=True, exist_ok=True)

BEATS = [
    {
        "id": "hook",
        "text": "视频做好了，还要手动传五个平台？改标题、换封面，重复五遍？",
        "captions": [
            (0.00, 0.54, "视频做好了，还要手动传 5 个平台？"),
            (0.54, 1.00, "改标题、换封面，重复 5 遍？"),
        ],
    },
    {
        "id": "hero",
        "text": "全新开源 Skill，Omni Video Publisher。一份视频，一份文案，一句话全网自动发。",
        "captions": [
            (0.00, 0.52, "全新开源 Skill · Omni Video Publisher"),
            (0.52, 1.00, "一份视频 + 一份文案，一句话全网自动发"),
        ],
    },
    {
        "id": "fanout",
        "text": "直连已登录 Chrome，零密钥接管五平台：小红书去外链，B站换封面，抖音竖版复检，X自动拆串，YouTube自适应长短片。",
        "captions": [
            (0.00, 0.34, "直连已登录 Chrome · 零密钥接管 5 大平台"),
            (0.34, 0.67, "小红书去外链 · B站换封面 · 抖音竖版复检"),
            (0.67, 1.00, "X 自动拆串 · YouTube 自适应长短片"),
        ],
    },
    {
        "id": "cockpit",
        "text": "画质比例自动校验，单通道零冲突上传，发布完自动截图复检。",
        "captions": [
            (0.00, 0.54, "画质比例自动校验 · 单通道零冲突上传"),
            (0.54, 1.00, "发布完自动截图复检，告别漏传封面"),
        ],
    },
    {
        "id": "bento",
        "text": "五大平台，一句指令，零密钥配置，主流 AI 助手即插即用。",
        "captions": [
            (0.00, 0.52, "5 大平台 · 1 句指令 · 0 密钥配置"),
            (0.52, 1.00, "Antigravity · Claude · Codex 即插即用"),
        ],
    },
    {
        "id": "outro",
        "text": "把创作交给灵感，把发布交给 Skill。",
        "captions": [
            (0.00, 1.00, "把创作交给灵感，把发布交给 Skill"),
        ],
    },
]


def trim_silence(arr: np.ndarray, thresh: float = 0.008, pad_s: float = 0.04) -> np.ndarray:
    amp = np.abs(arr)
    idx = np.where(amp > thresh)[0]
    if len(idx) == 0:
        return arr
    pad = int(pad_s * SR)
    lo = max(0, int(idx[0]) - pad)
    hi = min(len(arr), int(idx[-1]) + pad)
    return arr[lo:hi]


def sfx_whoosh(dur: float = 0.55, amp: float = 0.10, rise: bool = True) -> np.ndarray:
    n = int(dur * SR)
    t = np.linspace(0.0, 1.0, n, dtype=np.float64)
    rng = np.random.default_rng(42 if rise else 99)
    noise = rng.standard_normal(n)
    sos = signal.butter(3, [220, 2600], btype="bandpass", fs=SR, output="sos")
    filt = signal.sosfilt(sos, noise)
    env = (t ** 2.2) * np.exp(-((t - 0.82) / 0.24) ** 2) if rise else np.exp(-t * 4.5) * np.minimum(1.0, t / 0.05)
    mono = filt * env * amp
    pan = np.linspace(-0.35, 0.35, n) if rise else np.linspace(0.35, -0.35, n)
    return np.stack([mono * np.cos((pan + 1) * np.pi * 0.25), mono * np.sin((pan + 1) * np.pi * 0.25)], axis=1)


def sfx_click_tick(freq: float = 1320.0, dur: float = 0.18, amp: float = 0.08, pan: float = 0.0) -> np.ndarray:
    n = int(dur * SR)
    t = np.arange(n, dtype=np.float64) / SR
    m = (np.sin(2 * np.pi * freq * t) + 0.35 * np.sin(2 * np.pi * freq * 1.5 * t)) * np.minimum(1.0, t / 0.003) * np.exp(-t * 22.0) * amp
    return np.stack([m * math.cos((pan + 1) * math.pi * 0.25), m * math.sin((pan + 1) * math.pi * 0.25)], axis=1)


def add_at(buf: np.ndarray, clip: np.ndarray, t_sec: float):
    idx = int(round(t_sec * SR))
    if idx >= len(buf):
        return
    if idx < 0:
        clip = clip[-idx:]
        idx = 0
    end = min(len(buf), idx + len(clip))
    if end > idx:
        buf[idx:end] += clip[: end - idx]


async def synth_all(rate_str: str) -> list[dict]:
    ff = imageio_ffmpeg.get_ffmpeg_exe()
    results = []
    for i, b in enumerate(BEATS):
        mp3_p = WORK / f"vo_{i:02d}_{b['id']}.mp3"
        comm = edge_tts.Communicate(b["text"], voice=VOICE, rate=rate_str, pitch="+1Hz")
        await comm.save(str(mp3_p))
        # Decode to 48kHz mono float64
        raw = subprocess.run(
            [ff, "-v", "error", "-i", str(mp3_p), "-ac", "1", "-ar", str(SR), "-f", "s16le", "-c:a", "pcm_s16le", "-"],
            capture_output=True, check=True,
        ).stdout
        arr = np.frombuffer(raw, dtype="<i2").astype(np.float64) / 32768.0
        arr = trim_silence(arr, thresh=0.008, pad_s=0.045)
        # Clean studio vocal EQ: high-pass 85Hz + gentle air shelf + presence
        hp = signal.butter(2, 85.0, btype="highpass", fs=SR, output="sos")
        arr = signal.sosfilt(hp, arr)
        # Normalize segment RMS cleanly
        rms = float(np.sqrt(np.mean(arr ** 2) + 1e-12))
        arr = arr * (0.195 / max(rms, 0.01))
        arr = np.tanh(arr * 1.15) / 1.15
        results.append({
            "id": b["id"],
            "text": b["text"],
            "captions": b["captions"],
            "samples": arr,
            "dur": len(arr) / SR,
        })
    return results


def fmt_srt_time(sec: float) -> str:
    ms = int(round(max(0.0, sec) * 1000))
    h, ms = divmod(ms, 3600_000)
    m, ms = divmod(ms, 60_000)
    s, ms = divmod(ms, 1000)
    return f"{h:02d}:{m:02d}:{s:02d},{ms:03d}"


def main():
    segs = asyncio.run(synth_all(RATE_STR))
    total_speech = sum(s["dur"] for s in segs)
    print(f"Synthesized 6 beats ({VOICE}, rate={RATE_STR}): total speech = {total_speech:.2f}s")
    for s in segs:
        print(f"  - {s['id']:8s}: {s['dur']:.2f}s | {s['text']}")

    # If total speech exceeds 26.8s, speed up cleanly so every single beat + 1.5s outro lockup fits inside 30.00s!
    if total_speech > 26.8:
        segs = asyncio.run(synth_all("+30%"))
        total_speech = sum(s["dur"] for s in segs)
        print(f"Adjusted to +30%: total speech = {total_speech:.2f}s")
    if total_speech > 26.8:
        segs = asyncio.run(synth_all("+38%"))
        total_speech = sum(s["dur"] for s in segs)
        print(f"Adjusted to +38%: total speech = {total_speech:.2f}s")

    # Lay out exact non-overlapping beat boundaries across [0.00s, 30.00s]
    lead_in = 0.25
    tail_reserve = 1.45
    avail_gaps = max(0.30, (TOTAL_DUR - lead_in - tail_reserve) - total_speech)
    # Weight gaps slightly more before hero reveal & outro for Keynote drama
    gap_weights = [1.25, 1.15, 1.0, 0.95, 1.25]
    w_sum = sum(gap_weights)
    gaps = [avail_gaps * (w / w_sum) for w in gap_weights]

    cursor = lead_in
    timeline = []
    voice_mono = np.zeros(TOTAL_SAMPLES, dtype=np.float64)
    caption_events = []

    for idx, s in enumerate(segs):
        vo_start = cursor
        vo_end = min(TOTAL_DUR - 0.5, vo_start + s["dur"])
        # Visual scene starts slightly before voiceover for snappy cuts (except beat 0 = 0.0)
        scene_start = 0.0 if idx == 0 else max(0.0, vo_start - min(0.18, gaps[idx - 1] * 0.45))
        n_copy = min(len(s["samples"]), TOTAL_SAMPLES - int(round(vo_start * SR)))
        if n_copy > 0:
            i0 = int(round(vo_start * SR))
            voice_mono[i0 : i0 + n_copy] += s["samples"][:n_copy]

        sub_cues = []
        for f0, f1, cap_txt in s["captions"]:
            c0 = round(vo_start + f0 * s["dur"], 3)
            c1 = round(vo_start + f1 * s["dur"], 3)
            sub_cues.append({"start": c0, "end": c1, "text": cap_txt})
            caption_events.append({"start": c0, "end": c1, "text": cap_txt, "beat": s["id"]})

        timeline.append({
            "index": idx,
            "id": s["id"],
            "scene_start": round(scene_start, 3),
            "vo_start": round(vo_start, 3),
            "vo_end": round(vo_end, 3),
            "text": s["text"],
            "captions": sub_cues,
        })
        cursor = vo_end + (gaps[idx] if idx < len(gaps) else 0.0)

    # Set exact scene_end for every beat (seamless partition of [0.0, 30.0])
    for idx in range(len(timeline)):
        timeline[idx]["scene_end"] = timeline[idx + 1]["scene_start"] if idx + 1 < len(timeline) else TOTAL_DUR

    print("\n=== EXACT 30.00s BEAT TIMELINE ===")
    for b in timeline:
        print(f"  Beat {b['index']+1} [{b['id']:7s}]: visual {b['scene_start']:5.2f}s -> {b['scene_end']:5.2f}s | VO {b['vo_start']:5.2f}s -> {b['vo_end']:5.2f}s")

    # Load Scott Buckley - Signal to Noise (CC BY 4.0)
    bgm_path, bgm_credit = resolve_official_bgm("ai")
    bgm_full = load_audio_stereo_48k(bgm_path)
    # Pick a high-energy, modern-tech 30s window (~48s..78s where the electronic pulse + cinematic strings soar)
    start_s = 46.0 if len(bgm_full) > int(78.0 * SR) else 0.0
    i_bgm = int(start_s * SR)
    bgm = bgm_full[i_bgm : i_bgm + TOTAL_SAMPLES].copy()
    if len(bgm) < TOTAL_SAMPLES:
        bgm = np.pad(bgm, ((0, TOTAL_SAMPLES - len(bgm)), (0, 0)))

    # Smooth fade-in (0.45s) & fade-out (1.8s)
    fi = int(0.45 * SR)
    fo = int(1.80 * SR)
    bgm[:fi] *= np.linspace(0.0, 1.0, fi)[:, None] ** 1.4
    bgm[-fo:] *= np.linspace(1.0, 0.0, fo)[:, None] ** 1.8

    # Normalize BGM energy and apply silky O(N) sidechain vocal ducking!
    bgm_rms = float(np.sqrt(np.mean(bgm ** 2) + 1e-12))
    bgm = bgm * (0.095 / max(bgm_rms, 0.01))
    bgm_ducked = sidechain_duck_fast(voice_mono, bgm, win_s=0.24, depth=0.58)

    # Build Keynote Spatial SFX Layer
    sfx = np.zeros((TOTAL_SAMPLES, 2), dtype=np.float64)
    # Beat 1 hook warning subtle sub
    add_at(sfx, sfx_click_tick(980.0, 0.16, 0.06, -0.35), 0.12)
    add_at(sfx, sfx_click_tick(820.0, 0.16, 0.06, 0.35), 1.60)
    # Beat 2 Hero Reveal: sweeping riser + iconic velvet Keynote sub drop + crystalline chime!
    t_hero = timeline[1]["scene_start"]
    add_at(sfx, sfx_whoosh(0.55, 0.09, rise=True), max(0.0, t_hero - 0.35))
    add_at(sfx, sfx_velvet_sub(1.05, 0.18), t_hero)
    add_at(sfx, sfx_glass_chime(880.0, 1.10, 0.11, 0.0), t_hero + 0.04)
    add_at(sfx, sfx_glass_chime(1318.5, 0.95, 0.075, 0.25), t_hero + 0.16)
    # Beat 3 5-Platform Orbital Fan-Out: 5 spatial stereo chimes fanning left -> right!
    t_fan = timeline[2]["scene_start"]
    fan_dur = timeline[2]["scene_end"] - t_fan
    add_at(sfx, sfx_whoosh(0.45, 0.075, rise=True), max(0.0, t_fan - 0.22))
    freqs = [659.25, 783.99, 880.00, 1046.50, 1174.66]
    pans = [-0.75, -0.38, 0.0, 0.38, 0.75]
    for k in range(5):
        tk = t_fan + 0.55 + k * (fan_dur - 1.25) / 4.4
        add_at(sfx, sfx_glass_chime(freqs[k], 0.65, 0.065, pans[k]), tk)
    # Beat 4 Cockpit: tactile progress confirm chimes
    t_cock = timeline[3]["scene_start"]
    add_at(sfx, sfx_velvet_sub(0.85, 0.14), t_cock)
    for k in range(4):
        add_at(sfx, sfx_click_tick(1174.66 + k * 140.0, 0.20, 0.055, -0.45 + 0.3 * k), t_cock + 0.75 + k * 0.72)
    # Beat 5 Bento Grid: 3 crisp bass/chime pulses
    t_bento = timeline[4]["scene_start"]
    add_at(sfx, sfx_velvet_sub(0.80, 0.15), t_bento)
    add_at(sfx, sfx_glass_chime(1046.5, 0.75, 0.075, -0.45), t_bento + 0.15)
    add_at(sfx, sfx_glass_chime(1318.5, 0.75, 0.075, 0.0), t_bento + 0.95)
    add_at(sfx, sfx_glass_chime(1567.98, 0.85, 0.080, 0.45), t_bento + 1.75)
    # Beat 6 Outro Lockup: triumphant warm Keynote chord
    t_out = timeline[5]["scene_start"]
    add_at(sfx, sfx_velvet_sub(1.30, 0.17), t_out)
    add_at(sfx, sfx_glass_chime(523.25, 1.80, 0.085, -0.3), t_out + 0.05)
    add_at(sfx, sfx_glass_chime(783.99, 1.80, 0.075, 0.3), t_out + 0.12)
    add_at(sfx, sfx_glass_chime(1046.50, 2.00, 0.080, 0.0), t_out + 0.20)

    # Combine voice (centered stereo) + ducked BGM + spatial SFX
    voice_st = np.stack([voice_mono, voice_mono], axis=1) * 1.10
    mix = voice_st + bgm_ducked + sfx
    # Soft peak protection
    peak = float(np.max(np.abs(mix)))
    if peak > 0.92:
        mix = np.tanh(mix * (0.92 / peak) * 1.05) * 0.94

    raw_wav = WORK / "audio_raw.wav"
    pcm = np.clip(mix * 32767.0, -32768, 32767).astype("<i2")
    with wave.open(str(raw_wav), "wb") as wf:
        wf.setnchannels(2)
        wf.setsampwidth(2)
        wf.setframerate(SR)
        wf.writeframes(pcm.tobytes())

    # Broadcast -14 LUFS loudness normalization via FFmpeg loudnorm (exact 30.000s!)
    master_wav = WORK / "audio_master.wav"
    ff = imageio_ffmpeg.get_ffmpeg_exe()
    subprocess.run(
        [
            ff, "-y", "-loglevel", "warning", "-i", str(raw_wav),
            "-af", "loudnorm=I=-14:TP=-1.0:LRA=9,apad=whole_dur=30.0",
            "-t", "30.0", "-ar", str(SR), "-ac", "2", "-c:a", "pcm_s16le",
            str(master_wav),
        ],
        check=True,
    )

    # Verify loudness & exact duration
    chk = subprocess.run(
        [ff, "-v", "info", "-i", str(master_wav), "-af", "volumedetect", "-f", "null", "-"],
        capture_output=True, text=True, encoding="utf-8", errors="replace",
    )
    stats = [ln.strip() for ln in chk.stderr.splitlines() if any(k in ln for k in ("Duration:", "mean_volume:", "max_volume:"))]
    print("\n=== MASTER AUDIO VERIFICATION ===")
    for st in stats:
        print(" ", st)

    # Write timeline JSON for the 60fps 3D video renderer
    out_meta = {
        "duration": TOTAL_DUR,
        "sr": SR,
        "voice": VOICE,
        "bgm_credit": bgm_credit,
        "master_wav": str(master_wav),
        "beats": timeline,
        "captions": caption_events,
    }
    (WORK / "audio_timeline.json").write_text(json.dumps(out_meta, ensure_ascii=False, indent=2), encoding="utf-8")

    # Write SRT captions
    srt_lines = []
    for i, ev in enumerate(caption_events, 1):
        srt_lines.append(f"{i}\n{fmt_srt_time(ev['start'])} --> {fmt_srt_time(ev['end'])}\n{ev['text']}\n")
    (ROOT / "omni-video-publisher-promo.srt").write_text("\n".join(srt_lines), encoding="utf-8")
    print(f"\nWrote {WORK / 'audio_timeline.json'} and {ROOT / 'omni-video-publisher-promo.srt'}")


if __name__ == "__main__":
    main()
