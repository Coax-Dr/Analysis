#!/usr/bin/env python3
"""v3：把 v2 的单次连续原始旁白按章节切开，只加章节停顿，不做逐句变速。

输入：
  Audio/2026-12-19_路易吉案判35年/v2_consistent/新配音_原始.mp3
  Audio/2026-12-19_路易吉案判35年/v2_consistent/新配音_原始_词级.json
  Audio/2026-12-19_路易吉案判35年/字幕.srt（旧 138 条）

输出：
  Audio/2026-12-19_路易吉案判35年/v3_natural/配音_v3_自然.wav
  Audio/2026-12-19_路易吉案判35年/v3_natural/字幕_v3.srt
  Audio/2026-12-19_路易吉案判35年/v3_natural/v3_timeline.json

只做两件事：
1. 按 8 个章节切原速旁白；
2. 章节之间加 1.5s 章节停顿 + 片尾 2.885s。
不对单句做 atempo，不插入逐句人工停顿，不使用任何情绪/快气/笑声标签。
"""
import json
import pathlib
import subprocess
import sys
import wave

import numpy as np

CASE = "2026-12-19_路易吉案判35年"
ROOT = pathlib.Path(r"D:\Model\Analysis\Audio") / CASE
VID_ROOT = pathlib.Path(r"D:\Model\Analysis\Video") / CASE
sys.path.insert(0, str(pathlib.Path(r"D:\Model\Analysis\Audio\voice")))
import align_tts_to_srt as A

SR = 32000
FFMPEG = r"C:\Users\18314\AppData\Local\Temp\fflib\imageio_ffmpeg\binaries\ffmpeg-win-x86_64-v9.0.2.exe"

GROUPS = [
    (1, 16, "法庭"),
    (17, 34, "先把判决说清楚"),
    (35, 53, "这个杀人者"),
    (54, 73, "为什么有人喊英雄"),
    (74, 87, "只会做账"),
    (88, 106, "不是英雄"),
    (107, 120, "内部矛盾"),
    (121, 138, "镜子"),
]
CHAPTER_PAUSE = 1.5
TAIL = 2.885
GAIN_DB = -0.8  # 与 v1/v2 的 -22.8 LUFS 对齐（章节切分后实测修正）


def fmt(ms):
    ms = int(round(ms))
    h = ms // 3600000
    m = (ms % 3600000) // 60000
    s = (ms % 60000) // 1000
    r = ms % 1000
    return f"{h:02d}:{m:02d}:{s:02d},{r:03d}"


def read_wav(path):
    with wave.open(str(path), "rb") as w:
        assert w.getframerate() == SR and w.getnchannels() == 1 and w.getsampwidth() == 2
        return np.frombuffer(w.readframes(w.getnframes()), dtype="<i2").copy()


