"""2027 정미년 띠별 신년 운세. 게시는 종합편(0회) 한 편만 – 2026-12-21 17:30. 띠별 편은 쓰지 않고 남겨 둠.

  0회: 종합편 (표지 + 날씨별 띠 3개씩 4장 = 5장)
  1~12회: 쥐띠부터 돼지띠까지 하루 한 띠 (표지·총운·돈과 일·사람과 건강·열두 달 날씨·출생연도별 = 6장)
자체 규칙 (운세 사이트 문장을 쓰지 않음):
  한 해 날씨 = 띠 지지와 미(未)의 관계. 육합·삼합 맑음 / 토생금·같은 띠 구름 조금 / 그 밖의 오행 생극 흐림 / 충·형·원진 비 (해·파는 흐림)
  달별 날씨 = 같은 기준을 그달의 지지(1월 축 … 12월 자, 절기로 나눈 달)에 적용
문장은 data/newyear_2027.json. 그림은 운세 날씨(weather_sheet)와 띠 얼굴(zodiac_sheet)을 그대로 씀.
"""
from __future__ import annotations

import json
from datetime import date, timedelta
from functools import lru_cache
from pathlib import Path

from PIL import Image, ImageDraw

import advice as A
import render as R
import weather as WX

ROOT = Path(__file__).parent
W, H, M = 1080, 1350, 64
INK, WHITE, GRAY, SOFT = (28, 26, 30), (255, 255, 255), (105, 105, 115), (244, 245, 249)
YEAR, YEAR_JI = 2027, 7                 # 정미년
START = date(2026, 12, 22)              # 0회(종합편)가 나가는 날. 그 뒤 12일 동안 쥐띠 → 돼지띠
SUB = ["술술 풀리는 해", "무난한 해", "쉬어 가는 해", "조심하는 해"]
LEVEL = dict(육합=0, 삼합=0, 평받=1, 같음=1, 평비=2, 평누=2, 평줌=2, 평눌=2, 충=3, 원진=3, 형=3, 해=2, 파=2)
TAGS = "#신년운세 #2027년운세 #띠별운세 #정미년 #새해운세 #운세"
S = WX.F


def T(size: int, weight: int = 900):
    return R.font("serif", size, weight)


@lru_cache(maxsize=1)
def texts() -> dict:
    return json.loads((ROOT / "data" / "newyear_2027.json").read_text(encoding="utf-8"))["띠"]


def level(ji: int, z: int) -> int:
    return LEVEL[A.giryu(ji, z)]


def months(z: int) -> list[int]:
    return [level(m % 12, z) for m in range(1, 13)]


def episode(pub: date) -> int | None:
    n = (pub - START).days
    return n if 0 <= n <= 12 else None


def _birth(z: int) -> list[str]:
    return list(texts()[A.TTI[z]]["연생"])


# ── 그리기 도구 ─────────────────────────────────────────────────────────
def _wx(img, k, x, y, bw, bh):
    WX._icon(img, k, x, y, bw, bh)


def _para(dr, text, font, x, y, width, lh, fill=INK) -> int:
    for ln in R.wrap(text, font, width):
        dr.text((x, y), ln, font=font, fill=fill)
        y += lh
    return y


def _fit(text, mk, size, width, lines, lo=26):
    """lines 줄 안에 들어가는 가장 큰 글자 크기."""
    while size > lo and len(R.wrap(text, mk(size), width)) > lines:
        size -= 2
    return size


