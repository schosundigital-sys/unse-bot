"""릴스 훅·운세 날씨용 띠 순위.

  먼저 띠 총평 문장의 어조(data/summary_tone.json, 2 아주 좋음 ~ -2 아주 나쁨)로 줄을 세우고,
  어조가 같은 띠끼리는 운세 문장 속 좋은 말/나쁜 말을 센 점수로 가립니다 (무료, API 없음).
  총평은 카드에서 띠 이름 바로 아래 굵게 보이는 문장이라, 날씨 칸과 어긋나지 않게 어조를 가장 먼저 봅니다.

  TOP 3   : 순위가 가장 높은 띠 3개 (3위 → 2위 → 1위 순서로 공개)
  주의 띠 : 순위가 가장 낮은 띠 1개
  나머지  : 그 외 8개 띠 (띠 순서대로)
"""
from __future__ import annotations

import difflib
import json
import random
import re
from dataclasses import dataclass
from datetime import date
from functools import lru_cache
from pathlib import Path

from fortune import Zodiac

GOOD = {
    "재물": 2, "재수": 2, "복": 2, "횡재": 3, "대길": 3, "길하": 2, "행운": 3, "귀인": 2, "경사": 2, "성공": 2,
    "이루": 2, "얻": 2, "기쁨": 2, "기쁜": 2, "기분좋": 2, "즐거": 2, "순조": 2, "순항": 2, "양호": 2,
    "평온": 1, "편안": 1, "좋은 소식": 3, "좋은": 1, "좋습니다": 1, "상승": 2, "도움": 2, "형통": 3,
    "이익": 2, "합격": 2, "승진": 2, "인기": 1, "사랑": 1, "신뢰": 1, "생동": 2, "풍족": 2, "번창": 3,
    "순풍": 3, "희망": 2, "해소": 1, "감사": 1, "행복": 2, "성사": 2, "보람": 2, "만족": 2, "빛나": 2,
    "만사": 2, "기분 좋": 2, "성과": 2, "금전운": 2, "활기": 1, "반겨": 1,
}
BAD = {
    "손해": 2, "잃": 2, "망신": 3, "다툼": 2, "다투": 2, "구설": 2, "실수": 2, "흉": 3, "근심": 2,
    "걱정": 1, "조심": 1, "주의": 1, "유의": 1, "막히": 2, "고생": 2, "곤란": 2, "괴로": 2, "실패": 3,
    "불안": 2, "어려": 1, "지쳐": 1, "피로": 1, "상해": 2, "나쁜": 2, "놓치": 1, "가벼워": 1, "지출": 1,
    "건강운이 안좋": 3, "흠": 1, "경솔": 2, "어수선": 1, "가라앉": 1, "돈을 좀 써야": 2,
    "탐내": 1, "헛된": 1, "스트레스": 1, "끝이 없": 1, "분명치": 1, "어렵": 2,
    # 좋은 말을 뒤집는 표현 ("성과가 있지 않는", "보람없이", "이루어지지 않습니다")은 좋은 말 점수보다 크게 깎음
    "있지 않": 4, "(?<!틀림)(?<!어김)없이": 3, "가로막": 3, "음해": 3, "초조": 2, "뜻대로 되지": 3, "험한": 2, "지지 않": 4, "따르지 않": 3, "못하": 2, "무너": 3, "재난": 3, "수난": 2,
    "수심": 2, "위태": 2, "실망": 1, "허망": 2, "헛수고": 3, "손재": 2, "후회": 2,
}

# 날마다 바뀌는 훅 문구 (같은 문구 반복으로 식상해지지 않게)
HOOKS = [
    ("오늘 운 터지는 띠", "TOP 3"),
    ("오늘 대박 나는 띠", "TOP 3"),
    ("오늘 웃게 될 띠", "TOP 3"),
    ("오늘 일 풀리는 띠", "TOP 3"),
]


@dataclass
class Ranked:
    z: Zodiac
    score: float
    best: tuple[str, str] | None   # 가장 좋은 출생연도 한 줄
    worst: tuple[str, str] | None  # 가장 조심할 출생연도 한 줄


