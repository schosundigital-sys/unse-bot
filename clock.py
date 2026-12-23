"""게시 시계 – GitHub 예약(schedule)은 6~9시간씩 늦게 시작되는 일이 잦아서,
이 스크립트가 Actions 안에서 계속 돌며 게시 20분 전에 게시 워크플로를 직접 실행(workflow_dispatch)합니다.
workflow_dispatch 실행은 바로 시작되므로 정각 게시가 됩니다.

한 번 실행에 최대 5시간 30분 머문 뒤 자기 자신을 다시 실행해 이어 갑니다.
시작할 때 최근 4시간 안에 놓친 게시가 있으면 바로 보충합니다.
DRY=1 이면 계획만 출력하고 아무것도 실행하지 않습니다.
"""
from __future__ import annotations

import datetime as dt
import json
import os
import time
import urllib.error
import urllib.request


KST = dt.timezone(dt.timedelta(hours=9))  # 한국은 서머타임 없음
REPO = os.environ.get("GITHUB_REPOSITORY", "schosundigital-sys/unse-bot")
TOKEN = os.environ.get("GH_TOKEN", "")
DRY = os.environ.get("DRY") == "1"

# (워크플로, 슬롯, 게시 시각, 게시 기록 파일 이름의 날짜 보정(일), 기록 파일 접두)
SLOTS = [
    ("post.yml", "morning", "07:00", 0, ""),
    ("post.yml", "love", "12:00", 0, ""),       # 연애 카드뉴스
    ("post.yml", "evening", "17:30", 1, ""),
    ("post.yml", "weekly", "21:00", 0, ""),     # 일요일만 (ONLY 참고)
]
SINCE = {"love": dt.date(2026, 12, 19)}   # 이 날짜부터 나가는 슬롯 (연결한 당일 늦은 보충 게시 방지)
UNTIL = {"love": dt.date(2026, 12, 23)}  # 이 날짜까지만 나가는 슬롯 (연애 카드뉴스는 12/23 을 끝으로 중단, 저녁 게시는 12/23 에 되살림)
ONLY = {"weekly": 6}                 # 특정 요일에만 나가는 슬롯 (월=0 … 일=6)
LEAD = dt.timedelta(minutes=20)      # 게시 몇 분 전에 실행시킬지 (영상 만들 시간)
RUN = dt.timedelta(hours=5, minutes=30)
CATCHUP = dt.timedelta(hours=4)      # 이 시간 안에 놓친 게시는 늦게라도 올림


def api(method: str, path: str, body: dict | None = None) -> int:
    req = urllib.request.Request(
        f"https://api.github.com/repos/{REPO}/{path}", method=method,
        data=json.dumps(body).encode() if body else None,
        headers={"Authorization": f"Bearer {TOKEN}", "Accept": "application/vnd.github+json",
                 "X-GitHub-Api-Version": "2022-11-28"})
    for i in range(3):
        try:
            with urllib.request.urlopen(req, timeout=30) as r:
                return r.status
        except urllib.error.HTTPError as e:
            if e.code in (404, 422):
                return e.code
            print("API 오류", e.code, e.read()[:200])
        except Exception as e:
            print("네트워크 오류", e)
        time.sleep(10 * (i + 1))
    return 0


def at(day: dt.date, hhmm: str) -> dt.datetime:
    h, m = map(int, hhmm.split(":"))
    return dt.datetime(day.year, day.month, day.day, h, m, tzinfo=KST)


def posted(day: dt.date, slot) -> bool:
    wf, name, _, offset, prefix = slot
    f = f"{(day + dt.timedelta(days=offset)).isoformat()}-{prefix}{name}.json"
    if DRY:
        return False
    return api("GET", f"contents/posted/{f}?ref=main") == 200


def dispatch(wf: str, inputs: dict) -> None:
    print(f"{dt.datetime.now(KST):%m-%d %H:%M:%S} 실행 → {wf} {inputs}", flush=True)
    if not DRY:
        print("  결과", api("POST", f"actions/workflows/{wf}/dispatches", {"ref": "main", "inputs": inputs}))


def main() -> None:
    now = dt.datetime.now(KST)
    end = now + RUN
    today = now.date()
    print(f"시작 {now:%m-%d %H:%M}, 이번 실행은 {end:%m-%d %H:%M}까지")

    # 1) 놓친 게시 보충 / 이미 준비 시간 안에 들어온 게시는 바로 실행
    for day in (today - dt.timedelta(days=1), today):
        for s in SLOTS:
            if ONLY.get(s[1], day.weekday()) != day.weekday() or day < SINCE.get(s[1], day) or day > UNTIL.get(s[1], day):
                continue
            t = at(day, s[2])
            if t - LEAD <= now < t + CATCHUP and not posted(day, s):
                wait = s[2] if now < t else ""
                dispatch(s[0], {"slot": s[1], "publish": "true", "wait": wait})

    # 2) 이번 실행 시간 안의 게시를 정각 20분 전에 실행
    plan = []
    for day in (today, today + dt.timedelta(days=1)):
        for s in SLOTS:
            if ONLY.get(s[1], day.weekday()) != day.weekday() or day < SINCE.get(s[1], day) or day > UNTIL.get(s[1], day):
                continue
            fire = at(day, s[2]) - LEAD
            if now < fire < end:
                plan.append((fire, day, s))
    plan.sort(key=lambda x: x[0])
    for fire, day, s in plan:
        print(f"예정 {fire:%m-%d %H:%M} → {s[0]} {s[1]} ({s[2]} 게시)")
    for fire, day, s in plan:
        sec = (fire - dt.datetime.now(KST)).total_seconds()
        if sec > 0 and not DRY:
            time.sleep(sec)
        if not posted(day, s):
            dispatch(s[0], {"slot": s[1], "publish": "true", "wait": s[2]})

    # 3) 남은 시간을 채운 뒤 다음 실행으로 넘김
    sec = (end - dt.datetime.now(KST)).total_seconds()
    if sec > 0 and not DRY:
        time.sleep(sec)
    dispatch("clock.yml", {})


if __name__ == "__main__":
    main()
