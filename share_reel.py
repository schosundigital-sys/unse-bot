"""매일 바뀌는 연애 콘텐츠의 편성과 내용 (게시는 share_card.py 카드뉴스로. 릴스는 시안만). 재료는 data/ 의 JSON.

요일별 편성 (plan):
  월·목·일  고르기 테스트      tests.json 24편을 차례로
  화·금      연애 타로 고르기   love_tarot.json 22장에서 그날 세 장 (재회 → 짝사랑 → 연락 순서로 질문이 바뀜)
  수         별자리 연애 궁합   love_pair.json, 주마다 다른 별자리
  토         별자리 연애 행동   love_sign.json, 주마다 다른 별자리

  python share_reel.py --date 2026-12-21            → 그날 한 편 (out/share/<날짜>/reel.mp4)
  python share_reel.py --date 2026-12-21 --sheet    → 영상 없이 장면 모음 그림만 (빠름)
  python share_reel.py --date 2026-12-21 --days 7   → 그날부터 7일 치
"""
from __future__ import annotations

import argparse
import json
import random
from datetime import date, datetime, timedelta
from functools import lru_cache
from pathlib import Path

from PIL import Image, ImageChops, ImageDraw

import reel
from dream_reel2 import (GRAY, INK, MID, NAVY, PW, T_LIL, T_MINT, T_PINK, T_SKY, TEAL, TOM, VIO, WHITE, LightFrames,
                         fit_text, kw_img, logo_plain, panel, para)
from reel import ACCOUNT, KST, SAFE_BOTTOM, SAFE_TOP, Scene, _stack, pill_img, text_img

ROOT = Path(__file__).parent
DBDIR = ROOT / "data" if (ROOT / "data" / "tests.json").exists() else ROOT.parent / "unse-db" / "db"
IN = PW - 104  # 상자 안쪽 너비
AREA = [SAFE_TOP, SAFE_BOTTOM, MID]  # 글과 그림을 쌓는 세로 범위. 카드뉴스(share_card.py)는 이 값을 바꿔 씀
GOOD, MID_C, WARN = (TEAL, T_MINT), (NAVY, T_SKY), (TOM, T_PINK)
GRADE = {"아주 잘 맞음": GOOD, "잘 맞음": GOOD, "닮은꼴": MID_C, "서로 낯섦": MID_C, "부딪힘": WARN, "끌림과 부딪힘": WARN,
         "좋음": GOOD, "보통": MID_C, "주의": WARN}
FOUR = [(VIO, T_LIL), (TEAL, T_MINT), (TOM, T_PINK), (NAVY, T_SKY)]


@lru_cache(maxsize=None)
def db(name: str):
    return json.loads((DBDIR / f"{name}.json").read_text(encoding="utf-8"))


def signs():
    return {s["이름"]: s for s in db("zodiac")["별자리"]}


def order():
    return [s["이름"] for s in db("zodiac")["별자리"]]


def period(s) -> str:
    a, b = s["시작"].split("-"), s["끝"].split("-")
    return f"{int(a[0])}월 {int(a[1])}일 ~ {int(b[0])}월 {int(b[1])}일"


# ---------------- 그림 ----------------