def _score(text: str) -> float:
    s = 0.0
    for w, v in GOOD.items():
        s += v * len(re.findall(w, text))
    for w, v in BAD.items():
        s -= v * len(re.findall(w, text))
    return s


TONE_FILE = Path(__file__).parent / "data" / "summary_tone.json"
# 어조 우선 순위는 2027-01-01 날짜의 운세부터 적용 (그 전 날짜는 예전 순위 그대로).
# 12/27 에 게시한 주간 달력(12/28~1/3)과는 1/1~1/3 사흘이 달라지지만, 12/31 부터 다시 나가는 릴스가
# 'TOP 3' 띠의 총평을 화면에 그대로 띄우므로 총평과 어긋나는 순위를 새해 첫날부터 없앰.
# 1/4 주부터는 주간 달력도 새 순위라 서로 맞습니다. 그 뒤에는 이 날짜 조건을 지워도 됩니다.
TONE_FROM = date(2027, 1, 1).toordinal()


def _key(text: str) -> str:
    return re.sub(r"[^0-9A-Za-z가-힣]", "", text)


@lru_cache(maxsize=1)
def _tones() -> dict[str, int]:
    try:
        return {_key(k): int(v) for k, v in json.loads(TONE_FILE.read_text(encoding="utf-8")).items()}
    except Exception as e:  # 사전을 못 읽어도 게시는 계속 (낱말 점수로 대신)
        print(f"총평 어조 사전을 읽지 못했습니다: {e}")
        return {}


@lru_cache(maxsize=4096)
def tone(summary: str) -> int:
    """총평 문장의 어조: 2(아주 좋음) 1(좋음) 0(중립) -1(조심) -2(나쁨).

    운세 사이트의 총평은 1,200개쯤 되는 정해진 문장이 돌아가며 나오므로 문장마다 미리 매겨 둔 값을 씁니다.
    맞춤법 교정 등으로 글자가 조금 달라졌으면 가장 비슷한 문장의 값을, 처음 보는 문장이면 낱말 점수의 부호를 씁니다.
    """
    tones, k = _tones(), _key(summary)
    if k in tones:
        return tones[k]
    near = difflib.get_close_matches(k, tones.keys(), n=1, cutoff=0.9)
    if near:
        return tones[near[0]]
    s = _score(summary)
    return 1 if s > 0 else -1 if s < 0 else 0


def rank(zs: list[Zodiac], seed: int = 0) -> list[Ranked]:
    """seed 는 그 운세의 날짜(date.toordinal()). 동점을 날짜별로 섞는 데와 TONE_FROM 판단에 씁니다."""
    rnd = random.Random(seed)
    out = []
    for z in zs:
        ys = [(y, t, _score(t)) for y, t in z.years]
        # 총평 어조가 한 단계 다르면 출생연도별 문장 점수로는 뒤집히지 않게 크게 벌림
        lead = tone(z.summary) * 100 if seed >= TONE_FROM else 0
        total = lead + _score(z.summary) * 2 + sum(s for *_, s in ys) + rnd.random() * 0.01  # 동점은 날짜별로 섞기
        best = max(ys, key=lambda r: r[2], default=None)
        worst = min(ys, key=lambda r: r[2], default=None)
        out.append(Ranked(z, total, best[:2] if best else None, worst[:2] if worst else None))
    return sorted(out, key=lambda r: r.score, reverse=True)


def pick(zs: list[Zodiac], seed: int = 0):
    """(훅 문구, TOP3[1위,2위,3위], 주의 띠, 나머지 8띠[띠 순서])"""
    r = rank(zs, seed)
    top, warn = r[:3], r[-1]
    used = {x.z.name for x in top} | {warn.z.name}
    rest = [x for x in sorted(r, key=lambda x: [z.name for z in zs].index(x.z.name)) if x.z.name not in used]
    hook = HOOKS[seed % len(HOOKS)]
    return hook, top, warn, rest


if __name__ == "__main__":
    import sys
    from datetime import date

    import fortune

    d = date.fromisoformat(sys.argv[1]) if len(sys.argv) > 1 else date.today()
    for x in rank(fortune.fetch(d), d.toordinal()):
        print(f"{tone(x.z.summary):+d} {x.score:7.1f} {x.z.name:5} | {x.z.summary[:40]} | best={x.best}")
