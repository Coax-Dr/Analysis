#!/usr/bin/env python3
"""按节合成：读情绪版文案（每节标题带【情绪：xxx】），逐节调用 MiniMax。
节内支持 〔快〕〔慢〕 标记：分段合成，改语速，再拼起来。
合并音频、合并字幕。使用音色卡里的 pronunciation_dict 与文本归一化；
每节末尾自动加 section_pause 秒停顿。

用法：
  python tts_sections.py --md "…\情绪版口播文案.md" --out "…\2026-12-12_华为终端预警" --name "配音_成品"

环境变量：MINIMAX_API_KEY
"""
import argparse, json, os, pathlib, re, sys, time, urllib.request, urllib.error

HERE = pathlib.Path(__file__).resolve().parent
CFG = json.loads((HERE / "音色卡.json").read_text(encoding="utf-8"))
API = "https://api.minimax.io"

MARKER = re.compile(r"〔(快|慢)〕(.*?)〔/\1〕", re.S)
MODE = {
    "快": {"speed": 1.12},
    "慢": {"speed": 0.90},
}


def get_key():
    k = os.environ.get("MINIMAX_API_KEY", "").strip()
    if not k:
        sys.exit("环境变量 MINIMAX_API_KEY 未设置")
    return k


def parse_sections(text):
    sections, cur = [], None
    for line in text.splitlines():
        if line.startswith("### "):
            if cur is not None:
                sections.append(cur)
            m = re.search(r"【情绪：([A-Za-z]+)", line)
            cur = {"emotion": m.group(1) if m else CFG.get("emotion_default", "calm"),
                   "lines": []}
        elif cur is not None:
            s = line.strip()
            if s and not s.startswith("#") and not s.startswith("---"):
                cur["lines"].append(s)
    if cur is not None:
        sections.append(cur)
    return [(c["emotion"], "\n".join(c["lines"])) for c in sections if c["lines"]]


def parse_chunks(text):
    """把一节文本拆成 [(text, mode|None)]；句末标点若在标记外，移进标记内。"""
    text = re.sub(r"<#[\d.]+#>", "", text)
    text = re.sub(r"〕([。！？，、；：])", lambda m: m.group(1) + "〕", text)
    parts, last = [], 0
    for m in MARKER.finditer(text):
        if m.start() > last:
            parts.append((text[last:m.start()], None))
        parts.append((m.group(2), m.group(1)))
        last = m.end()
    if last < len(text):
        parts.append((text[last:], None))
    return [(t.strip(), mode) for t, mode in parts if t.strip()]


def call_tts(text, emotion, speed):
    key = get_key()
    vs = {"voice_id": CFG["voice_id"], "speed": round(speed, 3),
          "vol": CFG["vol"], "pitch": CFG["pitch"], "emotion": emotion}
    body = {
        "model": CFG["model"], "text": text, "stream": False,
        "voice_setting": vs,
        "audio_setting": CFG["audio"],
        "subtitle_enable": True, "subtitle_type": "sentence",
        "text_normalization_mode": CFG.get("text_normalization_mode", "quality"),
        "pronunciation_dict": CFG.get("pronunciation_dict"),
    }
    req = urllib.request.Request(API + "/v1/t2a_v2",
        data=json.dumps(body, ensure_ascii=False).encode("utf-8"), method="POST",
        headers={"Authorization": "Bearer " + key, "Content-Type": "application/json"})
    for attempt in range(6):
        try:
            with urllib.request.urlopen(req, timeout=600) as r:
                j = json.loads(r.read().decode())
            code = j.get("base_resp", {}).get("status_code")
            if code == 0:
                return j
            if code in (1002, 1039):
                time.sleep(10); continue
            raise RuntimeError(j.get("base_resp"))
        except urllib.error.HTTPError as e:
            if e.code == 429:
                time.sleep(10); continue
            raise
        except Exception:
            if attempt == 5:
                raise
            time.sleep(5)
    raise RuntimeError("retry exhausted")