def _pill(dr, x, y, text, font, col, h, pad=28) -> int:
    w = int(font.getlength(text)) + pad * 2
    dr.rounded_rectangle([x, y, x + w, y + h], radius=h // 2, fill=col)
    dr.text((x + w / 2, y + h / 2), text, font=font, fill=WHITE, anchor="mm")
    return w


def _head(img, dr, z: int, k: int, title: str):
    """속장 머리: 날씨 색 띠 안에 띠 얼굴과 제목."""
    bg = WX.GROUPS[k][2]
    dr.rounded_rectangle([0, -60, W, 196], radius=56, fill=bg)
    ic = A.icon(A.TTI[z], 128)
    img.paste(ic, (M, 34), ic)
    dr.text((M + 156, 76), f"{A.TTI[z]}띠 {YEAR}", font=S(30, 800), fill=WX.GROUPS[k][3], anchor="lm")
    dr.text((M + 154, 128), title, font=S(52, 900), fill=INK, anchor="lm")
    _wx(img, k, W - M - 120, 44, 120, 108)


def _foot(dr, page: str):
    dr.text((M, H - 48), R.ACCOUNT, font=S(24, 500), fill=(140, 140, 148), anchor="lm")
    dr.text((W - M, H - 48), page, font=S(24, 700), fill=(140, 140, 148), anchor="rm")


# ── 띠별 편 ─────────────────────────────────────────────────────────────
def cover(z: int) -> Image.Image:
    name, t, k = A.TTI[z], texts()[A.TTI[z]], level(YEAR_JI, z)
    lab, _, bg, col = WX.GROUPS[k]
    img = Image.new("RGB", (W, H), WHITE)
    dr = ImageDraw.Draw(img)
    _pill(dr, M, 58, f"{YEAR} 정미년 신년 운세", S(30, 800), col, 60)
    WX._logo(img, W - M, 64)
    dr.text((M - 6, 150), f"{name}띠", font=T(168), fill=INK)
    sz = _fit(t["한마디"], T, 68, W - 2 * M, 1, 54)
    y = _para(dr, t["한마디"], T(sz), M, 392, W - 2 * M, round(sz * 1.3))
    py = max(y + 34, 560)
    ph = 1090 - py
    dr.rounded_rectangle([M, py, W - M, py + ph], radius=48, fill=bg)
    face = A.icon(name, min(330, ph - 80))
    img.paste(face, (M + 44, py + (ph - face.height) // 2), face)
    x = M + 44 + face.width + 48
    dr.text((x, py + ph / 2 - 118), "올해 날씨", font=S(32, 800), fill=col, anchor="lm")
    dr.text((x, py + ph / 2 - 36), lab, font=S(104 if len(lab) < 4 else 78, 900), fill=INK, anchor="lm")
    dr.text((x, py + ph / 2 + 56), SUB[k], font=S(34, 600), fill=(70, 70, 82), anchor="lm")
    _wx(img, k, W - M - 250, py + ph - 200, 210, 170)
    x, f = M, S(34, 800)
    for yr in _birth(z):
        x += _pill(dr, x, 1124, f"{yr}년생", f, col, 68, 22) + 10
    dr.text((M, H - 86), "돈·일·사람·건강과 열두 달 날씨는 옆으로 →", font=S(28, 700), fill=GRAY)
    return img


def total(z: int, page: str) -> Image.Image:
    t, k = texts()[A.TTI[z]], level(YEAR_JI, z)
    _, _, bg, col = WX.GROUPS[k]
    img = Image.new("RGB", (W, H), WHITE)
    dr = ImageDraw.Draw(img)
    _head(img, dr, z, k, "한 해 총운")
    sz = _fit(t["제목"], T, 66, W - 2 * M, 2, 48)
    y = _para(dr, t["제목"], T(sz), M - 2, 248, W - 2 * M, round(sz * 1.3)) + 30
    box = R.wrap(t["조심"], S(36, 700), W - 2 * M - 72)
    bh = 96 + len(box) * 52 + 34
    by = H - 96 - bh
    size = 52
    while size > 30 and len(R.wrap(t["총운"], S(size), W - 2 * M)) * round(size * 1.6) > by - y - 30:
        size -= 1
    _para(dr, t["총운"], S(size), M, y, W - 2 * M, round(size * 1.6), (45, 45, 55))
    dr.rounded_rectangle([M, by, W - M, by + bh], radius=36, fill=bg)
    dr.text((M + 36, by + 54), "조심할 한 가지", font=S(30, 900), fill=col, anchor="lm")
    _para(dr, t["조심"], S(36, 700), M + 36, by + 92, W - 2 * M - 72, 52)
    _foot(dr, page)
    return img


def duo(z: int, keys: tuple[str, str], labs: tuple[str, str], title: str, page: str) -> Image.Image:
    """두 주제를 위아래 칸에 나눠 담음 (돈·일 / 사람·건강)."""
    t, k = texts()[A.TTI[z]], level(YEAR_JI, z)
    img = Image.new("RGB", (W, H), WHITE)
    dr = ImageDraw.Draw(img)
    _head(img, dr, z, k, title)
    tones = [WX.GROUPS[k][2:], ((244, 245, 249), (70, 70, 85))]
    top, bot = 240, H - 100
    ph = (bot - top - 26) // 2
    size = 58   # 두 칸에 같은 글자 크기
    while size > 30 and any(len(R.wrap(t[key], S(size, 600), W - 2 * M - 80)) * round(size * 1.55) > ph - 190 for key in keys):
        size -= 1
    for n, (key, lab) in enumerate(zip(keys, labs)):
        y = top + n * (ph + 26)
        bg, col = tones[n]
        dr.rounded_rectangle([M, y, W - M, y + ph], radius=44, fill=bg)
        _pill(dr, M + 40, y + 40, lab, S(34, 900), col, 68, 30)
        _para(dr, t[key], S(size, 600), M + 40, y + 142, W - 2 * M - 80, round(size * 1.55))
    _foot(dr, page)
    return img


def calendar(z: int, page: str) -> Image.Image:
    k = level(YEAR_JI, z)
    ms = months(z)
    img = Image.new("RGB", (W, H), WHITE)
    dr = ImageDraw.Draw(img)
    _head(img, dr, z, k, "열두 달 날씨")
    g, cols = 16, 3
    cw, ch, y0 = (W - 2 * M - g * (cols - 1)) // cols, 206, 236
    for i, lv in enumerate(ms):
        lab, _, bg, col = WX.GROUPS[lv]
        x, y = M + (i % cols) * (cw + g), y0 + (i // cols) * (ch + g)
        dr.rounded_rectangle([x, y, x + cw, y + ch], radius=34, fill=bg)
        dr.text((x + 28, y + 52), f"{i + 1}월", font=S(46, 900), fill=INK, anchor="lm")
        dr.text((x + 28, y + ch - 46), lab, font=S(30, 800), fill=col, anchor="lm")
        _wx(img, lv, x + cw - 150, y + 36, 124, 124)
    y = y0 + 4 * (ch + g) + 8
    best = [f"{i + 1}월" for i, lv in enumerate(ms) if lv == min(ms)]
    care = [f"{i + 1}월" for i, lv in enumerate(ms) if lv == 3]
    dr.text((M, y + 20), "제일 맑은 달  " + "·".join(best), font=S(34, 800), fill=INK, anchor="lm")
    if care:
        dr.text((M, y + 70), "우산 챙길 달  " + "·".join(care), font=S(34, 800), fill=WX.GROUPS[3][3], anchor="lm")
    dr.text((M, y + 118), "달은 절기로 나눈 달이라 실제로는 그달 초순에 바뀝니다", font=S(24, 500), fill=GRAY, anchor="lm")
    _foot(dr, page)
    return img


def births(z: int, page: str, nxt: str) -> Image.Image:
    t, k = texts()[A.TTI[z]], level(YEAR_JI, z)
    _, _, bg, col = WX.GROUPS[k]
    img = Image.new("RGB", (W, H), WHITE)
    dr = ImageDraw.Draw(img)
    _head(img, dr, z, k, "출생연도별 한 줄")
    top, bot = 232, H - 280
    rh = (bot - top) // 5
    for n, (yr, line) in enumerate(t["연생"].items()):
        y = top + n * rh
        if n % 2 == 0:
            dr.rounded_rectangle([M, y, W - M, y + rh - 10], radius=30, fill=SOFT)
        _pill(dr, M + 22, y + (rh - 10) / 2 - 32, f"{yr}년생", S(32, 900), col, 64, 20)
        x = M + 200
        size = _fit(line, lambda s: S(s, 600), 34, W - M - 24 - x, 2, 26)
        lines = R.wrap(line, S(size, 600), W - M - 24 - x)
        lh = round(size * 1.42)
        ty = y + (rh - 10) / 2 - lh * (len(lines) - 1) / 2
        for i, ln in enumerate(lines):
            dr.text((x, ty + i * lh), ln, font=S(size, 600), fill=INK, anchor="lm")
    y = bot + 16
    dr.rounded_rectangle([M, y, W - M, y + 150], radius=40, fill=bg)
    dr.text((M + 40, y + 50), f"주변 {A.TTI[z]}띠에게 보내 주세요", font=S(40, 900), fill=INK, anchor="lm")
    dr.text((M + 40, y + 104), nxt, font=S(28, 700), fill=col, anchor="lm")
    _foot(dr, page)
    return img


def build_zodiac(z: int, out: Path) -> tuple[list[Path], str]:
    name, t, k = A.TTI[z], texts()[A.TTI[z]], level(YEAR_JI, z)
    nxt = f"내일 저녁 5시 30분에는 {A.TTI[z + 1]}띠 편이 올라옵니다" if z < 11 else "열두 띠 편이 모두 올라왔습니다. 프로필에서 다른 띠도 보세요"
    imgs = [cover(z), total(z, "2 / 6"), duo(z, ("돈", "일"), ("돈", "일과 직장"), "돈과 일", "3 / 6"),
            duo(z, ("사람", "건강"), ("사람과 연애", "건강"), "사람과 건강", "4 / 6"), calendar(z, "5 / 6"), births(z, "6 / 6", nxt)]
    files = [R.save(im, out / f"{i:02d}.jpg") for i, im in enumerate(imgs, 1)]
    yrs = "·".join(_birth(z))
    cap = "\n".join([
        f"{YEAR}년 {name}띠 신년 운세 ({yrs}년생)",
        f"{name}띠의 올해 날씨는 {WX.GROUPS[k][0]}. {t['한마디']}입니다.", "",
        t["총운"], "",
        f"돈: {t['돈']}", f"일: {t['일']}", f"사람: {t['사람']}", f"건강: {t['건강']}", "",
        f"댓글에 태어난 해를 남겨 주세요. 주변 {name}띠에게도 보내 주세요.",
        nxt + ".", "",
        f"{TAGS} #{name}띠 #{name}띠운세",
    ])
    (out / "caption.txt").write_text(cap, encoding="utf-8")
    return files, cap


# ── 종합편 ──────────────────────────────────────────────────────────────
def all_cover(groups) -> Image.Image:
    img = Image.new("RGB", (W, H), WHITE)
    dr = ImageDraw.Draw(img)
    dr.text((M, 56), "정미년 · 양의 해", font=S(32, 700), fill=(120, 120, 125))
    dr.text((M, 100), f"{YEAR} 띠별 운세 날씨", font=S(88, 900), fill=INK)
    g = 16
    cw, ch, y0 = (W - 2 * M - g) // 2, 468, 250
    for k, (lab, _, bg, col) in enumerate(WX.GROUPS):
        x, y = M + (k % 2) * (cw + g), y0 + (k // 2) * (ch + g)
        dr.rounded_rectangle([x, y, x + cw, y + ch], radius=40, fill=bg)
        _wx(img, k, x + 28, y + 28, 210, 190)
        dr.text((x + 256, y + 78), lab, font=S(56 if len(lab) < 4 else 46, 900), fill=INK)
        dr.text((x + 256, y + 150), SUB[k], font=S(26, 600), fill=(80, 80, 90))
        cx, cy, h = x + 28, y + 252, 82
        for z in groups[k]:
            f = S(44, 800)
            w = f.getlength(A.TTI[z] + "띠") + 56
            if cx + w > x + cw - 20:
                cx, cy = x + 28, cy + h + 14
            dr.rounded_rectangle([cx, cy, cx + w, cy + h], radius=h // 2, fill=col)
            dr.text((cx + w / 2, cy + h / 2), A.TTI[z] + "띠", font=f, fill=WHITE, anchor="mm")
            cx += w + 12
    dr.text((M, H - 86), "내 띠의 새해 풀이는 옆으로 →", font=S(28, 700), fill=GRAY)
    WX._logo(img, W - M, H - 98)
    return img


def all_detail(k: int, zs: list[int], page: str) -> Image.Image:
    lab, _, bg, col = WX.GROUPS[k]
    img = Image.new("RGB", (W, H), WHITE)
    dr = ImageDraw.Draw(img)
    dr.rounded_rectangle([0, -60, W, 210], radius=56, fill=bg)
    _wx(img, k, M, 30, 170, 150)
    dr.text((M + 200, 104), f"{YEAR}년 {lab}", font=S(64, 900), fill=INK, anchor="lm")
    top, bot = 250, H - 96
    rh = (bot - top) // 3
    for n, z in enumerate(zs):
        t, y = texts()[A.TTI[z]], top + n * rh
        ic = A.icon(A.TTI[z], 110)
        dr.ellipse([M, y, M + 110, y + 110], fill=bg)
        img.paste(ic.resize((98, 98), Image.LANCZOS), (M + 6, y + 6), ic.resize((98, 98), Image.LANCZOS))
        w = _pill(dr, M + 132, y + 6, A.TTI[z] + "띠", S(38, 900), col, 62, 24)
        dr.text((M + 132 + w + 18, y + 37), " ".join(f"{yr}" for yr in _birth(z)) + "년생", font=S(26, 600), fill=GRAY, anchor="lm")
        dr.text((M + 132, y + 76), t["제목"], font=T(_fit(t["제목"], T, 44, W - M - (M + 132), 1, 32)), fill=INK)
        first = ". ".join(t["총운"].split(". ")[:2]).rstrip(".") + "."
        size = _fit(first, lambda s: S(s), 34, W - 2 * M, 3, 26)
        yy = _para(dr, first, S(size), M, y + 146, W - 2 * M, round(size * 1.38), (50, 50, 60))
        ms = months(z)
        best = "·".join(f"{i + 1}월" for i, lv in enumerate(ms) if lv == min(ms))
        dr.text((M, yy + 18), "제일 맑은 달", font=S(26, 900), fill=col, anchor="lm")
        dr.text((M + 160, yy + 18), best, font=S(28, 700), fill=INK, anchor="lm")
    _foot(dr, page)
    return img


def build_all(out: Path) -> tuple[list[Path], str]:
    groups = [[z for z in range(12) if level(YEAR_JI, z) == k] for k in range(4)]
    imgs = [all_cover(groups)] + [all_detail(k, groups[k], f"{k + 2} / 5") for k in range(4)]
    files = [R.save(im, out / f"{i:02d}.jpg") for i, im in enumerate(imgs, 1)]
    sunny = "·".join(A.TTI[z] + "띠" for z in groups[0])
    cap = "\n".join([
        f"{YEAR}년 정미년 띠별 운세 날씨",
        f"새해 맑음은 {sunny}!",
        "내 띠의 날씨를 찾고, 옆으로 넘겨 한 해 풀이와 제일 맑은 달을 확인해 보세요.", "",
        "댓글에 내 띠와 새해 날씨를 남겨 보세요. 예) 말띠 맑음", "",
        TAGS,
    ])
    (out / "caption.txt").write_text(cap, encoding="utf-8")
    return files, cap


def build(d: date, out: Path) -> tuple[list[Path], str]:
    """d = 저녁 슬롯의 대상 날짜(게시 다음 날). 게시일로 몇 회인지 정함."""
    return build_all(out)   # 종합편 한 편만 게시 (2026-12-21 결정). 띠별 편(build_zodiac)은 만들어만 둠


if __name__ == "__main__":
    import sys

    base = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "out" / "newyear"
    build_all(base / "00")
    for z in range(12):
        build_zodiac(z, base / f"{z + 1:02d}")
        print(A.TTI[z], WX.GROUPS[level(YEAR_JI, z)][0], [WX.GROUPS[m][0][0] for m in months(z)])
