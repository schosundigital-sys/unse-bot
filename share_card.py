"""매일 바뀌는 연애 콘텐츠를 카드뉴스(1080x1350)로. 내용과 편성은 share_reel.py 와 같고 표지를 따로 그림.
표지 목표: 작은 썸네일로 봐도 연애 이야기인 것이 보이게 (분홍 판 + 하트 + 큰 그림 + 질문형 제목).

  python share_card.py --date 2026-12-22            → out/cards/<날짜>/01.jpg ...
  python share_card.py --date 2026-12-21 --days 7
"""
from __future__ import annotations

import argparse
import math
import random
from datetime import date, datetime, timedelta
from functools import lru_cache
from pathlib import Path

from PIL import Image, ImageChops, ImageDraw

import reel
import share_reel as S
from dream_reel2 import GRAY, INK, NAVY, T_LIL, T_MINT, T_PINK, T_SKY, TEAL, TOM, VIO, WHITE, fit_text, kw_img, logo_plain
from reel import ACCOUNT, KST, pill_img, text_img

ROOT = Path(__file__).parent
W, H = 1080, 1350
PINK = (240, 170, 185)
HERO = {"재회": 0, "짝사랑": 1, "연락": 2, "gunghap": 3, "love": 4, "test": 5}


def heart(size: int, color, alpha: int = 255) -> Image.Image:
    """하트 하나 (수식으로 그림)."""
    n = size * 3
    pts = []
    for i in range(120):
        t = i / 120 * 2 * math.pi
        x = 16 * math.sin(t) ** 3
        y = 13 * math.cos(t) - 5 * math.cos(2 * t) - 2 * math.cos(3 * t) - math.cos(4 * t)
        pts.append((n / 2 + x * n / 36, n / 2 - y * n / 36))
    im = Image.new("RGBA", (n, n), (0, 0, 0, 0))
    ImageDraw.Draw(im).polygon(pts, fill=(*color, alpha))
    return im.resize((size, size), Image.LANCZOS)