def strip_id3(data):
    if data[:3] == b"ID3":
        size = (data[6] << 21) | (data[7] << 14) | (data[8] << 7) | data[9]
        data = data[10 + size:]
    if data[-128:-125] == b"TAG":
        data = data[:-128]
    return data


def fmt(ms):
    ms = int(round(ms)); h = ms // 3600000; m = (ms % 3600000) // 60000
    s = (ms % 60000) // 1000; r = ms % 1000
    return f"{h:02d}:{m:02d}:{s:02d},{r:03d}"


def split_long(s, limit=22):
    parts = re.findall(r"[^，。！？；：]+[，。！？；：]?", s) or [s]
    out, cur = [], ""
    for p in parts:
        if len(cur) + len(p) <= limit:
            cur += p
        else:
            if cur: out.append(cur)
            cur = p
    if cur: out.append(cur)
    return out


def build_srt(segments):
    entries = []
    for seg in segments:
        t0, t1 = seg["time_begin"], seg["time_end"]
        txt = re.sub(r"<#[\d.]+#>", "", seg["text"])
        txt = re.sub(r"\((breath|emm|sighs|chuckle|laughs|clear-throat|groans|pant|inhale|exhale|gasps|sniffs|snorts|burps|lip-smacking|humming|hissing|sneezes|applause)\)", "", txt)
        txt = txt.strip()
        sents = re.findall(r"[^。！？]+[。！？]?", txt) or [txt]
        total = sum(len(x) for x in sents) or 1
        cur = t0
        for s in sents:
            dur = (t1 - t0) * len(s) / total
            chunks = split_long(s); ct = sum(len(c) for c in chunks) or 1
            cstart = cur
            for c in chunks:
                cd = dur * len(c) / ct
                entries.append((cstart, cstart + cd, c.strip()))
                cstart += cd
            cur += dur
    return entries


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--md", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--name", default="配音_成品")
    a = ap.parse_args()

    text = pathlib.Path(a.md).read_text(encoding="utf-8")
    secs = parse_sections(text)
    print(f"节数: {len(secs)}")

    audio, merged, offset = b"", [], 0
    for i, (emotion, body) in enumerate(secs, 1):
        chunks = parse_chunks(body)
        if chunks:
            ct, cm = chunks[-1]
            chunks[-1] = (ct + f"<#{CFG.get('section_pause', 1.0)}#>", cm)
        for k, (chunk_text, mode) in enumerate(chunks, 1):
            time.sleep(6.5)
            m = MODE.get(mode, {})
            speed = CFG["speed"] * m.get("speed", 1.0)
            j = call_tts(chunk_text, emotion, speed)
            dur = j["extra_info"]["audio_length"]
            audio += strip_id3(bytes.fromhex(j["data"]["audio"]))
            sub_url = j["data"].get("subtitle_file")
            if sub_url:
                with urllib.request.urlopen(sub_url, timeout=120) as r:
                    segs = json.loads(r.read().decode())
                for seg in segs:
                    seg = dict(seg); seg["time_begin"] += offset; seg["time_end"] += offset
                    merged.append(seg)
            offset += dur
        print(f"  第{i}节 emotion={emotion} 分段={len(chunks)}")

    out = pathlib.Path(a.out); out.mkdir(parents=True, exist_ok=True)
    (out / f"{a.name}.mp3").write_bytes(audio)
    (out / "字幕_原始.json").write_text(json.dumps(merged, ensure_ascii=False), encoding="utf-8")
    entries = build_srt(merged)
    srt = "\n".join(f"{i}\n{fmt(x)} --> {fmt(y)}\n{t}\n" for i, (x, y, t) in enumerate(entries, 1))
    (out / "字幕.srt").write_text(srt, encoding="utf-8")
    print(f"完成：{offset}ms，字幕 {len(entries)} 条")


if __name__ == "__main__":
    main()
