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
    report["split_30d"] = {}
    for metric, bd in (("views", "follow_type"), ("reach", "follow_type"), ("views", "media_product_type"),
                       ("reach", "media_product_type"), ("total_interactions", "media_product_type")):
        try:
            body = get(f"{uid}/insights", metric=metric, period="day", metric_type="total_value",
                       breakdown=bd, since=since, until=until)
            res = body["data"][0]["total_value"]["breakdowns"][0]["results"]
            report["split_30d"][f"{metric}|{bd}"] = {"/".join(r["dimension_values"]): r["value"] for r in res}
        except Exception as e:
            report["split_30d"][f"{metric}|{bd}"] = {"error": str(e)[:200]}
    # 광고 계정 월별 집행 (2024~25년 조회수가 광고·홍보하기 덕이었는지 확인). 토큰에 광고 계정이 없으면 빈 목록
    report["ads"] = []
    try:
        for acc in get("me/adaccounts", fields="account_id,name,amount_spent,currency", limit=50).get("data", []):
            item = dict(acc, monthly=[])
            for y in (2024, 2025, 2026):
                try:
                    body = get(f"{acc['id']}/insights", fields="spend,impressions,reach", time_increment="monthly",
                               time_range=json.dumps({"since": f"{y}-01-01", "until": f"{y}-12-31"}), limit=50)
                    item["monthly"] += [{k: d.get(k) for k in ("date_start", "spend", "impressions", "reach")}
                                        for d in body.get("data", [])]
                except Exception as e:
                    item["monthly"].append({"error": f"{y}: {str(e)[:160]}"})
            report["ads"].append(item)
    except Exception as e:
        report["ads"] = [{"error": str(e)[:200]}]
    report["audience"] = {}
    for bd in ("age", "gender", "city"):
        report["audience"][bd] = get_breakdown(uid, bd)

    # 게시물 전체
    media, url = [], f"{uid}/media"
    params = dict(fields="id,caption,media_type,media_product_type,timestamp,like_count,comments_count,permalink",
                  limit=100)
    while url and len(media) < 1000:
        body = get(url, **params) if not url.startswith("http") else requests.get(url, timeout=60).json()
        media.extend(body.get("data", []))
        url = body.get("paging", {}).get("next")
        params = {}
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
