"""내일은 이렇게 해보세요 – 띠별 대인운과 처세 7장짜리 캐러셀 (저녁 슬롯).

  1장: 표지(잘 풀리는 띠·무난한 띠·조심할 띠),  2~7장: 띠 2개씩 풀이.
운세 사이트 문장을 쓰지 않고, 그날 일진(60갑자)과 띠만으로 결과를 정하는 자체 규칙입니다.
  기류 = 일진 지지 ↔ 띠 지지 관계 (충>육합>삼합>원진>형>해>파>같음>평). 평은 두 지지의 오행 생극으로 다섯 갈래
  상대 = 일진 천간 오행 ↔ 띠 오행 생극 (육친)
  처세 = 띠의 12벽괘를 일진의 괘(위 천간 납갑, 아래 지지 방위)로 뒤집은 64괘. 같은 날 12띠는 모두 다른 괘
문장은 data/advice.json (대인운 65개, 처세 64개). 그림은 assets/zodiac_sheet.png (4×3 한 장).
"""
from __future__ import annotations

import json
from datetime import date
from functools import lru_cache
from pathlib import Path

import numpy as np
from PIL import Image, ImageChops, ImageDraw

import render as R

ROOT = Path(__file__).parent
W, H, M = 1080, 1350, 64
INK, WHITE, GRAY, VIOLET = (28, 26, 30), (255, 255, 255), (105, 105, 115), (124, 96, 190)
WEEKDAY = "월화수목금토일"
TITLE = ("내일은", "이렇게 해보세요")
TAGS = "#내일의운세 #띠별운세 #대인운 #처세 #운세"
TONE = {"좋음": dict(bg=(220, 240, 234), col=(47, 127, 121), lab="잘 풀리는 띠"),
        "보통": dict(bg=(222, 236, 248), col=(36, 52, 92), lab="무난한 띠"),
        "주의": dict(bg=(252, 226, 233), col=(222, 84, 60), lab="조심할 띠")}

# ── 규칙 ────────────────────────────────────────────────────────────────
GAN, JI = "갑을병정무기경신임계", "자축인묘진사오미신유술해"
TTI = ["쥐", "소", "범", "토끼", "용", "뱀", "말", "양", "원숭이", "닭", "개", "돼지"]
OH_GAN, OH_JI = "목목화화토토금금수수", "수토목목토화화토금금토수"
SAMHAP = [{8, 0, 4}, {11, 3, 7}, {2, 6, 10}, {5, 9, 1}]
PAIRS = dict(
    육합=[(0, 1), (2, 11), (3, 10), (4, 9), (5, 8), (6, 7)], 충=[(i, i + 6) for i in range(6)],
    원진=[(0, 7), (1, 6), (2, 9), (3, 8), (4, 11), (5, 10)], 형=[(2, 5), (5, 8), (2, 8), (1, 10), (10, 7), (1, 7), (0, 3)],
    해=[(0, 7), (1, 6), (2, 5), (3, 4), (8, 11), (9, 10)], 파=[(0, 9), (1, 4), (2, 11), (3, 6), (5, 8), (7, 10)])
ORDER = ["충", "육합", "삼합", "원진", "형", "해", "파", "같음", "평"]
GIRYU = dict(충=("부딪힘", "주의"), 육합=("끌림", "좋음"), 삼합=("손발이 맞음", "좋음"), 원진=("서운함", "주의"), 형=("신경전", "주의"),
             해=("오해", "주의"), 파=("틀어짐", "주의"), 같음=("닮은꼴", "보통"),
             평받=("덕 봄", "좋음"), 평줌=("내줌", "보통"), 평눌=("눈치", "주의"), 평누=("주도", "보통"), 평비=("잔잔함", "보통"))