def write_wav(path, data):
    with wave.open(str(path), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes(data.astype("<i2").tobytes())


def decode_mp3(mp3, wav):
    subprocess.run([
        FFMPEG, "-y", "-hide_banner", "-loglevel", "error",
        "-i", str(mp3), "-ac", "1", "-ar", str(SR), "-acodec", "pcm_s16le", str(wav),
    ], check=True)


def main():
    raw_audio = ROOT / "v2_consistent/新配音_原始.mp3"
    raw_words = ROOT / "v2_consistent/新配音_原始_词级.json"
    old_srt = ROOT / "字幕.srt"
    outdir = ROOT / "v3_natural"
    outdir.mkdir(parents=True, exist_ok=True)

    cues = A.parse_srt(old_srt)
    chars = A.flatten_words(raw_words)
    A.map_cues(cues, chars)
    for c in cues:
        c["old_start"] = c["start"]
        c["old_end"] = c["end"]

    # 两个引号独占句在原 SRT 里没有语音；在旧句长内给它们一个小显示区间，
    # 放到原始词时间轴的空档里，不新增时间。
    for i, c in enumerate(cues):
        if c["new_start"] is not None:
            continue
        prev = max((x["new_end"] for x in cues[:i] if x["new_end"] is not None), default=None)
        nxt = min((x["new_start"] for x in cues[i + 1:] if x["new_start"] is not None), default=None)
        if prev is None or nxt is None:
            raise RuntimeError(f"空字幕 {i+1} 找不到前后语音")
        dur = c["end"] - c["start"]
        c["new_start"] = prev
        c["new_end"] = min(prev + dur, nxt - 1)
        if c["new_end"] <= c["new_start"]:
            c["new_start"] = prev
            c["new_end"] = prev + 1

    chapters = []
    new_cursor = 0.0
    for idx, (a, b, name) in enumerate(GROUPS):
        grp = cues[a - 1:b]
        nonempty = [c for c in grp if c["new_start"] is not None]
        raw_start = 0.0 if idx == 0 else min(c["new_start"] for c in nonempty)
        raw_end = max(c["new_end"] for c in nonempty)
        old_start = 0.0 if idx == 0 else min(c["old_start"] for c in grp)
        old_end = max(c["old_end"] for c in grp)
        dur = (raw_end - raw_start) / 1000
        new_start = new_cursor
        new_end = new_start + dur
        chapters.append({
            "no": idx + 1, "name": name,
            "old_start": old_start / 1000, "old_end": old_end / 1000,
            "raw_start": raw_start, "raw_end": raw_end,
            "new_start": new_start, "new_end": new_end,
        })
        new_cursor = new_end + (CHAPTER_PAUSE if idx < len(GROUPS) - 1 else TAIL)

    # 新 SRT / 时间线
    for ch in chapters:
        off = ch["new_start"] * 1000 - ch["raw_start"]
        for c in cues:
            if c["old_start"] >= ch["old_start"] * 1000 and c["old_end"] <= (ch["old_end"] + 0.001) * 1000:
                c["new_start_ms"] = c["new_start"] + off
                c["new_end_ms"] = c["new_end"] + off

    for c in cues:
        if "new_start_ms" not in c:
            # 跨边界的条件容差
            for ch in chapters:
                if c["new_start"] >= ch["raw_start"] and c["new_end"] <= ch["raw_end"]:
                    off = ch["new_start"] * 1000 - ch["raw_start"]
                    c["new_start_ms"] = c["new_start"] + off
                    c["new_end_ms"] = c["new_end"] + off
                    break
        if "new_start_ms" not in c:
            raise RuntimeError(f"cue {c['text']} 未归入章节")

    total = chapters[-1]["new_end"] + TAIL
    pauses = []
    for ch in chapters[:-1]:
        pauses.append({
            "after": ch["no"], "start": ch["new_end"],
            "end": ch["new_end"] + CHAPTER_PAUSE, "next": ch["no"] + 1,
        })
    tail = {"start": chapters[-1]["new_end"], "end": total}

    # 组装新音频：仅章节剪切 + 章节停顿 + 片尾，不做单句变速
    raw_wav = outdir / "_raw.wav"
    decode_mp3(raw_audio, raw_wav)
    raw = read_wav(raw_wav)
    raw_wav.unlink()
    segs = []
    for i, ch in enumerate(chapters):
        s = int(round(ch["raw_start"] * SR / 1000))
        e = int(round(ch["raw_end"] * SR / 1000))
        seg = raw[max(0, s):min(len(raw), e)].copy()
        # 切点做 10ms 淡入淡出，避免章节边界硬切
        fade = int(0.01 * SR)
        if len(seg) > 2 * fade:
            ramp = np.linspace(0.0, 1.0, fade, dtype=np.float64)
            seg[:fade] = (seg[:fade].astype(np.float64) * ramp).astype(np.int16)
            seg[-fade:] = (seg[-fade:].astype(np.float64) * ramp[::-1]).astype(np.int16)
        segs.append(seg)
        if i < len(chapters) - 1:
            segs.append(np.zeros(int(round(CHAPTER_PAUSE * SR)), dtype=np.int16))
    segs.append(np.zeros(int(round(TAIL * SR)), dtype=np.int16))
    audio = np.concatenate(segs)
    expected_samples = int(round(total * SR))
    if len(audio) < expected_samples:
        audio = np.pad(audio, (0, expected_samples - len(audio)))
    elif len(audio) > expected_samples:
        audio = audio[:expected_samples]
    gain = 10 ** (GAIN_DB / 20)
    audio = np.clip(audio.astype(np.float64) * gain, -32768, 32767).astype(np.int16)
    out_wav = outdir / "配音_v3_自然.wav"
    write_wav(out_wav, audio)

    # SRT
    lines = []
    for i, c in enumerate(cues, 1):
        lines.append(f"{i}\n{fmt(c['new_start_ms'])} --> {fmt(c['new_end_ms'])}\n{c['text']}\n")
    (outdir / "字幕_v3.srt").write_text("\n".join(lines), encoding="utf-8")

    timeline = {
        "duration": total,
        "audio_samples": len(audio),
        "sample_rate": SR,
        "chapter_pause": CHAPTER_PAUSE,
        "tail": tail,
        "chapters": chapters,
        "pauses": pauses,
        "cues": [{
            "i": i, "text": c["text"],
            "old_start": c["old_start"] / 1000, "old_end": c["old_end"] / 1000,
            "new_start": c["new_start_ms"] / 1000, "new_end": c["new_end_ms"] / 1000,
        } for i, c in enumerate(cues, 1)],
    }
    (outdir / "v3_timeline.json").write_text(
        json.dumps(timeline, ensure_ascii=False, indent=2), encoding="utf-8")

    print("chapters:", [(x["no"], round(x["new_start"], 3), round(x["new_end"], 3)) for x in chapters])
    print("total", round(total, 3), "s; samples", len(audio), "expected", int(round(total * SR)))
    print("srt", outdir / "字幕_v3.srt")
    print("wav", out_wav)


if __name__ == "__main__":
    main()
