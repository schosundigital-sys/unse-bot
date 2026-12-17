"""꿈해몽 릴스 (1080×1920) – 하루 2편.

  am (08:30) 길몽 모음 : "뱀 꿈 중에 횡재하는 꿈 따로 있습니다" → 좋은 뱀 꿈 4개, 마지막이 제일 좋은 꿈 (약 23초, dream_reel2.py)
  pm (22:00) 꿈 퀴즈   : "이 꿈, 길몽일까 흉몽일까?" → 3·2·1 → 정답·해석 → 같은 키워드 꿈 2개 더 (약 22초)

사용법: python dream_reel.py am|pm [--date 2026-12-01]
  → out/<날짜>/dream_am|dream_pm/{reel.mp4, cover.jpg, caption.txt, meta.json}
데이터: data/dreams.json (python dream.py fetch 로 받음). 이미 게시한 꿈은 posted/ 기록으로 건너뜀.
"""
from __future__ import annotations

import argparse
import json
import os
from datetime import date, datetime
from pathlib import Path

from PIL import Image, ImageDraw

import dream
import reel
from reel import (ACCOUNT, CX, KST, SAFE_BOTTOM, SAFE_TOP, TEXT_W, El, Frames, Scene, _stack, logo_img, para_img,
                  pill_img, text_img)

ROOT = Path(__file__).parent

# 달빛·보라 테마
TOP, BOTTOM = (30, 16, 58), (9, 8, 28)
MOON = (240, 226, 178)
LAV = (200, 186, 255)
CREAM = (246, 240, 230)
SUB = (184, 176, 214)
INK = (24, 18, 40)
LABEL = {"길몽": (238, 204, 112), "태몽": (242, 166, 196), "흉몽": (220, 86, 96), "보통": (160, 160, 190)}
MARK = "夢"


def moon_img(size: int) -> Image.Image:
    """초승달."""
    im = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    m = Image.new("L", (size, size), 0)
    d = ImageDraw.Draw(m)
    d.ellipse([0, 0, size - 1, size - 1], fill=255)
    d.ellipse([size * 0.28, -size * 0.08, size * 1.15, size * 0.86], fill=0)
    glow = Image.new("RGBA", (size, size), (*MOON, 255))
    im.paste(glow, (0, 0), m)
    return im


def frames(seed: int) -> Frames:
    return Frames(seed, TOP, BOTTOM, LAV)


def outro() -> Scene:
    items = [
        (logo_img(120), 0.0, "pop", 70),
        (text_img("저장해 두고", 72, 900, CREAM), 0.15, "up", 4),
        (text_img("꿈 꾼 날 다시 확인하세요", 72, 900, MOON), 0.3, "up", 60),
        (text_img(ACCOUNT, 60, 800, LAV, kind="serif"), 0.6, "up", 14),
        (text_img("매일 아침·밤 꿈해몽이 올라와요", 44, 500, SUB, shadow=False), 0.75, "up", 0),
    ]
    return Scene(2.8, _stack(items, SAFE_TOP, SAFE_BOTTOM), mark=MARK, mark_color=LAV, kind="outro")


def label_pill(lb: str, size: int = 52, extra: str = "") -> Image.Image:
    return pill_img(f"{lb}{extra}", size, LABEL.get(lb, LAV), INK)


# ---------------- 아침: 길몽 모음 ----------------

