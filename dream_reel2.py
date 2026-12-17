"""꿈해몽 릴스 새 디자인. 아침 길몽 모음은 dream_reel.py 가 이 파일의 build_am 을 씀 (밤 퀴즈 build_pm 은 시안만).
단독 실행: python dream_reel2.py [am|pm] [--date 2026-12-18] → out/<날짜>/dream_am_v2
바뀐 점: 첫 화면을 그날 가장 좋은 꿈의 결과("돈 들어오는 꿈")로 시작, 흰 바탕 + 색 상자, 마지막에 보내기 유도.
"""
from __future__ import annotations

import argparse
import json
import math
import re
from datetime import date, datetime
from pathlib import Path

from functools import lru_cache

from PIL import Image, ImageChops, ImageDraw

import dream
import reel
import weather
from reel import ACCOUNT, CX, KST, SAFE_BOTTOM, SAFE_TOP, El, Scene, _stack, pill_img, text_img
from render import LOGO, font, wrap

ROOT = Path(__file__).parent
W, H = reel.W, reel.H
PW = 880  # 상자 너비
MID = reel.W // 2  # 화면 정중앙 (예전 릴스는 오른쪽 버튼을 피해 520)
INK, WHITE, GRAY = (28, 26, 30), (255, 255, 255), (105, 105, 115)
TOM, VIO, TEAL, NAVY = (222, 84, 60), (124, 96, 190), (47, 127, 121), (36, 52, 92)
T_LIL, T_MINT, T_PINK, T_SKY = (236, 230, 247), (220, 240, 234), (252, 226, 233), (222, 236, 248)
# 가장 좋은 꿈의 풀이에서 찾아 첫 화면에 쓰는 말 (앞에 있을수록 먼저)
PAYOFF = [("횡재", "횡재하는 꿈"), ("큰돈", "큰돈 들어오는 꿈"), ("돈을 벌", "돈 버는 꿈"), ("부자", "부자 되는 꿈"), ("재물", "재물 들어오는 꿈"),
          ("합격", "합격하는 꿈"), ("승진", "승진하는 꿈"), ("출세", "출세하는 꿈"), ("당선", "당선되는 꿈"), ("취직", "취직하는 꿈"),
          ("귀인", "귀인 만나는 꿈"), ("경사", "경사 나는 꿈"), ("명예", "이름 알리는 꿈"), ("소원", "소원 이루는 꿈"), ("성공", "일이 잘되는 꿈")]


def payoff(text: str) -> str:
    return next((p for k, p in PAYOFF if k in text), "좋은 일 생기는 꿈")


def balanced(text: str, f, width: int) -> list[str]:
    """줄 수는 그대로 두고 줄 길이를 고르게 나눔 (마지막 줄에 한두 글자만 남는 것을 막음)."""
    lines = wrap(text, f, width)
    if len(lines) < 2:
        return lines
    lo, hi = int(max(f.getlength(w) for w in text.split(" "))), width
    while hi - lo > 8:  # 같은 줄 수가 나오는 가장 좁은 너비를 찾음
        mid = (lo + hi) // 2
        if len(wrap(text, f, mid)) <= len(lines):
            hi = mid
        else:
            lo = mid
    return wrap(text, f, hi)


