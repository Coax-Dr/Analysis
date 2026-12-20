#!/usr/bin/env python3
r"""把单次 TTS 的新旁白按旧 SRT 的逐句时间轴对齐。

输入：
  --audio       单次合成的新配音（mp3）
  --words       该次合成返回的 word 级 subtitle json
  --srt         旧 SRT（138 条；画面已经按它剪切）
  --out         对齐后的 WAV
  --duration    成片总时长（秒），默认 447.2

做法：
  1. 用 word 级时间戳，把新旁白切成旧 SRT 的 138 句；
  2. 每句用 atempo 轻微伸缩，贴合旧句长，放回旧时间轴；
  3. 句间空档补静音；画面一帧不动。

注意：新 TTS 的 word json 里，多音字（如“行业”）可能被拆成多个
同 word_begin/word_end 的语音符号条目；这里按同组去重，避免把
“行业”算成 12 个字。
"""
import argparse
import json
import math
import pathlib
import re
import shutil
import subprocess
import tempfile
import unicodedata
import wave

import numpy as np


FFMPEG = r"C:\Users\18314\AppData\Local\Temp\fflib\imageio_ffmpeg\binaries\ffmpeg-win-x86_64-v9.0.2.exe"
SR = 32000
CHANNELS = 1


def conv_ms(x):
    m = re.match(r"(\d+):(\d+):(\d+),(\d+)", x)
    hh, mm, ss, fff = m.groups()
    return int(hh) * 3600000 + int(mm) * 60000 + int(ss) * 1000 + int(fff)


def norm_text(text):
    text = unicodedata.normalize("NFKC", text).upper()
    return "".join(ch for ch in text if ch.isalnum())


def parse_srt(path):
    cues = []
    for blk in pathlib.Path(path).read_text(encoding="utf-8").strip().split("\n\n"):
        ls = blk.splitlines()
        a, b = ls[1].split(" --> ")
        text = "".join(ls[2:])
        cues.append({
            "start": conv_ms(a),
            "end": conv_ms(b),
            "text": text,
            "norm": norm_text(text),
        })
    return cues


def flatten_words(path):
    """返回 (norm_chars, char_times)；char_times 为 (char, begin_ms, end_ms)。"""
    segs = json.loads(pathlib.Path(path).read_text(encoding="utf-8"))
    raw = []
    for seg in segs:
        for w in seg.get("timestamped_words", []):
            raw.append(w)

    # 把同一 word、同一 word_begin/word_end 的连续条目视为一个词。
    groups = []
    i = 0
    while i < len(raw):
        w = raw[i]
        key = (w.get("word", ""), w.get("word_begin"), w.get("word_end"))
        j = i + 1
        while j < len(raw):
            v = raw[j]
            if (v.get("word", ""), v.get("word_begin"), v.get("word_end")) != key:
                break
            j += 1
        group = raw[i:j]
        groups.append({
            "word": w.get("word", ""),
            "begin": min(x["time_begin"] for x in group),
            "end": max(x["time_end"] for x in group),
        })
        i = j

    chars = []
    for g in groups:
        txt = norm_text(g["word"])
        if not txt:
            continue
        n = len(txt)
        b, e = g["begin"], g["end"]
        for k, ch in enumerate(txt):
            chars.append((ch, b + (e - b) * k / n, b + (e - b) * (k + 1) / n))
    return chars


def map_cues(cues, chars):
    newnorm = "".join(c[0] for c in chars)
    oldnorm = "".join(c["norm"] for c in cues)
    if newnorm != oldnorm:
        # 给出首个差异位置，避免静默错位
        for idx, (a, b) in enumerate(zip(oldnorm, newnorm)):
            if a != b:
                raise RuntimeError(f"文本不一致，首差位置 {idx}: old={a!r} new={b!r}")
        raise RuntimeError(f"长度不一致: old={len(oldnorm)} new={len(newnorm)}")

    pos = 0
    for i, cue in enumerate(cues):
        n = len(cue["norm"])
        if n == 0:
            cue["new_start"] = None
            cue["new_end"] = None
            continue
        cue["new_start"] = chars[pos][1]
        cue["new_end"] = chars[pos + n - 1][2]
        cue["char_start"] = pos
        cue["char_end"] = pos + n
        pos += n
    return len(newnorm)


def atempo_chain(factor):
    parts = []
    while factor > 2.0:
        parts.append(2.0)
        factor /= 2.0
    while factor < 0.5:
        parts.append(0.5)
        factor /= 0.5
    parts.append(factor)
    return ",".join(f"atempo={x:.6f}" for x in parts)


def decode_full_audio(mp3_path, wav_path):
    subprocess.run([
        FFMPEG, "-y", "-hide_banner", "-loglevel", "error",
        "-i", str(mp3_path), "-ac", str(CHANNELS), "-ar", str(SR),
        "-acodec", "pcm_s16le", str(wav_path),
    ], check=True)