def build_am(seed: int):
    kw, ds = dream.pick_collection(seed)
    scenes = []
    items = [
        (moon_img(130), -1.0, "fade", 30),
        (pill_img("오늘의 꿈해몽", 44, (54, 40, 96), MOON, 700), -1.0, "fade", 46),
        (text_img(f"{kw} 꿈 꿨다면", 120, 900, CREAM), -1.0, "up", 10),
        (text_img("이건 길몽입니다", 132, 900, MOON), 0.35, "stamp", 60),
        (text_img(f"좋은 {kw} 꿈 {len(ds)}가지 · 끝까지 확인", 46, 600, SUB, shadow=False), 1.0, "up", 0),
    ]
    scenes.append(Scene(2.8, _stack(items, SAFE_TOP, SAFE_BOTTOM), mark=MARK, mark_color=LAV, kind="hook"))
    for i, d in enumerate(ds, 1):
        items = [
            (label_pill(d.label, 58, f"  {i}/{len(ds)}"), 0.0, "pop", 56),
            (para_img(d.title, 78, TEXT_W, 800, CREAM, kind="sans", lh=1.34, max_lines=3), 0.15, "up", 50),
            (moon_img(64), 0.45, "fade", 44),
            (para_img(d.text, 56, TEXT_W, 600, LAV, kind="serif", lh=1.55, max_lines=4), 0.6, "up", 0),
        ]
        scenes.append(Scene(4.4, _stack(items, SAFE_TOP, SAFE_BOTTOM), mark=MARK, mark_color=LAV,
                            kind="rank1" if i == len(ds) else "rank2"))
    scenes.append(outro())

    cap = "\n".join([
        f"{kw} 꿈 꿨다면? 이건 길몽입니다 🌙",
        "",
        *[f"{i}. {d.title}\n→ {d.text}" for i, d in enumerate(ds, 1)],
        "",
        "저장해 두고 꿈 꾼 날 다시 확인하세요.",
        "",
        f"#꿈해몽 #꿈풀이 #해몽 #{kw}꿈 #{kw}꿈해몽 #길몽 #꿈 #운세",
    ])
    meta = {"keyword": kw, "dreams": [d.id for d in ds], "format": "collection"}
    return scenes, cap, meta


# ---------------- 밤: 꿈 퀴즈 ----------------