SANGDAE = dict(도움="도와주는 사람", 챙김="챙기는 사람", 어려움="어려운 사람", 돈="돈이 얽힌 사람", 또래="또래")
SAENG = {"목": "화", "화": "토", "토": "금", "금": "수", "수": "목"}
GEUK = {"목": "토", "토": "수", "수": "화", "화": "금", "금": "목"}
GWE_GAN = dict(zip(GAN, "건곤간태감리진손건곤"))   # 납갑
GWE_JI = dict(zip(JI, "감간간진손손리곤곤태건건"))  # 후천팔괘 방위
BYEOK = dict(zip(JI, ["곤진", "곤태", "곤건", "진건", "태건", "건건", "건손", "건간", "건곤", "손곤", "간곤", "곤곤"]))  # 12벽괘(상괘+하괘)
BITS = dict(건=7, 태=3, 리=5, 진=1, 손=6, 감=2, 간=4, 곤=0)  # 아래 효부터 1·2·4
TRI = {v: k for k, v in BITS.items()}
BASE = (date(2026, 12, 1), 45)  # 2026-12-01 은 기유일(60갑자 46번째). 일진은 60일마다 되풀이


def iljin(d: date) -> str:
    i = (BASE[1] + (d - BASE[0]).days) % 60
    return GAN[i % 10] + JI[i % 12]


def gwe(ij: str, z: int) -> str:
    b = BYEOK[JI[z]]
    return TRI[BITS[b[0]] ^ BITS[GWE_GAN[ij[0]]]] + TRI[BITS[b[1]] ^ BITS[GWE_JI[ij[1]]]]


def giryu(b: int, z: int) -> str:
    if b == z:
        rel = {"같음"}
    else:
        rel = {k for k, ps in PAIRS.items() if (b, z) in ps or (z, b) in ps}
        if any(b in s and z in s for s in SAMHAP):
            rel.add("삼합")
    k = next((k for k in ORDER if k in rel), "평")
    if k != "평":
        return k
    me, day = OH_JI[z], OH_JI[b]
    return "평비" if me == day else "평받" if SAENG[day] == me else "평줌" if SAENG[me] == day else "평눌" if GEUK[day] == me else "평누"


def sangdae(g: int, z: int) -> str:
    me, day = OH_JI[z], OH_GAN[g]
    return "또래" if me == day else "도움" if SAENG[day] == me else "챙김" if SAENG[me] == day else "어려움" if GEUK[day] == me else "돈"


@lru_cache(maxsize=1)
def texts() -> dict:
    return json.loads((ROOT / "data" / "advice.json").read_text(encoding="utf-8"))


def reading(ij: str, z: int) -> dict:
    D = texts()
    gi, sd, key = giryu(JI.index(ij[1]), z), sangdae(GAN.index(ij[0]), z), gwe(ij, z)
    dae, che = D["대인운"][f"{gi}|{sd}"], dict(D["처세"][key], 키=key)
    mood = dae["성향"] if dae["성향"] != "N" else {"좋음": "A", "주의": "S", "보통": "N"}[GIRYU[gi][1]]
    # 삼가는 괘(S)의 기본글은 삼가는 날에만, 나서는 괘(A)의 기본글은 삼가는 날이 아닐 때만. 그 밖에는 대체글
    if (che["성향"] == "S" and mood != "S") or (che["성향"] == "A" and mood == "S"):
        che["글"] = che["대체글"]
    return dict(띠=TTI[z], 기류_뜻=GIRYU[gi][0], 등급=GIRYU[gi][1], 상대=SANGDAE[sd], 대인운=dae, 처세=che)


def cheose(ij: str, z: int, mood: str) -> dict:
    """처세 한 줄만 따로 (아침 운세 날씨에 붙임). mood: 그날 그 띠의 분위기 A(나서도 됨)·N·S(삼감)."""
    che = dict(texts()["처세"][gwe(ij, z)])
    if (che["성향"] == "S" and mood != "S") or (che["성향"] == "A" and mood == "S"):
        che["글"] = che["대체글"]
    return che


# ── 그림 ────────────────────────────────────────────────────────────────
def S(size: int, weight: int = 400):
    return R.font("sans", size, weight)


def T(size: int, weight: int = 900):
    return R.font("serif", size, weight)


