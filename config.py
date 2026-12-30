"""하루 게시 슬롯 설정.
실제 실행 시각은 .github/workflows/post.yml 의 cron(UTC)이 정합니다.
  morning : 매일 07:00 KST  오늘의 운세 날씨 (weather.py – 12띠를 맑음·구름 조금·흐림·비로 나눈 5장)
  evening : 매일 17:30 KST  내일은 이렇게 해보세요 (advice.py – 띠별 대인운·처세 7장, 자체 규칙)
            2026-12-21 에 끝냈다가 2026-12-23 에 되살림 (평균 조회수 2,237 로 가장 높았음). 12/21 하루는 신년 종합편(kind="newyear")이 나감
  love    : 12:00 KST  연애 카드뉴스 (share_card.py). 2026-12-23 을 끝으로 자동 게시에서 뺌 (평균 조회수 505, 저장·공유 0).
            되살리려면 clock.py UNTIL 의 love 를 지우고 post.yml 예약 2줄을 되돌림. 수동 실행(slot=love)은 그대로 됨
  weekly  : 일요일 21:00 KST  다음 주 운세 날씨 + 달력 (weekly.py – 2장)
  (07:00 운세 릴스는 아침 카드와 같은 실행에서 함께 게시 – 2026-12-21 에 뺐다가 12-31 에 되살림.
   08:30 꿈해몽 릴스는 2026-12-18 에 자동 게시에서 뺌. 시각은 clock.py)
"""

SLOTS = {
    "morning": dict(
        day_offset=0, kind="weather",   # 예전 출생연도별 카드로 되돌리려면 kind="yearly"
        zodiacs=range(0, 12), per_card=2,
        title="오늘의 운세", subtitle="출생연도별 운세",
        theme="hanji",   # (kind="yearly" 일 때만 쓰임)
    ),
    "evening": dict(
        day_offset=1, kind="advice",   # 신년 띠별 종합편은 kind="newyear", 예전 띠별 운세 카드는 kind="zodiac"
        zodiacs=range(0, 12), per_card=3,
        title="내일의 운세", subtitle="띠별 운세",
        theme="navy",    # (kind="zodiac" 일 때만 쓰임)
    ),
    "love": dict(day_offset=0, kind="love", title="연애 카드뉴스"),
    "weekly": dict(day_offset=0, kind="weekly", title="다음 주 운세 날씨와 달력"),
}

TAGS = "#오늘의운세 #내일의운세 #띠별운세 #운세"


def caption(slot: dict, date_label: str, names: list[str]) -> str:
    guide = "태어난 해를 찾아 확인해 보세요." if slot["kind"] == "yearly" else "내 띠의 운세를 확인해 보세요."
    return "\n".join([
        f"{date_label} {slot['title']}",
        guide,
        "",
        TAGS,
    ])
