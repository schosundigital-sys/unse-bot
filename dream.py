"""운세의신 꿈해몽 데이터 – 수집·분류·선택.

  python dream.py fetch     # unsin.co.kr 꿈해몽 전체를 data/dreams.json 으로 저장 (가끔 한 번만)
  python dream.py stats     # 분류 결과 확인

각 꿈은 해석 문장의 좋은 말/나쁜 말로 길몽·흉몽을 나누고, 자식·잉태 같은 말이 있으면 태몽으로 표시합니다.
"""
from __future__ import annotations

import html
import json
import random
import re
import sys
import time
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).parent
DATA = ROOT / "data" / "dreams.json"
POSTED = ROOT / "posted"
FORM = "https://www.unsin.co.kr/unse/free/dreamsolve/form"
RESULT = "https://www.unsin.co.kr/unse/free/dreamsolve/result"

# 인스타 정책상 쓰지 않을 키워드·표현
SKIP_KEYWORDS = {"성교", "성기", "엉덩이", "죽음"}
SKIP_WORDS = ["성교", "성기", "정사", "섹스", "자살", "시체", "강간", "알몸", "나체", "피투성이"]
# 릴스에 올리기엔 너무 무거운 해석 (데이터엔 두되 선택에서 제외)
HEAVY = ["죽음을 예지", "목숨", "얼마 남지", "사망", "장례"]

GOOD = {
    "재물": 2, "재수": 2, "횡재": 3, "대길": 3, "길하": 2, "행운": 3, "귀인": 2, "경사": 3, "성공": 2,
    "이루": 2, "얻": 1, "즐기": 1, "기쁨": 2, "기쁜": 2, "즐거": 2, "순조": 2, "번창": 3, "발전": 2, "출세": 3,
    "승진": 3, "합격": 3, "당선": 3, "취직": 2, "입학": 2, "부자": 3, "큰돈": 3, "돈을 벌": 3, "이익": 2,
    "명예": 2, "권리": 1, "행복": 2, "좋은": 1, "좋아": 1, "해결": 2, "성사": 2, "소원": 2, "건강해": 2,
    "결혼": 1, "도움": 1, "인기": 1, "풍족": 2, "부귀": 3, "길몽": 3, "극복": 2, "회복": 2, "유명": 2,
}
BAD = {
    "손해": 2, "잃": 2, "망신": 3, "다툼": 2, "싸움": 1, "구설": 2, "실수": 2, "흉": 3, "근심": 2,
    "걱정": 2, "병": 2, "질병": 3, "사고": 3, "실패": 3, "불길": 3, "불운": 3, "재난": 3, "곤란": 2,
    "어려": 1, "고생": 2, "슬픔": 2, "슬픈": 2, "죽": 2, "이별": 2, "파산": 3, "손실": 2, "배신": 3,
    "사기": 2, "도난": 2, "도둑": 2, "불행": 3, "고통": 2, "조심": 1, "주의": 1, "다치": 2, "상처": 2,
    "누명": 3, "방해": 2, "좌절": 2, "흉몽": 3, "액운": 3, "화를 입": 3, "실직": 3, "(?<!책)망하": 3,
    "빈곤": 2, "깨지": 1, "가난": 2,
}
# 사람들이 많이 검색하는 꿈 키워드 (아침 길몽 모음에서 우선)
POPULAR = {"뱀", "돼지", "용", "돈", "지폐", "호랑이", "물고기", "아기", "이", "머리카락", "연예인", "시험",
           "임신", "보석", "소", "개", "고양이", "쥐", "조상", "부모", "자동차", "꽃", "과일", "똥"}
TAEMONG = ["태몽", "잉태", "임신", "자식을 얻", "아들을 낳", "딸을 낳", "아이를 낳", "귀한 자식", "자녀를 얻"]


@dataclass
class Dream:
    id: int
    category: str
    keyword: str
    title: str     # "뱀 껍질 속에서 용이 나오는 꿈"
    text: str      # 해석
    score: float
    label: str     # 길몽 | 흉몽 | 태몽 | 보통


def _clean(s: str) -> str:
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", "", s))).strip()


def good_bad(text: str) -> tuple[int, int]:
    g = sum(v * len(re.findall(w, text)) for w, v in GOOD.items())
    b = sum(v * len(re.findall(w, text)) for w, v in BAD.items())
    return g, b


def score_text(text: str) -> float:
    g, b = good_bad(text)
    return g - b


def clear_cut(d: "Dream") -> bool:
    """좋은 말만 있거나 나쁜 말만 있는 꿈 (퀴즈 정답이 애매하지 않게)."""
    g, b = good_bad(d.text)
    return (d.label in ("길몽", "태몽") and g >= 3 and b == 0) or (d.label == "흉몽" and b >= 3 and g == 0)


def label_of(text: str, s: float) -> str:
    if any(w in text for w in TAEMONG):
        return "태몽"
    if s >= 2:
        return "길몽"
    if s <= -2:
        return "흉몽"
    return "보통"