def _cell(path: Path, i: int, cols: int, rows: int) -> Image.Image:
    """격자 그림에서 i번째 칸을 잘라 흰 여백을 걷어냄."""
    sh = Image.open(path).convert("RGB")
    cw, ch = sh.width // cols, sh.height // rows
    im = sh.crop((i % cols * cw, i // cols * ch, (i % cols + 1) * cw, (i // cols + 1) * ch))
    e = int(cw * 0.03)  # 옆 칸 그림이 가장자리에 걸치는 것을 막음
    ImageDraw.Draw(im).rectangle([0, 0, e, im.height], fill=WHITE)
    ImageDraw.Draw(im).rectangle([im.width - e, 0, im.width, im.height], fill=WHITE)
    box = ImageChops.difference(im, Image.new("RGB", im.size, WHITE)).convert("L").point(lambda v: 255 if v > 14 else 0).getbbox()
    return im.crop(box) if box else im


@lru_cache(maxsize=None)
def star_img(name: str, size: int, ring=T_LIL) -> Image.Image:
    """별자리 그림. 옅은 색 테두리의 흰 원 안에 넣음."""
    out = Image.new("RGBA", (size * 2, size * 2), (0, 0, 0, 0))
    d = ImageDraw.Draw(out)
    d.ellipse([0, 0, size * 2 - 1, size * 2 - 1], fill=(*ring, 255))
    d.ellipse([size * 0.12, size * 0.12, size * 1.88, size * 1.88], fill=(*WHITE, 255))
    out = out.resize((size, size), Image.LANCZOS)
    im = _cell(ROOT / "assets" / "star_sheet.png", order().index(name), 4, 3)
    k = size * 0.62 / max(im.size)
    im = im.resize((round(im.width * k), round(im.height * k)), Image.LANCZOS)
    mask = ImageChops.difference(im, Image.new("RGB", im.size, WHITE)).convert("L").point(lambda v: 255 if v > 10 else 0)
    out.paste(im, ((size - im.width) // 2, (size - im.height) // 2), mask)
    return out


def pair_img(a: str, b: str, size: int, ring) -> Image.Image:
    lap = int(size * 0.14)
    im = Image.new("RGBA", (size * 2 - lap, size), (0, 0, 0, 0))
    im.alpha_composite(star_img(a, size, ring), (0, 0))
    im.alpha_composite(star_img(b, size, ring), (size - lap, 0))
    return im


@lru_cache(maxsize=None)
def card_img(n: int, h: int) -> Image.Image:
    """메이저 카드 n번(0~21) 앞면. n = -1 이면 뒷면. assets/tarot_major_a.png(0~11), _b.png(12~21, 뒷면)."""
    sheet, i = ("a", n) if 0 <= n < 12 else ("b", 10 if n < 0 else n - 12)
    sh = Image.open(ROOT / "assets" / f"tarot_major_{sheet}.png").convert("RGB")
    ink = lambda im: ImageChops.difference(im, Image.new("RGB", im.size, WHITE)).convert("L").point(lambda v: 255 if v > 14 else 0).getbbox()
    sh = sh.crop(ink(sh))  # 카드 묶음이 그림 한가운데 모여 있어서 묶음만 남기고 4×3으로 나눔
    cw, ch = sh.width / 4, sh.height / 3
    im = sh.crop((round(i % 4 * cw), round(i // 4 * ch), round((i % 4 + 1) * cw), round((i // 4 + 1) * ch)))
    im = im.crop(ink(im)).convert("RGBA")
    m = Image.new("L", im.size, 0)
    ImageDraw.Draw(m).rounded_rectangle([0, 0, im.width - 1, im.height - 1], radius=int(im.width * 0.1), fill=255)
    im.putalpha(m)
    return im.resize((round(im.width * h / im.height), h), Image.LANCZOS)


def row_img(imgs, gap: int) -> Image.Image:
    w = sum(i.width for i in imgs) + gap * (len(imgs) - 1)
    im = Image.new("RGBA", (w, max(i.height for i in imgs)), (0, 0, 0, 0))
    x = 0
    for i in imgs:
        im.alpha_composite(i, (x, 0))
        x += i.width + gap
    return im


def numbered(im: Image.Image, n: int, size: int = 64) -> Image.Image:
    t = text_img(str(n), size, 900, INK, shadow=False)
    out = Image.new("RGBA", (im.width, im.height + t.height + 30), (0, 0, 0, 0))
    out.alpha_composite(im, (0, 0))
    out.alpha_composite(t, ((im.width - t.width) // 2, im.height + 14))
    return out


def centered(im: Image.Image, width: int = IN) -> Image.Image:
    out = Image.new("RGBA", (width, im.height), (0, 0, 0, 0))
    out.alpha_composite(im, ((width - im.width) // 2, 0))
    return out


def blocks(rows, col, size=46) -> list[Image.Image]:
    """(꼬리표, 문장) 묶음을 상자 안에 쌓을 그림으로. 꼬리표가 없으면 작은 점으로 구분."""
    out = []
    for label, text in rows:
        if label:
            head = centered(text_img(label, 38, 800, col, shadow=False))
        else:
            head = Image.new("RGBA", (IN, 16), (0, 0, 0, 0))
            ImageDraw.Draw(head).ellipse([IN // 2 - 7, 1, IN // 2 + 7, 15], fill=(*col, 255))
        body = para(text, size, IN, 600, (40, 40, 50), lh=1.5, max_lines=3)
        im = Image.new("RGBA", (IN, head.height + 12 + body.height), (0, 0, 0, 0))
        im.alpha_composite(head, (0, 0))
        im.alpha_composite(body, (0, head.height + 12))
        out.append(im)
    return out


def outro(icon: Image.Image, who: str, line: str) -> Scene:
    items = [
        (icon, 0.0, "pop", 40),
        (fit_text(who, 84, 900, INK, PW, lo=56), 0.1, "up", 4),
        (text_img("보내 주세요", 110, 900, TOM, shadow=False), 0.25, "up", 60),
        (panel([para(line, 46, IN, 700, NAVY, max_lines=2, kind="sans")], T_SKY), 0.5, "up", 60),
        (logo_plain(90), 0.75, "fade", 20),
        (text_img(ACCOUNT, 50, 700, GRAY, shadow=False), 0.85, "fade", 0),
    ]
    return Scene(2.8, _stack(items, *AREA), kind="outro")


# ---------------- 별자리 연애 궁합 ----------------

def pair_detail(a: str, b: str):
    o = order()
    x, y = sorted((a, b), key=o.index)
    p = db("love_pair")["쌍"][f"{x}|{y}"]
    return [("끌리는 점", p["끌리는점"]), ("싸우는 지점", p["싸우는지점"]), ("오래가려면", p["오래가려면"])]


def build_gunghap(name: str, seed: int):
    s = signs()[name]
    rnd = random.Random(seed)
    grade = {g["b"]: g["등급"] for g in db("zodiac")["궁합"] if g["a"] == name and g["b"] != name}
    pick = lambda k: [b for b in order() if grade.get(b) == k]
    best = pick("아주 잘 맞음")
    seq = [rnd.choice(pick("부딪힘")), rnd.choice(pick("잘 맞음")), *best]  # 부딪히는 쪽에서 제일 잘 맞는 쪽으로
    scenes = []
    items = [
        (star_img(name, 330), -1.0, "fade", 28),
        (pill_img(period(s), 44, NAVY, WHITE, 800), -1.0, "fade", 44),
        (text_img(f"{name}와", 104, 900, INK, shadow=False), -1.0, "fade", 0),
        (fit_text("연애가 잘 맞는 별자리", 130, 900, TOM, PW), -1.0, "fade", 10),
        (text_img(f"{len(best)}개가 있습니다", 104, 900, INK, shadow=False), 0.35, "up", 0),
    ]
    scenes.append(Scene(2.6, _stack(items, *AREA), kind="hook"))
    card = AREA[0] < 200  # 카드뉴스는 세로가 짧아 조금씩 줄임
    for i, b in enumerate(seq, 1):
        col, bg = GRADE[grade[b]]
        items = [
            (pill_img(grade[b], 50, col, WHITE, 800), 0.0, "pop", 30),
            (pair_img(name, b, 170 if card else 200, bg), 0.05, "pop", 20 if card else 26),
            (para(f"{name}와 {b}", 68 if card else 76, PW, 900, INK, lh=1.3, max_lines=2), 0.15, "up", 28 if card else 40),
            (panel(blocks(pair_detail(name, b), col, 42 if card else 46), bg, pad=38 if card else 46, gap=24 if card else 36), 0.4, "up", 0),
        ]
        scenes.append(Scene(7.0, _stack(items, *AREA), kind="rank1" if b in best else "rank2"))
    names = ", ".join(best)
    scenes.append(outro(star_img(name, 260), f"주변의 {name}에게", f"{names} 친구가 있다면 같이 보내 주세요"))
    cap = "\n".join([
        f"{name}({period(s)})와 연애가 제일 잘 맞는 별자리는 {names}입니다.", "",
        *[f"{grade[b]} | {name}와 {b}\n" + "\n".join(f"{l}: {x}" for l, x in pair_detail(name, b)) for b in seq], "",
        f"주변의 {name}에게 보내 주세요. 재미로 보는 별자리 궁합입니다.", "",
        f"#별자리 #별자리궁합 #{name} #{name}궁합 #궁합 #연애운 #운세",
    ])
    return scenes, cap, f"궁합 {name}"


# ---------------- 별자리 연애 행동 ----------------
SITU = {"좋아하면": "좋아하는 사람이 생기면", "연애하면": "연애를 시작하면", "질투하면": "질투가 나면", "화나면": "화가 나면",
        "식으면": "마음이 식으면", "헤어지면": "헤어지고 나면"}


def build_love(name: str, seed: int):
    s, d = signs()[name], db("love_sign")["별자리"][name]
    rnd = random.Random(seed)
    keys = ["좋아하면", *sorted(rnd.sample([k for k in SITU if k != "좋아하면"], 3), key=list(SITU).index)]
    scenes = []
    items = [
        (star_img(name, 330), -1.0, "fade", 28),
        (pill_img(period(s), 44, NAVY, WHITE, 800), -1.0, "fade", 44),
        (text_img(f"{name}가", 104, 900, INK, shadow=False), -1.0, "fade", 0),
        (fit_text("좋아하면", 170, 900, TOM, PW), -1.0, "fade", 10),
        (text_img("이렇게 티가 납니다", 96, 900, INK, shadow=False), 0.35, "up", 0),
    ]
    scenes.append(Scene(2.6, _stack(items, *AREA), kind="hook"))
    for i, k in enumerate(keys):
        col, bg = FOUR[i]
        items = [
            (pill_img(f"{i + 1} / {len(keys)}", 42, col, WHITE, 800), 0.0, "pop", 30),
            (para(f"{name}가", 56, PW, 700, GRAY, lh=1.3, max_lines=1, kind="sans"), 0.05, "up", 0),
            (para(SITU[k], 88, PW, 900, INK, lh=1.3, max_lines=2), 0.1, "up", 44),
            (panel(blocks([("", x) for x in d[k]], col, 50), bg, pad=50, gap=40), 0.4, "up", 0),
        ]
        scenes.append(Scene(6.0, _stack(items, *AREA), kind="rank1" if i == len(keys) - 1 else "rank2"))
    rows = []
    for c in s["체크"][:5]:
        row = Image.new("RGBA", (IN, 84), (0, 0, 0, 0))
        ImageDraw.Draw(row).rounded_rectangle([0, 14, 54, 68], radius=14, outline=(*TEAL, 255), width=5)
        size = 50
        t = text_img(c, size, 700, INK, shadow=False)
        while t.width > IN - 84 and size > 34:   # 긴 항목은 글자를 줄여 한 줄에 맞춤
            size -= 2
            t = text_img(c, size, 700, INK, shadow=False)
        row.alpha_composite(t, (84, (84 - t.height) // 2))
        rows.append(row)
    items = [
        (para(f"내 주변 {name}", 60, PW, 700, GRAY, lh=1.3, max_lines=1, kind="sans"), 0.0, "up", 0),
        (para("몇 개나 맞나요", 92, PW, 900, INK, lh=1.3, max_lines=1), 0.05, "up", 50),
        (panel(rows, T_MINT, gap=18), 0.3, "up", 0),
    ]
    scenes.append(Scene(4.6, _stack(items, *AREA), kind="rank1"))
    scenes.append(outro(star_img(name, 260), f"주변의 {name}에게", "맞는 개수를 댓글에 남겨 주세요"))
    cap = "\n".join([
        f"{name}({period(s)})가 좋아하면 이렇게 티가 납니다.", "",
        *[SITU[k] + "\n" + "\n".join("- " + x for x in d[k]) for k in keys], "",
        "몇 개나 맞나요", *[f"□ {c}" for c in s["체크"][:5]], "",
        f"주변의 {name}에게 보내 주세요.", "",
        f"#별자리 #{name} #{name}연애 #연애운 #짝사랑 #별자리성격 #운세",
    ])
    return scenes, cap, f"연애 행동 {name}"


# ---------------- 연애 타로 고르기 ----------------
ASK = {"재회": ("헤어진 그 사람", "다시 연락 올까", "재회 고민하는 친구에게", "#재회타로 #재회운 #이별"),
       "짝사랑": ("내가 좋아하는 그 사람", "나를 좋아할까", "짝사랑 중인 친구에게", "#짝사랑타로 #짝사랑 #썸"),
       "연락": ("보고 싶은 그 사람", "먼저 연락해도 될까", "연락할까 망설이는 친구에게", "#연락운 #연락타로 #썸")}


def build_tarot(q: str, seed: int):
    rnd = random.Random(seed)
    cards = db("love_tarot")["cards"]
    by = {g: [c for c in cards if c["질문"][q]["등급"] == g] for g in ("좋음", "보통", "주의")}
    three = [rnd.choice(by[g]) for g in ("좋음", "보통", "주의")]  # 결과가 한쪽으로 쏠리지 않게 등급별 한 장
    rnd.shuffle(three)
    a1, a2, who, tags = ASK[q]
    scenes = []
    items = [
        (fit_text(a1, 100, 900, INK, PW), -1.0, "fade", 0),
        (fit_text(a2, 150, 900, TOM, PW), -1.0, "fade", 50),
        (row_img([numbered(card_img(-1, 400), n) for n in (1, 2, 3)], 40), -1.0, "fade", 44),
        (pill_img("마음속으로 한 장만 고르세요", 48, NAVY, WHITE, 800), 0.5, "pop", 0),
    ]
    scenes.append(Scene(3.8, _stack(items, *AREA), kind="hook"))
    for n, c in enumerate(three, 1):
        r = c["질문"][q]
        col, bg = GRADE[r["등급"]]
        rows = [("그 사람 지금", r["그사람"]), ("언제쯤", r["언제"]), ("이렇게 하세요", r["조언"])]
        if AREA[0] < 200:  # 카드뉴스: 세로가 짧아 카드 이름을 알약에 합치고 조금씩 줄임
            items = [
                (pill_img(f"{n}번 {c['이름']} 카드", 48, col, WHITE, 800), 0.0, "pop", 22),
                (card_img(int(c["id"][-2:]), 180), 0.1, "pop", 20),
                (para(r["결론"], 72, PW, 900, INK, lh=1.3, max_lines=2), 0.3, "up", 26),
                (panel(blocks(rows, col, 41), bg, pad=36, gap=22), 0.5, "up", 0),
            ]
        else:
            items = [
                (pill_img(f"{n}번을 골랐다면", 50, col, WHITE, 800), 0.0, "pop", 28),
                (card_img(int(c["id"][-2:]), 300), 0.1, "pop", 14),
                (text_img(f"{c['이름']} 카드", 42, 700, GRAY, shadow=False), 0.2, "fade", 18),
                (para(r["결론"], 84, PW, 900, INK, lh=1.3, max_lines=2), 0.3, "up", 36),
                (panel(blocks(rows, col), bg, pad=46, gap=34), 0.5, "up", 0),
            ]
        scenes.append(Scene(7.4, _stack(items, *AREA), kind="rank1" if n == 3 else "rank2"))
    scenes.append(outro(card_img(-1, 300), who, "고른 번호를 댓글에 남겨 주세요"))
    cap = "\n".join([
        f"{a1}, {a2}. 마음속으로 한 장만 고르세요.", "",
        *[f"{n}번 {c['이름']} 카드 | {c['질문'][q]['결론']}\n그 사람 지금: {c['질문'][q]['그사람']}\n언제쯤: {c['질문'][q]['언제']}\n"
          f"이렇게 하세요: {c['질문'][q]['조언']}" for n, c in enumerate(three, 1)], "",
        f"고른 번호를 댓글에 남겨 주세요. {who} 보내 주세요. 재미로 보는 타로입니다.", "",
        f"#타로 #연애타로 #연애운 #타로카드 {tags} #운세",
    ])
    return scenes, cap, f"타로 {q} " + "·".join(c["이름"] for c in three)


# ---------------- 고르기 테스트 ----------------

def build_test(t):
    ops = t["보기"]
    scenes = []
    grid = Image.new("RGBA", (2 * 300 + 60, 2 * 380 + 10), (0, 0, 0, 0))
    for i, o in enumerate(ops):
        grid.alpha_composite(numbered(kw_img(o["그림"], 300), i + 1, 56), (i % 2 * 360, i // 2 * 390))
    items = [
        (fit_text(t["앞줄"], 76, 800, INK, PW), -1.0, "fade", 6),
        (fit_text(t["강조"], 150, 900, TOM, PW), -1.0, "fade", 44),
        (grid, -1.0, "fade", 24),
        (pill_img("마음속으로 하나만", 48, NAVY, WHITE, 800), 0.5, "pop", 0),
    ]
    scenes.append(Scene(4.0, _stack(items, *AREA), kind="hook"))
    card = AREA[0] < 200
    for i, o in enumerate(ops):
        col, bg = FOUR[i]
        items = [
            (pill_img(f"{i + 1}번 {o['그림']}", 50, col, WHITE, 800), 0.0, "pop", 30),
            (kw_img(o["그림"], 210 if card else 250), 0.05, "pop", 22 if card else 30),
            (para(o["결론"], 80 if card else 88, PW, 900, INK, lh=1.3, max_lines=2), 0.2, "up", 30 if card else 44),
            (panel(blocks([("", x) for x in o["풀이"]], col, 46 if card else 50), bg, pad=40 if card else 50, gap=26 if card else 40), 0.45, "up", 0),
        ]
        scenes.append(Scene(5.6, _stack(items, *AREA), kind="rank1" if i == 3 else "rank2"))
    scenes.append(outro(kw_img(ops[0]["그림"], 260), "친구는 뭘 골랐을까", "고른 번호를 댓글에 남겨 주세요"))
    cap = "\n".join([
        f"{t['앞줄']}. {t['강조']}.", "",
        *[f"{i + 1}번 {o['그림']} | {o['결론']}\n" + "\n".join("- " + x for x in o["풀이"]) for i, o in enumerate(ops)], "",
        "고른 번호를 댓글에 남겨 주세요. 친구에게 보내서 뭘 골랐는지도 물어보세요. 재미로 보는 테스트입니다.", "",
        f"#테스트 #고르기테스트 #{t['주제']} #연애운 #공감 #운세",
    ])
    return scenes, cap, f"테스트 {t['id']} {t['강조']}"


# ---------------- 편성 ----------------
EPOCH = date(2026, 12, 21)  # 월요일. 여기서부터 차례를 셈


def plan(d: date):
    """날짜 → (종류, 재료). 같은 날짜는 언제 돌려도 같은 결과."""
    n = (d - EPOCH).days
    week, wd = n // 7, d.weekday()
    o = order()
    if wd in (0, 3, 6):
        tests = db("tests")["tests"]
        return "test", tests[(week * 3 + (0, 3, 6).index(wd)) % len(tests)]
    if wd in (1, 4):
        k = week * 2 + (1, 4).index(wd)
        return "tarot", ("재회", "짝사랑", "연락")[k % 3]
    if wd == 2:
        return "gunghap", o[(week * 5 + 7) % 12]   # 5씩 건너뛰어 12주에 한 바퀴
    return "love", o[(week * 5 + 1) % 12]


def build_for(d: date):
    kind, x = plan(d)
    seed = d.toordinal()
    if kind == "test":
        return build_test(x)
    if kind == "tarot":
        return build_tarot(x, seed)
    return (build_gunghap if kind == "gunghap" else build_love)(x, seed)


def sheet(scenes, path: Path, w: int = 360) -> None:
    """장면마다 끝 무렵 한 장씩 뽑아 가로로 이어 붙임 (영상 없이 빨리 확인하는 용도)."""
    fr, t0, shots = LightFrames(), 0.0, []
    for sc in scenes:
        st = sc.length - 0.3
        im = fr.background(t0 + st, sc, st)
        for e in sc.els:
            reel.place(im, e, st, 1.0)
        shots.append(im.convert("RGB").resize((w, round(w * reel.H / reel.W)), Image.LANCZOS))
        t0 += sc.length
    out = Image.new("RGB", (w * len(shots), shots[0].height), WHITE)
    for i, s in enumerate(shots):
        out.paste(s, (w * i, 0))
    path.parent.mkdir(parents=True, exist_ok=True)
    out.save(path)


def build(d: date, only_sheet: bool = False) -> Path:
    scenes, cap, label = build_for(d)
    out = ROOT / "out" / "share" / d.isoformat()
    out.mkdir(parents=True, exist_ok=True)
    total = sum(s.length for s in scenes)
    sheet(scenes, out / "sheet.png")
    if not only_sheet:
        total = reel.encode(scenes, out, d.toordinal(), reel.BGM_STYLE, cover_at=(0, 2.2), frames=LightFrames(), bar=VIO)
    (out / "caption.txt").write_text(cap, encoding="utf-8")
    print(f"[share] {d} {'월화수목금토일'[d.weekday()]} {label} {total:.1f}초 → {out.relative_to(ROOT).as_posix()}")
    return out


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--date")
    ap.add_argument("--days", type=int, default=1)
    ap.add_argument("--sheet", action="store_true", help="영상 없이 장면 모음 그림만")
    a = ap.parse_args()
    d0 = date.fromisoformat(a.date) if a.date else datetime.now(KST).date()
    for i in range(a.days):
        build(d0 + timedelta(days=i), a.sheet)