def read_wav(path):
    with wave.open(str(path), "rb") as w:
        assert w.getframerate() == SR and w.getnchannels() == CHANNELS and w.getsampwidth() == 2
        return np.frombuffer(w.readframes(w.getnframes()), dtype="<i2").copy()


def write_wav(path, data):
    data = data.astype("<i2")
    with wave.open(str(path), "wb") as w:
        w.setnchannels(CHANNELS)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes(data.tobytes())


def write_slice(path, data):
    write_wav(path, data)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--audio", required=True)
    ap.add_argument("--words", required=True)
    ap.add_argument("--srt", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--duration", type=float, default=447.2)
    ap.add_argument("--report", default="")
    a = ap.parse_args()

    cues = parse_srt(a.srt)
    chars = flatten_words(a.words)
    total_chars = map_cues(cues, chars)
    print(f"SRT {len(cues)} 条；新旁白字符 {total_chars}；文本完全一致", flush=True)

    work = pathlib.Path(tempfile.mkdtemp(prefix="tts_align_"))
    try:
        full_wav = work / "full.wav"
        decode_full_audio(a.audio, full_wav)
        full = read_wav(full_wav)
        total_samples = int(round(a.duration * SR))
        out = np.zeros(total_samples, dtype="<i2")

        factors = []
        for i, cue in enumerate(cues, 1):
            start = int(round(cue["start"] * SR / 1000))
            end = int(round(cue["end"] * SR / 1000))
            target_len = end - start
            if cue["new_start"] is None:
                # 纯标点句（旧 SRT 中的 “”）：保留为静音
                continue
            ns = int(round(cue["new_start"] * SR / 1000))
            ne = int(round(cue["new_end"] * SR / 1000))
            ns = max(0, min(ns, len(full)))
            ne = max(ns, min(ne, len(full)))
            chunk = full[ns:ne]
            new_dur = len(chunk) / SR
            old_dur = target_len / SR
            if new_dur <= 0 or old_dur <= 0:
                continue

            # 旧句长里既有语音，也有换气和停顿。不要把每句都硬拉成旧句长：
            # - 新语音比旧句短：最多放慢到 0.85x，余下用静音补；
            # - 新语音比旧句长：允许用到下一句开始前的空档，再决定压缩。
            next_start = cues[i]["start"] if i < len(cues) else cue["end"]
            available = max(old_dur, (next_start - cue["start"]) / 1000)
            if new_dur <= old_dur:
                target = min(old_dur, new_dur / 0.85)
                pad_to = old_dur
            else:
                target = min(available, new_dur)
                pad_to = max(old_dur, target)
            factor = new_dur / target
            factors.append(factor)

            src = work / f"slice_{i:03d}.wav"
            dst = work / f"fit_{i:03d}.wav"
            write_slice(src, chunk)
            filters = []
            if not (0.985 <= factor <= 1.015):
                filters.append(atempo_chain(factor))
            if target >= 0.04:
                fade = 0.012
                filters.append(f"afade=t=in:st=0:d={fade}")
                filters.append(f"afade=t=out:st={max(0.0, target - fade):.6f}:d={fade}")
            cmd = [FFMPEG, "-y", "-hide_banner", "-loglevel", "error", "-i", str(src)]
            if filters:
                cmd += ["-af", ",".join(filters)]
            cmd += ["-ac", str(CHANNELS), "-ar", str(SR), "-acodec", "pcm_s16le", str(dst)]
            subprocess.run(cmd, check=True)
            fit = read_wav(dst)
            fit_len = int(round(target * SR))
            if len(fit) < fit_len:
                fit = np.pad(fit, (0, fit_len - len(fit)))
            else:
                fit = fit[:fit_len]
            # 写回时允许压到下一句开始前，但绝不覆盖下一句；末尾静音到 pad_to。
            if fit_len > pad_to * SR:
                fit = fit[:int(round(pad_to * SR))]
            write_end = start + len(fit)
            if write_end > total_samples:
                fit = fit[:max(0, total_samples - start)]
                write_end = start + len(fit)
            out[start:write_end] = fit
            if i % 20 == 0:
                print(f"aligned {i}/{len(cues)}", flush=True)

        write_wav(a.out, out)
        stats = {
            "cues": len(cues),
            "duration": a.duration,
            "factors_min": min(factors) if factors else None,
            "factors_max": max(factors) if factors else None,
            "factors_mean": sum(factors) / len(factors) if factors else None,
            "empty_cue_numbers": [i for i, c in enumerate(cues, 1) if c["new_start"] is None],
        }
        if a.report:
            pathlib.Path(a.report).write_text(json.dumps(stats, ensure_ascii=False, indent=2), encoding="utf-8")
        print(json.dumps(stats, ensure_ascii=False), flush=True)
        print("out", a.out, flush=True)
    finally:
        shutil.rmtree(work, ignore_errors=True)


if __name__ == "__main__":
    main()