@lru_cache(maxsize=None)
def _cut(name: str) -> Image.Image:
    sh = Image.open(ROOT / "assets" / "zodiac_sheet.png").convert("RGB")
    w, h = sh.size
    i = TTI.index(name)
    cw, ch = w // 4, h // 3
    px, py = cw // 8, ch // 8  # 칸보다 조금 넓게 잡고, 가운데 덩어리만 남김
    im = sh.crop((max(0, i % 4 * cw - px), max(0, i // 4 * ch - py), min(w, (i % 4 + 1) * cw + px), min(h, (i // 4 + 1) * ch + py)))
    m = np.asarray(ImageChops.difference(im, Image.new("RGB", im.size, WHITE)).convert("L")) > 4

    def span(v, gap=28):  # 가운데에서 넓혀 가다 빈 줄이 gap 넘게 이어지면 멈춤
        c = len(v) // 2
        lo = hi = c
        e = 0
        for k in range(c, -1, -1):
            e = 0 if v[k] else e + 1
            if e > gap:
                break
            if v[k]:
                lo = k
        e = 0
        for k in range(c, len(v)):
            e = 0 if v[k] else e + 1
            if e > gap:
                break
            if v[k]:
                hi = k
        return lo, hi + 1

    y0, y1 = span(m.any(axis=1))
    x0, x1 = span(m[y0:y1].any(axis=0))
    return im.crop((x0, y0, x1, y1))


def icon(name: str, size: int) -> Image.Image:
    """흰 원 위에 띠 얼굴."""
    im = _cut(name)
    s = size * 0.70 / max(im.size)
    im = im.resize((round(im.width * s), round(im.height * s)), Image.LANCZOS)
    out = Image.new("RGBA", (size * 2, size * 2), (0, 0, 0, 0))
    ImageDraw.Draw(out).ellipse([0, 0, size * 2 - 1, size * 2 - 1], fill=WHITE)
    out = out.resize((size, size), Image.LANCZOS)
    out.paste(im, ((size - im.width) // 2, (size - im.height) // 2))
    return out


def _logo(img, right, y, h=44):
    lg = Image.open(R.LOGO).convert("RGBA")
    lg = lg.resize((round(lg.width * h / lg.height), h), Image.LANCZOS)
    img.paste(lg, (right - lg.width, y), lg)


def hexa(dr, x, y, key, col, w=92, bar=10, gap=7):
    """여섯 효를 위에서부터 그림. 양효는 이은 막대, 음효는 가운데가 끊긴 막대."""
    bits = [(BITS[key[1]] >> i) & 1 for i in range(3)] + [(BITS[key[0]] >> i) & 1 for i in range(3)]  # 아래 효부터
    for n, b in enumerate(reversed(bits)):
        yy = y + n * (bar + gap)
        if b:
            dr.rectangle([x, yy, x + w, yy + bar], fill=col)
        else:
            dr.rectangle([x, yy, x + w * 0.41, yy + bar], fill=col)
            dr.rectangle([x + w * 0.59, yy, x + w, yy + bar], fill=col)


def _fit(text, mk, size, width, lo):
    while size > lo and mk(size).getlength(text) > width:
        size -= 2
    return mk(size)


def cover(d: date, rows: list[dict]) -> Image.Image:
    img = Image.new("RGB", (W, H), WHITE)
    dr = ImageDraw.Draw(img)
    dr.text((M, 84), f"{d.month}월 {d.day}일 {WEEKDAY[d.weekday()]}요일", font=S(34, 800), fill=VIOLET, anchor="lm")
    _logo(img, W - M, 62)
    dr.text((M - 4, 132), TITLE[0], font=T(92), fill=INK)
    dr.text((M - 6, 240), TITLE[1], font=_fit(TITLE[1], T, 132, W - 2 * M, 90), fill=INK)
    dr.text((M, 468), "누구와 무슨 일이 있을지, 어떻게 하면 좋을지 띠별로 봅니다", font=S(31, 500), fill=GRAY, anchor="lm")
    groups = [(k, [r for r in rows if r["등급"] == k]) for k in ("좋음", "보통", "주의")]
    groups = [g for g in groups if g[1]]
    y0 = 530
    rh = min(260, (H - 96 - y0) // len(groups))
    for n, (k, its) in enumerate(groups):
        y, t = y0 + n * rh, TONE[k]
        dr.rounded_rectangle([M, y, W - M, y + rh - 22], 30, fill=t["bg"])
        dr.text((M + 34, y + 46), t["lab"], font=S(32, 900), fill=t["col"], anchor="lm")
        sz, x = 96, M + 30
        step = min(150, (W - 2 * M - 60) // len(its))
        for r in its:
            ic = icon(r["띠"], sz)
            img.paste(ic, (x, y + 78), ic)
            dr.text((x + sz / 2, y + 78 + sz + 20), r["띠"], font=S(26, 700), fill=INK, anchor="mm")
            x += step
    dr.text((M, H - 48), R.ACCOUNT, font=S(24, 500), fill=(140, 140, 148), anchor="lm")
    dr.text((W - M, H - 48), "옆으로 넘겨 내 띠 보기", font=S(26, 700), fill=GRAY, anchor="rm")
    return img


def _half(img, dr, r, y):
    t = TONE[r["등급"]]
    dr.rounded_rectangle([M, y - 22, W - M, y + 142], 30, fill=t["bg"])
    ic = icon(r["띠"], 116)
    img.paste(ic, (M + 24, y + 2), ic)
    x, fn = M + 168, S(54, 900)
    dr.text((x, y + 38), r["띠"] + "띠", font=fn, fill=INK, anchor="lm")
    dr.text((x + fn.getlength(r["띠"] + "띠") + 22, y + 42), r["기류_뜻"], font=S(36, 800), fill=t["col"], anchor="lm")
    dr.text((x, y + 94), r["상대"] + "과의 일", font=S(27, 500), fill=GRAY, anchor="lm")
    dr.text((M - 2, y + 172), r["대인운"]["제목"], font=_fit(r["대인운"]["제목"], T, 60, W - 2 * M, 40), fill=INK)
    size = 35
    while True:  # 글은 세 줄까지. 넘치면 글자를 줄임
        fb = S(size, 400)
        body = R.wrap(r["대인운"]["글"], fb, W - 2 * M)
        if len(body) <= 3 or size <= 27:
            break
        size -= 2
    ty = y + 264
    for ln in body[:3]:
        dr.text((M, ty), ln, font=fb, fill=(50, 50, 60))
        ty += round(size * 1.48)
    hy = y + 444
    hexa(dr, M, hy, r["처세"]["키"], t["col"])
    x = M + 92 + 32
    dr.text((x, hy + 12), "이렇게 해보세요", font=S(26, 900), fill=t["col"], anchor="lm")
    dr.text((x + S(26, 900).getlength("이렇게 해보세요") + 18, hy + 12), f"{r['처세']['괘']}, {r['처세']['뜻']}", font=S(23, 500), fill=GRAY, anchor="lm")
    size = 31
    while True:  # 처세는 두 줄까지
        fc = S(size, 700)
        lines = R.wrap(r["처세"]["글"], fc, W - M - x)
        if len(lines) <= 2 or size <= 23:
            break
        size -= 1
    for i, ln in enumerate(lines[:2]):
        dr.text((x, hy + 40 + i * 44), ln, font=fc, fill=INK)


def detail(d: date, pair: list[dict], page: str) -> Image.Image:
    img = Image.new("RGB", (W, H), WHITE)
    dr = ImageDraw.Draw(img)
    _half(img, dr, pair[0], 76)
    _half(img, dr, pair[1], 700)
    dr.text((M, H - 40), R.ACCOUNT, font=S(24, 500), fill=(140, 140, 148), anchor="lm")
    dr.text((W - M, H - 40), f"{d.month}월 {d.day}일  {page}", font=S(24, 700), fill=(140, 140, 148), anchor="rm")
    return img


def build(d: date, out: Path) -> tuple[list[Path], str]:
    ij = iljin(d)
    rows = [reading(ij, z) for z in range(12)]
    files = [R.save(cover(d, rows), out / "01.jpg")]
    for i in range(0, 12, 2):
        n = i // 2 + 2
        files.append(R.save(detail(d, rows[i:i + 2], f"{n} / 7"), out / f"{n:02d}.jpg"))
    good = "·".join(r["띠"] for r in rows if r["등급"] == "좋음")
    cap = "\n".join([x for x in [
        f"{R.date_label(d)} 내일은 이렇게 해보세요",
        f"내일 사람 일이 잘 풀리는 띠는 {good}." if good else "",
        "내 띠를 찾고, 옆으로 넘겨 누구와 무슨 일이 있을지 확인해 보세요.",
        "댓글에 내 띠를 남겨 주세요. 같은 띠끼리 내일 계획을 나눠 보세요.",
    ] if x] + ["", TAGS])
    (out / "caption.txt").write_text(cap, encoding="utf-8")
    return files, cap