def fetch() -> list[dict]:
    import requests

    ses = requests.Session()
    ses.headers["User-Agent"] = "Mozilla/5.0 (compatible; unse-card-bot/1.0)"
    page = ses.get(FORM, timeout=30).text
    acc = page[page.find('id="accordionExample"'):page.find("goResult();")]
    cats = re.split(r'<button class="accordion-button[^"]*"[^>]*>', acc)[1:]
    pairs = []
    for c in cats:
        cat = _clean(c.split("</button>", 1)[0])
        for kw in re.findall(r"<li[^>]*>([^<]+)</li>", c):
            pairs.append((cat, kw.strip()))
    print(f"키워드 {len(pairs)}개")

    out, seen = [], set()
    for cat, kw in pairs:
        if kw in SKIP_KEYWORDS:
            continue
        for i in range(3):
            try:
                t = ses.post(RESULT, data={"name1": kw}, headers={"Referer": FORM}, timeout=30).text
                break
            except Exception as e:  # 일시 오류 재시도
                print("  재시도", kw, e)
                time.sleep(5 * (i + 1))
        items = re.findall(r'aria-controls="collapse\d+">(.*?)</button>.*?<div class="accordion-body">(.*?)</div>', t, re.S)
        n = 0
        for a, b in items:
            title, text = _clean(a), _clean(b)
            if not text or "꿈" not in title or (title, text) in seen:
                continue
            if any(w in title + text for w in SKIP_WORDS):
                continue
            seen.add((title, text))
            out.append(dict(category=cat, keyword=kw, title=title, text=text))
            n += 1
        print(f"  {cat}/{kw}: {n}")
        time.sleep(0.4)
    for i, d in enumerate(out):
        d["id"] = i + 1
    DATA.parent.mkdir(exist_ok=True)
    DATA.write_text(json.dumps(out, ensure_ascii=False, indent=0), encoding="utf-8")
    print(f"저장 {len(out)}개 → {DATA.relative_to(ROOT).as_posix()}")
    return out


def _proof(t: str) -> str:
    """맞춤법·띄어쓰기 교정 (운세 문장과 같은 규칙) + 마침표·쉼표 뒤 빠진 칸."""
    import spell
    t = spell.fix(t)
    return re.sub(r"([가-힣])([.,])(?=[가-힣])", r"\1\2 ", t).strip()


def load() -> list[Dream]:
    rows = json.loads(DATA.read_text(encoding="utf-8"))
    out = []
    for r in rows:
        title, text = _proof(r["title"]), _proof(r["text"])
        s = score_text(text)
        out.append(Dream(r["id"], r["category"], r["keyword"], title, text, s, label_of(text, s)))
    return out


def used_ids() -> set[int]:
    """이미 게시한 꿈 번호 (posted/*-dream_*.json)."""
    ids: set[int] = set()
    for p in POSTED.glob("*-dream_*.json"):
        try:
            ids.update(json.loads(p.read_text(encoding="utf-8")).get("dreams", []))
        except Exception:
            pass
    return ids


def recent_keywords(days: int = 10) -> list[str]:
    files = sorted(POSTED.glob("*-dream_*.json"))[-days * 2:]
    kws = []
    for p in files:
        try:
            kws.append(json.loads(p.read_text(encoding="utf-8")).get("keyword", ""))
        except Exception:
            pass
    return kws


def _fits(d: Dream) -> bool:
    """릴스 화면에 들어가는 길이만."""
    return 8 <= len(d.title) <= 46 and 10 <= len(d.text) <= 130 and not any(w in d.text for w in HEAVY)


def pick_collection(seed: int, n: int = 4) -> tuple[str, list[Dream]]:
    """아침용: 한 키워드의 길몽(태몽 포함) n개."""
    rnd = random.Random(seed)
    used, recent = used_ids(), set(recent_keywords())
    pool: dict[str, list[Dream]] = {}
    for d in load():
        if d.id not in used and d.label in ("길몽", "태몽") and d.score >= 3 and _fits(d):
            pool.setdefault(d.keyword, []).append(d)
    kws = [k for k, v in pool.items() if len(v) >= n]
    fresh = [k for k in kws if k not in recent] or kws
    if not fresh:
        raise RuntimeError("남은 길몽이 부족합니다. dream.py fetch 로 데이터를 새로 받거나 posted 기록을 정리하세요.")
    hot = [k for k in fresh if k in POPULAR]
    kw = rnd.choice(sorted(hot)) if hot and rnd.random() < 0.7 else rnd.choice(sorted(fresh))  # 많이 찾는 꿈 우선
    ds = sorted(pool[kw], key=lambda d: -d.score)[: n * 2]
    rnd.shuffle(ds)
    return kw, sorted(ds[:n], key=lambda d: d.score)  # 점점 더 좋은 꿈 순서로


def pick_quiz(seed: int) -> tuple[Dream, list[Dream]]:
    """밤용: 길몽/흉몽이 분명한 꿈 하나 + 같은 키워드 보너스 꿈 2개."""
    rnd = random.Random(seed)
    used, recent = used_ids(), set(recent_keywords())
    want = "흉몽" if (seed // 2) % 2 else "길몽"   # 정답이 날짜마다 번갈아 나오게 (seed = 날짜*2+1)
    all_ = [d for d in load() if d.id not in used and _fits(d)]
    cands = [d for d in all_ if d.label == want and clear_cut(d) and d.keyword not in recent]
    cands = cands or [d for d in all_ if d.label == want and clear_cut(d)]
    q = rnd.choice(sorted(cands, key=lambda d: d.id))
    bonus = [d for d in all_ if d.keyword == q.keyword and d.id != q.id and clear_cut(d)]
    rnd.shuffle(bonus)
    return q, bonus[:2]


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else "stats"
    if cmd == "fetch":
        fetch()
    else:
        ds = load()
        from collections import Counter
        print(len(ds), Counter(d.label for d in ds))
        for lb in ("길몽", "흉몽", "태몽", "보통"):
            ex = [d for d in ds if d.label == lb][:4]
            for d in ex:
                print(f"[{lb} {d.score:+.0f}] {d.title} → {d.text[:60]}")
