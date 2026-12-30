"""@unse_official 인사이트 수집 – Instagram Graph API.

계정 지표(팔로워 추이·도달 등)와 게시물별 지표(도달·조회·좋아요·댓글·저장·공유·릴스 시청 시간)를 모아
JSON 하나로 저장합니다. 저장소가 공개라서 결과는 insights/public.pem 으로 암호화한 뒤에만 올립니다.

  python insights/collect.py out.json
필요한 환경변수: IG_ACCESS_TOKEN, (선택) IG_USER_ID, GRAPH_HOST, GRAPH_VERSION
"""
from __future__ import annotations

import json
import os
import sys
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

import requests

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from publish import _base, find_ig_user_id  # noqa: E402

TOKEN = os.environ["IG_ACCESS_TOKEN"]
ERRORS: list[str] = []


def get(path: str, **params) -> dict:
    params["access_token"] = TOKEN
    for i in range(3):
        try:
            r = requests.get(f"{_base()}/{path}", params=params, timeout=60)
            body = r.json() if r.content else {}
            if r.ok and "error" not in body:
                return body
            err = body.get("error", {})
            msg = f"{path} {params.get('metric', params.get('fields', ''))[:60]}: {err.get('code')} {err.get('message', r.text[:200])}"
            if r.status_code in (400, 403):  # 지원 안 하는 지표 등 – 재시도 무의미
                raise ValueError(msg)
        except ValueError:
            raise
        except requests.RequestException as e:
            msg = f"{path} 네트워크 오류 {e}"
        time.sleep(5 * (i + 1))
    raise RuntimeError(msg)


def split(uid: str, metric: str, bd: str, since: int, until: int) -> dict:
    """계정 지표 하나를 기준(팔로워 여부·게시물 종류)으로 나눈 합계."""
    try:
        body = get(f"{uid}/insights", metric=metric, period="day", metric_type="total_value",
                   breakdown=bd, since=since, until=until)
        res = body["data"][0]["total_value"]["breakdowns"][0]["results"]
        return {"/".join(r["dimension_values"]): r["value"] for r in res}
    except Exception as e:
        return {"error": str(e)[:200]}


def try_metrics(path: str, sets: list[str], **extra) -> dict:
    """지표 묶음을 차례로 시도 (API 버전·게시물 종류마다 지원 지표가 달라서)."""
    for metrics in sets:
        try:
            body = get(path, metric=metrics, **extra)
            out = {}
            for m in body.get("data", []):
                if "total_value" in m:
                    out[m["name"]] = m["total_value"].get("value")
                elif m.get("values"):
                    out[m["name"]] = m["values"][-1].get("value") if len(m["values"]) == 1 else m["values"]
            return out
        except Exception as e:
            ERRORS.append(str(e)[:300])
    return {}


