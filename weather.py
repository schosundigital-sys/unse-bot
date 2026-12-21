"""운세 날씨 – 12띠를 맑음·구름 조금·흐림·비로 나눈 5장짜리 캐러셀.

  1장: 네 칸 표지,  2~5장: 날씨별 띠 3개 풀이(총평 + 출생연도별 한 줄).
날씨 구분은 hook.rank 의 운세 문장 점수 순위를 위에서부터 3개씩 나눈 것.
그림(assets/weather_sheet.png)은 2×2 한 장이며 흰 바탕을 투명하게 바꿔 잘라 씁니다.
"""
from __future__ import annotations

from datetime import date
from functools import lru_cache
from pathlib import Path

from PIL import Image, ImageChops, ImageDraw

import fortune
import hook
import render as R

ROOT = Path(__file__).parent
W, H, M = 1080, 1350, 64
INK, WHITE, GRAY = (28, 26, 30), (255, 255, 255), (110, 110, 115)
WEEKDAY = "월화수목금토일"
# (이름, 한 줄 설명, 칸 바탕색, 띠 이름 색)
GROUPS = [
    ("맑음", "술술 풀리는 날", (222, 236, 248), (222, 84, 60)),
    ("구름 조금", "무난한 하루", (236, 230, 247), (124, 96, 190)),
    ("흐림", "쉬어 가는 날", (252, 226, 233), (36, 52, 92)),
    ("비", "조심하는 날", (220, 240, 234), (47, 127, 121)),
]
TAGS = "#오늘의운세 #운세날씨 #띠별운세 #운세"


def F(size: int, weight: int = 400):
    return R.font("sans", size, weight)