@lru_cache(maxsize=None)
def hero(i: int, size: int) -> Image.Image:
    """assets/love_hero.png (3×2) 의 i번째 그림. 흰 바탕은 투명하게."""
    p = ROOT / "assets" / "love_hero.png"
    if not p.exists():
        return heart(size, TOM)
    sh = Image.open(p).convert("RGB")
    cw, ch = sh.width // 3, sh.height // 2
    im = sh.crop((i % 3 * cw, i // 3 * ch, (i % 3 + 1) * cw, (i // 3 + 1) * ch))
    diff = ImageChops.difference(im, Image.new("RGB", im.size, WHITE)).convert("L")
    im = im.crop(diff.point(lambda v: 255 if v > 14 else 0).getbbox())
    k = size / max(im.size)
    im = im.resize((round(im.width * k), round(im.height * k)), Image.LANCZOS).convert("RGBA")
    a = ImageChops.difference(im.convert("RGB"), Image.new("RGB", im.size, WHITE)).convert("L").point(lambda v: min(255, v * 12))
    im.putalpha(a)
    return im


def paste_c(bg: Image.Image, im: Image.Image, cx: float, y: float) -> None:
    bg.alpha_composite(im, (round(cx - im.width / 2), round(y)))


def scatter(bg: Image.Image, box, seed: int, n: int = 16) -> None:
    """판 안에 크고 작은 하트를 흩뿌림 (가운데 그림 자리는 비움)."""
    rnd = random.Random(seed)
    x0, y0, x1, y1 = box
    for _ in range(n):
        s = rnd.choice((34, 46, 60, 84))
        x, y = rnd.randint(x0 + 20, x1 - s - 20), rnd.randint(y0 + 20, y1 - s - 20)
        if abs(x + s / 2 - (x0 + x1) / 2) < (x1 - x0) * 0.27 and abs(y + s / 2 - (y0 + y1) / 2) < (y1 - y0) * 0.36:
            continue
        if y + s > y1 - (y1 - y0) * 0.3 and x0 + 70 < x + s / 2 < x1 - 70:   # 아래쪽 보기 번호 자리는 비움
            continue
        h = heart(s, rnd.choice((WHITE, PINK, PINK, TOM)), rnd.choice((150, 200, 255))).rotate(rnd.randint(-22, 22), expand=True)
        bg.alpha_composite(h, (x, y))


def cover(cat: str, line1: str, line2: str, foot: str, art, seed: int, panel_h: int = 730) -> Image.Image:
    """표지. art(bg, 판 상자) 가 판 안의 그림을 그림."""
    bg = Image.new("RGBA", (W, H), (*WHITE, 255))
    box = (44, 44, W - 44, 44 + panel_h)
    ImageDraw.Draw(bg).rounded_rectangle(box, radius=72, fill=(*T_PINK, 255))
    scatter(bg, box, seed)
    art(bg, box)
    tag = pill_img(cat, 54, TOM, WHITE, 900)
    h = heart(64, TOM)
    bg.alpha_composite(tag, (84, 84))
    y = box[3] + 200 if foot == "_cards" else box[3] + 54
    a = fit_text(line1, 80, 800, INK, W - 140)
    paste_c(bg, a, W / 2, y)
    b = fit_text(line2, 148, 900, TOM, W - 120, lo=84)
    paste_c(bg, b, W / 2, y + a.height + 14)
    f = pill_img("옆으로 넘겨서 확인하세요" if foot == "_cards" else foot, 44, NAVY, WHITE, 800)
    paste_c(bg, f, W / 2, H - 70 - f.height)
    lg = logo_plain(64)
    bg.alpha_composite(lg, (W - 84 - lg.width, 92))
    return bg


def page(sc, cat: str, i: int, n: int, seed: int) -> Image.Image:
    """속장. 릴스 장면의 마지막 모습을 카드 위에 올리고, 표지와 이어지는 분홍 머리띠·하트·쪽 점을 더함."""
    bg = Image.new("RGBA", (W, H), (*WHITE, 255))
    rnd = random.Random(seed * 31 + i)
    d = ImageDraw.Draw(bg)
    d.rounded_rectangle([44, 36, W - 44, 124], radius=44, fill=(*T_PINK, 255))   # 머리띠 (표지의 분홍 판과 같은 색)
    for _ in range(5):
        s = rnd.choice((22, 30, 40))
        bg.alpha_composite(heart(s, rnd.choice((WHITE, PINK)), 230).rotate(rnd.randint(-20, 20), expand=True),
                           (rnd.randint(420, W - 260), rnd.randint(44, 84)))
    bg.alpha_composite(heart(44, TOM), (76, 58))
    bg.alpha_composite(text_img(cat, 40, 900, TOM, shadow=False), (134, 57))
    lg = logo_plain(50)
    bg.alpha_composite(lg, (W - 76 - lg.width, 55))
    for cx, cy in ((W - 30, H - 120), (26, H - 150)):   # 아래 모서리 하트 무더기
        for _ in range(4):
            s = rnd.choice((60, 90, 130))
            hh = heart(s, rnd.choice((T_PINK, T_PINK, PINK)), 255).rotate(rnd.randint(-25, 25), expand=True)
            bg.alpha_composite(hh, (int(cx - s / 2 + rnd.randint(-70, 70)), int(cy - s / 2 + rnd.randint(-80, 10))))
    for e in sc.els:
        reel.place(bg, e, 99.0, 1.0)
    # 쪽 점: 지금 쪽은 빨간 하트, 나머지는 옅은 점
    gap, y = 34, H - 52
    x = W / 2 - gap * (n - 1) / 2
    d = ImageDraw.Draw(bg)
    for k in range(1, n + 1):
        if k == i:
            bg.alpha_composite(heart(30, TOM), (round(x - 15), y - 15))
        else:
            d.ellipse([x - 7, y - 7, x + 7, y + 7], fill=(*PINK, 255))
        x += gap
    return bg


# ---------------- 종류별 표지 ----------------

def cover_for(d: date) -> tuple[Image.Image, str]:
    kind, x = S.plan(d)
    seed = d.toordinal()
    cx = W / 2
    if kind == "tarot":
        a1, a2 = S.ASK[x][0], S.ASK[x][1]

        def art(bg, box):
            paste_c(bg, hero(HERO[x], 400), cx, box[1] + 70)
            row = S.row_img([S.numbered(S.card_img(-1, 330), k, 60) for k in (1, 2, 3)], 36)
            paste_c(bg, row, cx, box[3] - 250)

        return cover("연애 타로", a1, a2, "_cards", art, seed, panel_h=600), f"연애 타로 {x}"
    if kind == "gunghap":
        def art(bg, box):
            pr = S.pair_img(x, _best(x)[0], 330, WHITE)
            paste_c(bg, pr, cx, box[1] + 250)
            paste_c(bg, hero(HERO["gunghap"], 250), cx, box[1] + 40)
        return cover("연애 궁합", f"{x}와 연애가", "제일 잘 맞는 별자리", f"{S.period(S.signs()[x])}생이 {x}", art, seed), "연애 궁합"
    if kind == "love":
        def art(bg, box):
            paste_c(bg, S.star_img(x, 400, WHITE), cx - 130, box[1] + 200)
            paste_c(bg, hero(HERO["love"], 330), cx + 190, box[1] + 110)
        return cover("연애 행동", f"{x}가", "좋아하면 티 나는 행동", f"{S.period(S.signs()[x])}생이 {x}", art, seed), "연애 행동"
    t = x

    def art(bg, box):
        paste_c(bg, hero(HERO["test"], 330), cx, box[1] + 60)
        row = S.row_img([S.numbered(kw_img(o["그림"], 210), k + 1, 52) for k, o in enumerate(t["보기"])], 22)
        paste_c(bg, row, cx, box[3] - 310)
    cat = "연애 테스트" if t["주제"] == "연애" else f"{t['주제']} 테스트"
    return cover(cat, t["앞줄"], t["강조"], "넘기면 내가 고른 것의 풀이가 나옵니다", art, seed), cat


def _best(name: str):
    return [g["b"] for g in S.db("zodiac")["궁합"] if g["a"] == name and g["등급"] == "아주 잘 맞음"]


def build(d: date, out: Path | None = None) -> tuple[list[Path], str]:
    """d 날짜의 카드뉴스를 만들어 (파일들, 본문 글)을 돌려줌. out 을 주면 게시용(모아 보기 없이)."""
    S.AREA[:] = [146, H - 92, W // 2]   # 카드 높이에 맞춰 쌓는 범위를 바꿈
    scenes, cap, label = S.build_for(d)
    cv, cat = cover_for(d)
    preview = out is None
    out = out or ROOT / "out" / "cards" / d.isoformat()
    out.mkdir(parents=True, exist_ok=True)
    for f in out.glob("*.jpg"):
        f.unlink()
    pages = [cv] + [page(sc, cat, i + 2, len(scenes), d.toordinal()) for i, sc in enumerate(scenes[1:])]
    if not 2 <= len(pages) <= 10:
        raise ValueError(f"캐러셀은 2~10장이어야 합니다 (현재 {len(pages)}장)")
    files = []
    for i, im in enumerate(pages, 1):
        im.convert("RGB").save(out / f"{i:02d}.jpg", quality=92)
        files.append(out / f"{i:02d}.jpg")
    (out / "caption.txt").write_text(cap, encoding="utf-8")
    if preview:
        sh = Image.new("RGB", (432 * len(pages), 540), WHITE)
        for i, im in enumerate(pages):
            sh.paste(im.convert("RGB").resize((432, 540), Image.LANCZOS), (432 * i, 0))
        sh.save(out / "sheet.png")
    print(f"[card] {d} {'월화수목금토일'[d.weekday()]} {label} {len(pages)}장 → {out.relative_to(ROOT).as_posix()}")
    return files, cap


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--date")
    ap.add_argument("--days", type=int, default=1)
    a = ap.parse_args()
    d0 = date.fromisoformat(a.date) if a.date else datetime.now(KST).date()
    for i in range(a.days):
        build(d0 + timedelta(days=i))