def main() -> None:
    out_path = Path(sys.argv[1])
    uid = os.getenv("IG_USER_ID") or "17841433482825315"  # @unse_official
    now = datetime.now(timezone.utc)
    report: dict = {"collected_at": now.isoformat()}

    report["account"] = get(uid, fields="username,followers_count,follows_count,media_count")
    # 토큰에 들어 있는 권한 목록 (토큰 값 자체는 저장하지 않음)
    try:
        report["permissions"] = {p["permission"]: p["status"] for p in get("me/permissions").get("data", [])}
    except Exception as e:
        report["permissions"] = {"error": str(e)[:200]}
    try:
        report["token_owner"] = get("me", fields="id,name")
    except Exception as e:
        report["token_owner"] = {"error": str(e)[:200]}

    # 계정 일별 지표 (최근 30일, API 한도상 30일 단위)
    since, until = int((now - timedelta(days=29)).timestamp()), int(now.timestamp())
    report["follower_count_daily"] = try_metrics(f"{uid}/insights", ["follower_count"], period="day",
                                                 since=since, until=until)
    report["reach_daily"] = try_metrics(f"{uid}/insights", ["reach"], period="day", since=since, until=until)
    report["account_totals_30d"] = try_metrics(
        f"{uid}/insights",
        ["reach,views,accounts_engaged,total_interactions,likes,comments,shares,saves,profile_links_taps,follows_and_unfollows",
         "reach,views,accounts_engaged,total_interactions,likes,comments,shares,saves",
         "reach,accounts_engaged,total_interactions"],
        period="day", metric_type="total_value", since=since, until=until)
    # 최근 30일 조회수·도달을 팔로워/비팔로워, 게시물 종류로 나눔 (게시물이 팔로워 밖으로 나가는지 확인)
    PAIRS = (("views", "follow_type"), ("reach", "follow_type"), ("views", "media_product_type"),
             ("reach", "media_product_type"), ("total_interactions", "media_product_type"),
             ("views", "media_product_type,follow_type"), ("follows_and_unfollows", "follow_type"))
    report["split_30d"] = {f"{m}|{bd}": split(uid, m, bd, since, until) for m, bd in PAIRS}
    # 최근 7일과 그 전 7일을 같은 기준으로 (KST 자정 기준, 오늘은 빼고 어제까지)
    kst = timezone(timedelta(hours=9))
    today = now.astimezone(kst).replace(hour=0, minute=0, second=0, microsecond=0)
    report["split_windows"] = {}
    for name, d0, d1 in (("최근 7일", today - timedelta(days=7), today),
                         ("그 전 7일", today - timedelta(days=14), today - timedelta(days=7))):
        w0, w1 = int(d0.timestamp()), int(d1.timestamp())
        report["split_windows"][name] = {f"{m}|{bd}": split(uid, m, bd, w0, w1) for m, bd in PAIRS}
        report["split_windows"][name].update(days=7, since=d0.date().isoformat(), until=(d1 - timedelta(days=1)).date().isoformat())
    # 목표 지표: 게시물 종류별 월 조회수 (이번 달 1일~어제, 지난달 전체). API 한도 때문에 15일씩 끊어서 더함
    month0 = today.replace(day=1)
    prev0 = (month0 - timedelta(days=1)).replace(day=1)
    report["views_month"] = {}
    for name, d0, d1 in (("이번 달", month0, today), ("지난달", prev0, month0)):
        total: dict = {}
        cur = d0
        while cur < d1:
            nxt = min(cur + timedelta(days=15), d1)
            part = split(uid, "views", "media_product_type", int(cur.timestamp()), int(nxt.timestamp()))
            for k, v in part.items():
                total[k] = v if k == "error" else total.get(k, 0) + v
            cur = nxt
        report["views_month"][name] = dict(total, since=d0.date().isoformat(), until=(d1 - timedelta(days=1)).date().isoformat(),
                                           days=(d1 - d0).days)
    # 하루 단위 조회수 (최근 14일): 게시물 종류별, 팔로워 여부별
    report["views_daily"] = []
    for i in range(14, 0, -1):
        d0 = today - timedelta(days=i)
        w0, w1 = int(d0.timestamp()), int((d0 + timedelta(days=1)).timestamp())
        report["views_daily"].append({"date": d0.date().isoformat(),
                                      "type": split(uid, "views", "media_product_type", w0, w1),
                                      "follow": split(uid, "views", "follow_type", w0, w1)})
    # 팔로워가 접속해 있는 시간대 (게시 시각 판단용). 시간 키의 기준 시간대는 응답 그대로 저장
    try:
        o0, o1 = int((now - timedelta(days=8)).timestamp()), int((now - timedelta(days=1)).timestamp())
        body = get(f"{uid}/insights", metric="online_followers", period="lifetime", since=o0, until=o1)
        report["online_followers"] = body.get("data", [{}])[0].get("values", [])
    except Exception as e:
        report["online_followers"] = {"error": str(e)[:200]}
    report["audience"] = {}
    for bd in ("age", "gender", "city"):
        report["audience"][bd] = get_breakdown(uid, bd)

    # 게시물 전체
    media, url = [], f"{uid}/media"
    params = dict(fields="id,caption,media_type,media_product_type,timestamp,like_count,comments_count,permalink",
                  limit=100)
    cap = 60 if Path(__file__).with_name("QUICK").exists() else 1000
    while url and len(media) < cap:
        body = get(url, **params) if not url.startswith("http") else requests.get(url, timeout=60).json()
        media.extend(body.get("data", []))
        url = body.get("paging", {}).get("next")
        params = {}
    media = media[:cap]
    for m in media:
        reel = m.get("media_product_type") == "REELS"
        sets = (["reach,views,likes,comments,shares,saved,total_interactions,ig_reels_avg_watch_time,ig_reels_video_view_total_time",
                 "reach,views,likes,comments,shares,saved,total_interactions",
                 "reach,likes,comments,shares,saved"] if reel else
                ["reach,views,likes,comments,shares,saved,total_interactions,profile_visits,follows",
                 "reach,views,likes,comments,shares,saved,total_interactions",
                 "reach,likes,comments,shares,saved"])
        m["insights"] = try_metrics(f"{m['id']}/insights", sets)
        m["caption"] = (m.get("caption") or "")[:300]
    report["media"] = media
    report["errors"] = ERRORS[:50]
    out_path.write_text(json.dumps(report, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"게시물 {len(media)}개, 오류 {len(ERRORS)}건")


def get_breakdown(uid: str, bd: str) -> dict:
    try:
        body = get(f"{uid}/insights", metric="follower_demographics", period="lifetime",
                   metric_type="total_value", breakdown=bd)
        res = body["data"][0]["total_value"]["breakdowns"][0]["results"]
        return {"/".join(r["dimension_values"]): r["value"] for r in res}
    except Exception as e:
        ERRORS.append(str(e)[:300])
        return {}


def diagnose(out_path: Path, err: Exception) -> None:
    """수집이 실패하면 원인 파악용 정보만 남김 (토큰 값은 남기지 않음)."""
    d: dict = {"collected_at": datetime.now(timezone.utc).isoformat(), "fatal": str(err)[:500],
               "token_prefix": TOKEN[:4], "token_len": len(TOKEN), "has_ig_user_id": bool(os.getenv("IG_USER_ID")),
               "base": _base()}
    for name, path, params in [("me", "me", {"fields": "id,name"}),
                               ("permissions", "me/permissions", {}),
                               ("accounts", "me/accounts", {"fields": "name,instagram_business_account{id,username}"})]:
        try:
            d[name] = get(path, **params)
        except Exception as e:
            d[name] = {"error": str(e)[:300]}
    uid = os.getenv("IG_USER_ID") or "17841433482825315"  # @unse_official
    for name, path, params in [("ig_account", uid, {"fields": "username,followers_count"}),
                               ("ig_media", f"{uid}/media", {"fields": "id,timestamp", "limit": 2}),
                               ("ig_insights", f"{uid}/insights", {"metric": "reach", "period": "day"})]:
        try:
            d[name] = get(path, **params)
        except Exception as e:
            d[name] = {"error": str(e)[:300]}
    for host in ("graph.instagram.com",):
        try:
            r = requests.get(f"https://{host}/me", params={"fields": "id,username", "access_token": TOKEN}, timeout=30)
            d[host] = r.json()
        except Exception as e:
            d[host] = {"error": str(e)[:200]}
    out_path.write_text(json.dumps(d, ensure_ascii=False, indent=1), encoding="utf-8")
    print("수집 실패 – 진단 정보 저장")


if __name__ == "__main__":
    try:
        main()
    except Exception as e:
        diagnose(Path(sys.argv[1]), e)