@lru_cache(maxsize=1)
def icons() -> tuple[Image.Image, ...]:
    sh = Image.open(ROOT / "assets" / "weather_sheet.png").convert("RGB")
    w, h = sh.size
    out = []
    for qx, qy in ((0, 0), (1, 0), (0, 1), (1, 1)):
        im = sh.crop((qx * w // 2, qy * h // 2, (qx + 1) * w // 2, (qy + 1) * h // 2))
        diff = ImageChops.difference(im, Image.new("RGB", im.size, WHITE)).convert("L")
        a = diff.point(lambda v: 0 if v < 10 else min(255, (v - 10) * 12))
        im = im.convert("RGBA")
        im.putalpha(a)
        out.append(im.crop(a.getbbox()))
    return tuple(out)


def _icon(img, k, x, y, bw, bh):
    im = icons()[k]
    s = min(bw / im.width, bh / im.height)
    im = im.resize((round(im.width * s), round(im.height * s)), Image.LANCZOS)
    img.paste(im, (x + (bw - im.width) // 2, y + (bh - im.height) // 2), im)


def _logo(img, right, y, h=44):
    lg = Image.open(R.LOGO).convert("RGBA")
    lg = lg.resize((round(lg.width * h / lg.height), h), Image.LANCZOS)
    img.paste(lg, (right - lg.width, y), lg)


def cover(d: date, groups) -> Image.Image:
    img = Image.new("RGB", (W, H), WHITE)
    dr = ImageDraw.Draw(img)
    dr.text((M, 56), f"{d.month}월 {d.day}일 {WEEKDAY[d.weekday()]}요일", font=F(32, 700), fill=(120, 120, 125))
    dr.text((M, 100), "오늘의 운세 날씨", font=F(96, 900), fill=INK)
    g = 16
    cw, ch, y0 = (W - 2 * M - g) // 2, 468, 250
    for k, (lab, sub, bg, col) in enumerate(GROUPS):
        x, y = M + (k % 2) * (cw + g), y0 + (k // 2) * (ch + g)
        dr.rounded_rectangle([x, y, x + cw, y + ch], radius=40, fill=bg)
        _icon(img, k, x + 28, y + 28, 210, 190)
        dr.text((x + 256, y + 78), lab, font=F(56 if len(lab) < 4 else 46, 900), fill=INK)
        dr.text((x + 256, y + 150), sub, font=F(26, 600), fill=(80, 80, 90))
        cx, cy, h = x + 28, y + 252, 82
        for z in groups[k]:
            f = F(44, 800)
            w = f.getlength(z.name) + 56
            if cx + w > x + cw - 20:
                cx, cy = x + 28, cy + h + 14
            dr.rounded_rectangle([cx, cy, cx + w, cy + h], radius=h // 2, fill=col)
            dr.text((cx + w / 2, cy + h / 2), z.name, font=f, fill=WHITE, anchor="mm")
            cx += w + 12
    dr.text((M, H - 86), "띠별 자세한 풀이는 옆으로 →", font=F(28, 700), fill=GRAY)
    _logo(img, W - M, H - 98)
    return img


def _detail(d: date, k: int, zs, page: str, s: float, tips=None):
    lab, _, bg, col = GROUPS[k]
    img = Image.new("RGB", (W, H), WHITE)
    dr = ImageDraw.Draw(img)
    dr.rounded_rectangle([0, -60, W, 210], radius=56, fill=bg)
    _icon(img, k, M, 30, 170, 150)
    dr.text((M + 200, 104), f"오늘 {lab}", font=F(64, 900), fill=INK, anchor="lm")
    dr.text((W - M, 104), f"{d.month}.{d.day} {WEEKDAY[d.weekday()]}", font=F(30, 700), fill=(80, 80, 90), anchor="rm")
    y = 246
    for z in zs:
        f = F(int(40 * s), 800)
        w, h = f.getlength(z.name) + int(48 * s), int(64 * s)
        dr.rounded_rectangle([M, y, M + w, y + h], radius=h // 2, fill=col)
        dr.text((M + w / 2, y + h / 2), z.name, font=f, fill=WHITE, anchor="mm")
        y += h + int(14 * s)
        fs = F(int(32 * s), 700)
        for ln in R.wrap(z.summary, fs, W - 2 * M):
            dr.text((M, y), ln, font=fs, fill=INK)
            y += int(46 * s)
        y += int(8 * s)
        fy, ft, cx = F(int(27 * s), 800), F(int(28 * s), 400), int(128 * s)
        for yr, t in z.years:
            dr.text((M, y), yr, font=fy, fill=col)
            for ln in R.wrap(t, ft, W - 2 * M - cx):
                dr.text((M + cx, y), ln, font=ft, fill=(50, 50, 58))
                y += int(40 * s)
            y += int(6 * s)
        if tips:  # 처세 한 줄 (advice.py 의 64괘 문장). 칸 바탕색 띠 안에 넣음
            ft, fl = F(int(28 * s), 700), F(int(24 * s), 900)
            lab = "이렇게 해보세요"
            lw = int(fl.getlength(lab)) + int(26 * s)
            lines = R.wrap(tips[z.name], ft, W - 2 * M - lw - int(56 * s))
            bh = int(40 * s) * len(lines) + int(30 * s)
            y += int(8 * s)
            dr.rounded_rectangle([M, y, W - M, y + bh], radius=int(24 * s), fill=bg)
            dr.text((M + int(28 * s), y + int(15 * s) + int(20 * s)), lab, font=fl, fill=col, anchor="lm")
            for i, ln in enumerate(lines):
                dr.text((M + int(28 * s) + lw, y + int(15 * s) + int(20 * s) + i * int(40 * s)), ln, font=ft, fill=INK, anchor="lm")
            y += bh
        y += int(30 * s)
    dr.text((M, H - 70), R.ACCOUNT, font=F(24, 500), fill=(130, 130, 135))
    dr.text((W - M, H - 70), page, font=F(24, 700), fill=(130, 130, 135), anchor="ra")
    return img, y


def detail(d: date, k: int, zs, page: str, tips=None) -> Image.Image:
    s = 1.15  # 한 장에 들어가는 가장 큰 글자 크기를 찾음
    while s > 0.6 and _detail(d, k, zs, page, s, tips)[1] > H - 96 + int(30 * s):
        s -= 0.03
    return _detail(d, k, zs, page, s, tips)[0]


def tips_for(d: date, groups) -> dict:
    """띠 이름 → 처세 한 줄. 맑음은 나서도 되는 날(A), 비는 삼가는 날(S)로 보고 문장을 고름."""
    import advice
    ij = advice.iljin(d)
    names = [n for n, _ in fortune.ZODIAC]
    return {z.name: advice.cheose(ij, names.index(z.name), "ANNS"[k])["글"] for k in range(4) for z in groups[k]}


def build(d: date, out: Path) -> tuple[list[Path], str]:
    ranked = hook.rank(fortune.fetch(d), seed=d.toordinal())
    groups = [[r.z for r in ranked[k * 3:k * 3 + 3]] for k in range(4)]
    files = [R.save(cover(d, groups), out / "01.jpg")]
    tips = tips_for(d, groups)
    for k in range(4):
        files.append(R.save(detail(d, k, groups[k], f"{k + 2} / 5", tips), out / f"{k + 2:02d}.jpg"))
    sunny = "·".join(z.name for z in groups[0])
    cap = "\n".join([
        f"{R.date_label(d)} 오늘의 운세 날씨",
        f"오늘 맑음은 {sunny}!",
        "내 띠의 날씨를 찾고, 옆으로 넘겨 풀이를 확인해 보세요.",
        "댓글에 내 띠와 오늘 날씨를 남겨 보세요. 예) 토끼띠 맑음",
        "",
        TAGS,
    ])
    (out / "caption.txt").write_text(cap, encoding="utf-8")
    return files, cap
