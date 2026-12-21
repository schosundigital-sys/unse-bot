"""다음 주 미리 보기 – 일요일 낮 12시에 나가는 2장짜리 캐러셀.

  1장: 다음 주 운세 날씨 (12띠 × 7일 예보표. 아침 운세 날씨와 같은 기준이라 그날 아침 게시물과 일치)
  2장: 다음 주 달력 (일진·음력·절기·손 없는 날)
음력·절기·손 없는 날은 data/manse.json (2026-12-01 ~ 2028-02-29). 그 뒤 날짜는 일진만 표시됩니다.
"""
from __future__ import annotations

import json
from datetime import date, timedelta
from pathlib import Path

from PIL import Image, ImageDraw

import advice
import fortune
import hook
import render as R
import weather as WX

ROOT = Path(__file__).parent
W, H, M = 1080, 1350, 64
INK, WHITE, GRAY = (28, 26, 30), (255, 255, 255), (110, 110, 115)
TOM, TEAL = (222, 84, 60), (47, 127, 121)
T_SKY, T_PINK, T_ROW = (222, 236, 248), (252, 226, 233), (244, 245, 249)
WD = "월화수목금토일"
TAGS = "#주간운세 #운세날씨 #손없는날 #띠별운세 #운세"
F = WX.F


def _span(days) -> str:
    return f"{days[0].month}월 {days[0].day}일 ~ {days[-1].month}월 {days[-1].day}일"


def forecast(days: list[date]) -> Image.Image:
    grid = {}
    for i, d in enumerate(days):
        for rank, r in enumerate(hook.rank(fortune.fetch(d), seed=d.toordinal())):
            grid[(r.z.name, i)] = rank // 3
    img = Image.new("RGB", (W, H), WHITE)
    dr = ImageDraw.Draw(img)
    dr.text((M, 56), _span(days), font=F(32, 700), fill=(120, 120, 125))
    dr.text((M, 100), "다음 주 운세 날씨", font=F(92, 900), fill=INK)
    x0, cw, y0, rh = M + 190, (W - 2 * M - 190) // 7, 300, 76
    for i, d in enumerate(days):
        cx = x0 + i * cw + cw // 2
        dr.text((cx, 246), WD[d.weekday()], font=F(32, 900), fill=TOM if d.weekday() == 6 else INK, anchor="mm")
        dr.text((cx, 280), str(d.day), font=F(22, 600), fill=(130, 130, 135), anchor="mm")
    for k, (n, _) in enumerate(fortune.ZODIAC):
        y, nm = y0 + k * rh, n.replace("띠", "")
        if k % 2 == 0:
            dr.rounded_rectangle([M, y, W - M, y + rh], radius=24, fill=T_ROW)
        ic = advice.icon(advice.TTI[k], 64)
        img.paste(ic, (M + 10, y + 6), ic)
        dr.text((M + 84, y + rh / 2), nm, font=F(30 if len(nm) < 3 else 24, 800), fill=INK, anchor="lm")
        for i in range(7):
            w = WX.icons()[grid[(n, i)]]
            s = min(62 / w.width, 56 / w.height)
            w = w.resize((round(w.width * s), round(w.height * s)), Image.LANCZOS)
            img.paste(w, (x0 + i * cw + (cw - w.width) // 2, y + (rh - w.height) // 2), w)
    y, x = y0 + 12 * rh + 22, M
    for k, (lab, *_r) in enumerate(WX.GROUPS):
        w = WX.icons()[k]
        w = w.resize((round(w.width * 40 / w.height), 40), Image.LANCZOS)
        img.paste(w, (x, y), w)
        dr.text((x + w.width + 10, y + 20), lab, font=F(24, 700), fill=(90, 90, 100), anchor="lm")
        x += w.width + 10 + int(F(24, 700).getlength(lab)) + 36
    WX._logo(img, W - M, y - 2)
    return img


def calendar(days: list[date]) -> Image.Image:
    cal = json.loads((ROOT / "data" / "manse.json").read_text(encoding="utf-8"))
    img = Image.new("RGB", (W, H), WHITE)
    dr = ImageDraw.Draw(img)
    dr.text((M, 56), _span(days), font=F(32, 700), fill=(120, 120, 125))
    dr.text((M, 100), "다음 주 달력", font=F(96, 900), fill=INK)
    y, rh = 250, 138
    for d in days:
        r, wk, ij = cal.get(d.isoformat(), {}), d.weekday(), advice.iljin(d)
        dr.rounded_rectangle([M, y, W - M, y + rh - 12], radius=32, fill=T_PINK if wk == 6 else T_SKY if wk == 5 else T_ROW)
        dr.text((M + 34, y + 63), f"{d.day}", font=F(76, 900), fill=TOM if wk == 6 else INK, anchor="lm")
        dr.text((M + 150, y + 63), WD[wk], font=F(40, 800), fill=TOM if wk == 6 else (70, 70, 85), anchor="lm")
        z = advice.TTI[advice.JI.index(ij[1])]
        ic = advice.icon(z, 96)
        img.paste(ic, (M + 222, y + 15), ic)
        lunar = "음력" in r
        dr.text((M + 336, y + (40 if lunar else 63)), f"{ij}일 · {z}의 날", font=F(32, 800), fill=INK, anchor="lm")
        if lunar:
            dr.text((M + 336, y + 88), f'음력 {r["음력"][0]}월 {r["음력"][1]}일', font=F(26, 500), fill=(90, 90, 100), anchor="lm")
        x = W - M - 28
        marks = ([(" ".join(r["절기"]), TOM)] if "절기" in r else []) + ([("손 없는 날", TEAL)] if r.get("손없는날") else [])
        for lab, col in marks:
            f = F(28, 800)
            w = f.getlength(lab) + 40
            dr.rounded_rectangle([x - w, y + 34, x, y + 92], radius=29, fill=col)
            dr.text((x - w / 2, y + 63), lab, font=f, fill=WHITE, anchor="mm")
            x -= w + 10
        y += rh
    dr.text((M, H - 86), "이사·약속 잡을 때 저장해 두세요", font=F(28, 700), fill=GRAY)
    WX._logo(img, W - M, H - 98)
    return img


def build(d: date, out: Path) -> tuple[list[Path], str]:
    """d = 게시하는 날(일요일). 그다음 월요일부터 일요일까지를 다룸."""
    mon = d + timedelta(days=(7 - d.weekday()) % 7 or 7)
    days = [mon + timedelta(days=i) for i in range(7)]
    files = [R.save(forecast(days), out / "01.jpg"), R.save(calendar(days), out / "02.jpg")]
    cap = "\n".join([
        f"{_span(days)} 다음 주 운세 날씨와 달력",
        "내 띠의 한 주 날씨를 미리 보고, 옆으로 넘겨 손 없는 날과 절기를 확인해 보세요.",
        "저장해 두면 약속 잡을 때 편합니다.",
        "다음 주에 맑음이 제일 많은 띠는 누구인지 댓글로 알려 주세요.",
        "",
        TAGS,
    ])
    (out / "caption.txt").write_text(cap, encoding="utf-8")
    return files, cap