def para(text, size, width, weight=500, color=INK, lh=1.42, max_lines=4, center=True, kind="serif") -> Image.Image:
    f = font(kind, size, weight)
    while size > 30 and len(wrap(text, f, width)) > max_lines:  # 넘치면 자르지 않고 글자를 줄임
        size -= 2
        f = font(kind, size, weight)
    lines = balanced(text, f, width)
    step = int(size * lh)
    im = Image.new("RGBA", (width, step * len(lines) + 8), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    for i, ln in enumerate(lines):
        d.text(((width - f.getlength(ln)) / 2 if center else 0, i * step), ln, font=f, fill=color)
    return im


def fit_text(text, size, weight, color, width, lo=70) -> Image.Image:
    while size > lo and font("sans", size, weight).getlength(text) > width:
        size -= 4
    return text_img(text, size, weight, color, shadow=False)


def panel(items, bg, pad=52, gap=30, radius=56) -> Image.Image:
    """색 상자 안에 그림들을 쌓음."""
    h = pad * 2 + sum(im.height for im in items) + gap * (len(items) - 1)
    im = Image.new("RGBA", (PW, h), (0, 0, 0, 0))
    ImageDraw.Draw(im).rounded_rectangle([0, 0, PW - 1, h - 1], radius=radius, fill=(*bg, 255))
    y = pad
    for it in items:
        im.alpha_composite(it, (pad, y))
        y += it.height + gap
    return im


def night_img(size: int) -> Image.Image:
    """초승달과 구름 (구름은 운세 날씨 그림에서 가져옴)."""
    im = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    m = Image.new("L", (size, size), 0)
    d = ImageDraw.Draw(m)
    r = int(size * 0.62)
    d.ellipse([size * 0.30, 0, size * 0.30 + r, r], fill=255)
    d.ellipse([size * 0.48, -size * 0.06, size * 0.48 + r, r * 0.92], fill=0)
    im.paste(Image.new("RGBA", (size, size), (*VIO, 255)), (0, 0), m)
    c = weather.icons()[2]
    c = c.resize((int(size * 0.78), int(size * 0.78 * c.height / c.width)), Image.LANCZOS)
    im.alpha_composite(c, (0, size - c.height))
    return im


SHEETS = {"a": "돼지 호랑이 물고기 고양이 토끼 독수리 공작새 봉황 뱀 용 개 소".split(),
          "b": "나무 열매 꽃 과일 고기 과자 돈 보석 자동차 배 비행기 시계".split(),
          "c": "의자 책상 신발 이불 손 얼굴 조상 군인 친구 아기 이 똥".split(),
          "d": "머리 다리 남편 사자 시험 원숭이 사랑 보리 싸움 경찰관 임신 침대".split(),
          "e": "눈 채소 키스 쥐 머리카락 선생님 콩 안경 부모 쌀 어린아이 입".split(),
          "f": "버스 코 말 택시 동전 연예인 장신구 목 밥 맹수 계란 베개".split(),
          "g": "닭 할아버지 떡 술 불 물 집 산 별 달 해 열쇠".split()}
ALIAS = {"지폐": "돈"}


@lru_cache(maxsize=None)
def _cut(sheet: str, i: int) -> Image.Image:
    sh = Image.open(ROOT / "assets" / f"dream_sheet_{sheet}.png").convert("RGB")
    cw, ch = sh.width // 4, sh.height // 3
    im = sh.crop((i % 4 * cw, i // 4 * ch, (i % 4 + 1) * cw, (i // 4 + 1) * ch))
    box = ImageChops.difference(im, Image.new("RGB", im.size, WHITE)).convert("L").point(lambda v: 255 if v > 12 else 0).getbbox()
    return im.crop(box) if box else im


def kw_img(kw: str, size: int) -> Image.Image:
    """꿈 키워드 그림 (코덱스가 그린 4×3 시트). 그림이 없는 키워드는 달과 구름."""
    kw = ALIAS.get(kw, kw)
    hit = next(((s, v.index(kw)) for s, v in SHEETS.items() if kw in v), None)
    if not hit or not (ROOT / "assets" / f"dream_sheet_{hit[0]}.png").exists():
        return night_img(int(size * 0.8))
    im = _cut(*hit)
    k = size * 0.66 / max(im.size)
    im = im.resize((round(im.width * k), round(im.height * k)), Image.LANCZOS)
    out = Image.new("RGBA", (size * 2, size * 2), (0, 0, 0, 0))
    d = ImageDraw.Draw(out)
    d.ellipse([0, 0, size * 2 - 1, size * 2 - 1], fill=(*T_LIL, 255))
    d.ellipse([size * 0.12, size * 0.12, size * 1.88, size * 1.88], fill=(*WHITE, 255))
    out = out.resize((size, size), Image.LANCZOS)
    mask = ImageChops.difference(im, Image.new("RGB", im.size, WHITE)).convert("L").point(lambda v: 255 if v > 10 else 0)  # 시트의 흰 바탕은 빼고 붙임
    out.paste(im, ((size - im.width) // 2, (size - im.height) // 2), mask)
    return out


def logo_plain(h: int) -> Image.Image:
    lg = Image.open(LOGO).convert("RGBA")
    return lg.resize((round(lg.width * h / lg.height), h), Image.LANCZOS)


class LightFrames:
    """흰 바탕. 모서리에 옅은 색 원 두 개가 천천히 움직임."""

    def __init__(self):
        self.base = Image.new("RGBA", (W, H), (*WHITE, 255))
        self.blobs = []
        for col, size in ((T_LIL, 760), (T_PINK, 620)):
            b = Image.new("RGBA", (size, size), (0, 0, 0, 0))
            ImageDraw.Draw(b).ellipse([0, 0, size - 1, size - 1], fill=(*col, 255))
            self.blobs.append(b)

    def background(self, t: float, sc: Scene, st: float) -> Image.Image:
        im = self.base.copy()
        im.alpha_composite(self.blobs[0], (int(W - 420 + math.sin(t * 0.5) * 26), int(-380 + math.cos(t * 0.4) * 22)))
        im.alpha_composite(self.blobs[1], (int(-330 + math.cos(t * 0.45) * 24), int(H - 330 + math.sin(t * 0.5) * 20)))
        return im


def build_am(seed: int):
    kw, ds = dream.pick_collection(seed)  # 점점 더 좋은 꿈 순서
    n, best = len(ds), ds[-1]
    pay = payoff(best.text)
    scenes = []

    # 훅: 첫 프레임부터 결과가 보임
    items = [
        (kw_img(kw, 340), -1.0, "fade", 40),
        (text_img(f"{kw} 꿈 중에", 104, 900, INK, shadow=False), -1.0, "fade", 0),
        (fit_text(pay, 150, 900, TOM, PW), -1.0, "fade", 10),
        (text_img("따로 있습니다", 104, 900, INK, shadow=False), 0.35, "up", 70),
        (pill_img(f"{n}가지 중 마지막이 제일 좋은 꿈", 46, NAVY, WHITE, 800), 0.9, "pop", 0),
    ]
    scenes.append(Scene(2.6, _stack(items, SAFE_TOP, SAFE_BOTTOM, MID), kind="hook"))

    for i, d in enumerate(ds, 1):
        last = i == n
        col, bg = (TOM, T_PINK) if last else (TEAL, T_MINT) if d.label != "태몽" else (VIO, T_LIL)
        head = pill_img("제일 좋은 꿈" if last else f"{d.label}  {i} / {n}", 50, col, WHITE, 800)
        body = panel([para(d.text, 56, PW - 104, 600, (40, 40, 50), lh=1.55, max_lines=5)], bg)
        items = [
            (head, 0.0, "pop", 44),
            (para(d.title, 82, PW, 900, INK, lh=1.3, max_lines=3, center=True), 0.1, "up", 56),
            (body, 0.4, "up", 0),
        ]
        scenes.append(Scene(4.4, _stack(items, SAFE_TOP, SAFE_BOTTOM, MID), kind="rank1" if last else "rank2"))

    items = [
        (kw_img(kw, 260), 0.0, "pop", 40),
        (text_img(f"{kw} 꿈 꾼 사람에게", 84, 900, INK, shadow=False), 0.1, "up", 4),
        (text_img("보내 주세요", 110, 900, TOM, shadow=False), 0.25, "up", 60),
        (panel([para("저장해 두면 꿈 꾼 날 다시 찾아보기 좋습니다", 46, PW - 104, 700, NAVY, max_lines=2, kind="sans")], T_SKY), 0.5, "up", 60),
        (logo_plain(90), 0.75, "fade", 20),
        (text_img(ACCOUNT, 50, 700, GRAY, shadow=False), 0.85, "fade", 0),
    ]
    scenes.append(Scene(2.8, _stack(items, SAFE_TOP, SAFE_BOTTOM, MID), kind="outro"))

    cap = "\n".join([
        f"{kw} 꿈 중에 {pay}은 따로 있습니다.",
        "",
        *[f"{i}. {d.title}\n→ {d.text}" for i, d in enumerate(ds, 1)],
        "",
        f"{kw} 꿈 꾼 사람에게 보내 주세요.",
        "",
        f"#꿈해몽 #꿈풀이 #해몽 #{kw}꿈 #{kw}꿈해몽 #길몽 #꿈 #운세",
    ])
    return scenes, cap, {"keyword": kw, "dreams": [d.id for d in ds], "format": "collection"}


def outro(kw: str) -> Scene:
    items = [
        (kw_img(kw, 260), 0.0, "pop", 40),
        (text_img(f"{kw} 꿈 꾼 사람에게", 84, 900, INK, shadow=False), 0.1, "up", 4),
        (text_img("보내 주세요", 110, 900, TOM, shadow=False), 0.25, "up", 60),
        (panel([para("저장해 두면 꿈 꾼 날 다시 찾아보기 좋습니다", 46, PW - 104, 700, NAVY, max_lines=2, kind="sans")], T_SKY), 0.5, "up", 60),
        (logo_plain(90), 0.75, "fade", 20),
        (text_img(ACCOUNT, 50, 700, GRAY, shadow=False), 0.85, "fade", 0),
    ]
    return Scene(2.8, _stack(items, SAFE_TOP, SAFE_BOTTOM, MID), kind="outro")


def build_pm(seed: int):
    q, bonus = dream.pick_quiz(seed)
    LCOL = {"길몽": (TEAL, T_MINT), "태몽": (VIO, T_LIL), "흉몽": (TOM, T_PINK), "보통": (NAVY, T_SKY)}
    twist = next((d for d in bonus if d.label != q.label and d.label in ("길몽", "흉몽")), None)
    scenes = []

    # 훅 + 문제: 첫 프레임부터 꿈 제목이 보이고, 바로 3·2·1
    choices = Image.new("RGBA", (PW, 150), (0, 0, 0, 0))
    a_, b_ = pill_img("길몽", 66, TEAL, WHITE), pill_img("흉몽", 66, TOM, WHITE)
    vs = text_img("일까", 50, 800, GRAY, shadow=False)
    x = (PW - a_.width - b_.width - vs.width - 60) // 2
    for im in (a_, vs, b_):
        choices.alpha_composite(im, (x, (150 - im.height) // 2))
        x += im.width + 30
    els = _stack([(kw_img(q.keyword, 300), -1.0, "fade", 36),
                  (para(q.title, 86, PW, 900, INK, lh=1.3, max_lines=3, center=True), -1.0, "fade", 50),
                  (choices, -1.0, "fade", 0)], SAFE_TOP, SAFE_BOTTOM - 300, MID)
    for k, num in enumerate(("3", "2", "1")):
        els.append(El(text_img(num, 220, 900, VIO, shadow=False), MID, SAFE_BOTTOM - 330, 1.1 + k * 0.9, "stamp", 0.25,
                      t1=1.1 + (k + 1) * 0.9 - 0.05))
    scenes.append(Scene(3.9, els, kind="hook"))

    # 정답
    col, bg = LCOL[q.label]
    items = [
        (pill_img(f"정답은 {q.label}", 84, col, WHITE), 0.0, "stamp", 50),
        (para(q.title, 46, PW, 700, GRAY, max_lines=2, center=True, kind="sans"), 0.2, "up", 44),
        (panel([para(q.text, 60, PW - 104, 600, (40, 40, 50), lh=1.55, max_lines=6)], bg), 0.4, "up", 0),
    ]
    scenes.append(Scene(5.2, _stack(items, SAFE_TOP, SAFE_BOTTOM, MID), kind="warn" if q.label == "흉몽" else "rank1"))

    # 같은 키워드 꿈 더
    for d in bonus:
        col, bg = LCOL[d.label]
        head = "이건 정반대입니다" if d is twist else f"{q.keyword} 꿈 하나 더"
        items = [
            (text_img(head, 58, 900, col if d is twist else GRAY, shadow=False), 0.0, "fade", 30),
            (pill_img(d.label, 54, col, WHITE), 0.1, "pop", 44),
            (para(d.title, 76, PW, 900, INK, lh=1.3, max_lines=3, center=True), 0.2, "up", 50),
            (panel([para(d.text, 54, PW - 104, 600, (40, 40, 50), lh=1.55, max_lines=5)], bg), 0.5, "up", 0),
        ]
        scenes.append(Scene(4.2, _stack(items, SAFE_TOP, SAFE_BOTTOM, MID), kind="rank2"))
    scenes.append(outro(q.keyword))

    cap = "\n".join([
        f"{q.title}, 길몽일까 흉몽일까.",
        "",
        "댓글에 먼저 답을 남기고 영상에서 확인해 보세요.",
        f"{q.keyword} 꿈 풀이가 {len(bonus)}개 더 있습니다.",
        "",
        f"#꿈해몽 #꿈풀이 #해몽 #{q.keyword}꿈 #길몽 #흉몽 #꿈해몽퀴즈 #운세",
    ])
    return scenes, cap, {"keyword": q.keyword, "dreams": [q.id] + [d.id for d in bonus], "format": "quiz", "answer": q.label}


def build(d: date, slot: str = "am") -> Path:
    seed = d.toordinal() * 2 + (1 if slot == "pm" else 0)
    scenes, cap, meta = (build_pm if slot == "pm" else build_am)(seed)
    out = ROOT / "out" / d.isoformat() / f"dream_{slot}_v2"
    total = reel.encode(scenes, out, seed, reel.BGM_STYLE, cover_at=(0, 2.2), frames=LightFrames(), bar=VIO)
    (out / "caption.txt").write_text(cap, encoding="utf-8")
    print(f"[dream_{slot}_v2] {d} {meta['keyword']} {total:.1f}초 → {out.relative_to(ROOT).as_posix()}")
    return out


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("slot", nargs="?", default="am", choices=["am", "pm"])
    ap.add_argument("--date")
    a = ap.parse_args()
    build(date.fromisoformat(a.date) if a.date else datetime.now(KST).date(), a.slot)