def build_pm(seed: int):
    q, bonus = dream.pick_quiz(seed)
    scenes = []
    items = [
        (moon_img(130), -1.0, "fade", 30),
        (pill_img("꿈해몽 퀴즈", 44, (54, 40, 96), MOON, 700), -1.0, "fade", 46),
        (text_img("이 꿈,", 120, 900, CREAM), -1.0, "up", 10),
        (text_img("길몽일까? 흉몽일까?", 104, 900, MOON), 0.3, "stamp", 60),
        (text_img("3초 안에 맞혀보세요", 48, 600, SUB, shadow=False), 0.9, "up", 0),
    ]
    scenes.append(Scene(2.6, _stack(items, SAFE_TOP, SAFE_BOTTOM), mark=MARK, mark_color=LAV, kind="hook"))

    # 문제 + 3·2·1
    title = para_img(q.title, 80, TEXT_W, 800, CREAM, kind="sans", lh=1.34, max_lines=3)
    choices = Image.new("RGBA", (TEXT_W, 130), (0, 0, 0, 0))
    a_, b_ = pill_img("길몽", 58, LABEL["길몽"], INK), pill_img("흉몽", 58, LABEL["흉몽"], INK)
    choices.alpha_composite(a_, (TEXT_W // 2 - a_.width - 40, (130 - a_.height) // 2))
    choices.alpha_composite(b_, (TEXT_W // 2 + 40, (130 - b_.height) // 2))
    vs = text_img("vs", 44, 700, SUB, shadow=False)
    choices.alpha_composite(vs, (TEXT_W // 2 - vs.width // 2, (130 - vs.height) // 2))
    els = _stack([(pill_img(f"{q.keyword} 꿈", 46, (54, 40, 96), LAV, 700), 0.0, "fade", 40),
                  (title, 0.1, "up", 70),
                  (choices, 0.4, "pop", 80)], SAFE_TOP, SAFE_BOTTOM - 260)
    for k, num in enumerate(("3", "2", "1")):
        els.append(El(text_img(num, 200, 900, MOON), CX, SAFE_BOTTOM - 300, 0.55 + k * 0.95, "stamp", 0.25,
                      t1=0.55 + (k + 1) * 0.95 - 0.05))
    scenes.append(Scene(3.6, els, mark=MARK, mark_color=LAV, kind="rest"))

    # 정답
    items = [
        (pill_img(f"정답은  {q.label}!", 76, LABEL[q.label], INK), 0.0, "stamp", 46),
        (para_img(q.title, 44, TEXT_W, 600, SUB, kind="sans", max_lines=2), 0.2, "up", 40),
        (moon_img(54), 0.35, "fade", 40),
        (para_img(q.text, 62, TEXT_W, 600, CREAM, kind="serif", lh=1.55, max_lines=5), 0.45, "up", 0),
    ]
    scenes.append(Scene(5.0, _stack(items, SAFE_TOP, SAFE_BOTTOM), mark=MARK,
                        mark_color=LABEL[q.label], tint=(150, 30, 40) if q.label == "흉몽" else None,
                        kind="warn" if q.label == "흉몽" else "rank1"))

    # 보너스
    for d in bonus:
        items = [
            (pill_img(f"{q.keyword} 꿈 하나 더", 44, (54, 40, 96), MOON, 700), 0.0, "fade", 36),
            (label_pill(d.label, 46), 0.1, "pop", 40),
            (para_img(d.title, 70, TEXT_W, 800, CREAM, kind="sans", lh=1.34, max_lines=3), 0.2, "up", 44),
            (para_img(d.text, 54, TEXT_W, 600, LAV, kind="serif", lh=1.55, max_lines=4), 0.5, "up", 0),
        ]
        scenes.append(Scene(4.0, _stack(items, SAFE_TOP, SAFE_BOTTOM), mark=MARK, mark_color=LAV, kind="rank2"))
    scenes.append(outro())

    cap = "\n".join([
        "이 꿈, 길몽일까 흉몽일까? 🌙",
        "",
        f"💭 {q.title}",
        "",
        "댓글로 먼저 맞혀보고, 정답은 영상에서 확인하세요 👇",
        f"보너스로 {q.keyword} 꿈 해몽도 더 있어요.",
        "",
        f"#꿈해몽 #꿈풀이 #해몽 #{q.keyword}꿈 #길몽 #흉몽 #꿈해몽퀴즈 #운세",
    ])
    meta = {"keyword": q.keyword, "dreams": [q.id] + [d.id for d in bonus], "format": "quiz", "answer": q.label}
    return scenes, cap, meta


def build(slot: str, d: date, style: str = reel.BGM_STYLE) -> Path:
    seed = d.toordinal() * 2 + (1 if slot == "pm" else 0)
    out = ROOT / "out" / d.isoformat() / f"dream_{slot}"
    if slot == "am":  # 아침편은 새 디자인 (dream_reel2.py: 흰 바탕, 꿈 그림, 결과로 시작하는 첫 화면)
        import dream_reel2 as v2
        scenes, cap, meta = v2.build_am(seed)
        total = reel.encode(scenes, out, seed, style, cover_at=(0, 2.2), frames=v2.LightFrames(), bar=v2.VIO)
    else:
        scenes, cap, meta = build_pm(seed)
        total = reel.encode(scenes, out, seed, style, cover_at=(0, 2.2), frames=frames(seed), bar=MOON)
    (out / "caption.txt").write_text(cap, encoding="utf-8")
    meta["date"] = d.isoformat()
    (out / "meta.json").write_text(json.dumps(meta, ensure_ascii=False), encoding="utf-8")
    mb = (out / "reel.mp4").stat().st_size / 1e6
    print(f"[dream_{slot}] {d} {meta['keyword']} {total:.1f}초 {mb:.1f}MB → {out.relative_to(ROOT).as_posix()}")
    return out


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("slot", choices=["am", "pm"])
    ap.add_argument("--date", help="YYYY-MM-DD (기본: 오늘 KST)")
    a = ap.parse_args()
    d = date.fromisoformat(a.date) if a.date else datetime.now(KST).date()
    out = build(a.slot, d)
    gh_out = os.getenv("GITHUB_OUTPUT")
    if gh_out:
        with open(gh_out, "a", encoding="utf-8") as f:
            f.write(f"reel={out.relative_to(ROOT).as_posix()}\n")


if __name__ == "__main__":
    main()
