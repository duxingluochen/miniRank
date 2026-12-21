# pipeline/fetchers/appstore.py
from __future__ import annotations
import httpx
from pipeline.models import RawItem

RSS_URL = "https://itunes.apple.com/us/rss/topfreeapplications/limit=100/json"
LOOKUP_URL = "https://itunes.apple.com/lookup"
BATCH = 50  # Apple 对单次 lookup 的 id 数量没有硬限制，但分批次更稳


def _top_ids() -> list[str]:
    resp = httpx.get(RSS_URL, timeout=30)
    resp.raise_for_status()
    entries = resp.json().get("feed", {}).get("entry", [])
    ids = []
    for e in entries:
        im_id = e.get("id", {}).get("attributes", {}).get("im:id")
        if im_id:
            ids.append(im_id)
    return ids


def _lookup(ids: list[str]) -> list[dict]:
    results: list[dict] = []
    for i in range(0, len(ids), BATCH):
        chunk = ids[i : i + BATCH]
        resp = httpx.get(
            LOOKUP_URL,
            params={"id": ",".join(chunk), "country": "us"},
            timeout=30,
        )
        resp.raise_for_status()
        results.extend(resp.json().get("results", []))
    return results

# pipeline/fetchers/appstore.py —— 只展示与分类相关的部分，其余沿用上一轮版本

def _primary_genre(app: dict, detail: dict) -> str:
    """优先取 marketingtools 的 genres[0].name，退回 Lookup 的 primaryGenreName。"""
    genres = app.get("genres") or []
    if genres:
        first = genres[0]
        if isinstance(first, dict):
            name = first.get("name", "")
        else:                          # 旧端点风格：纯字符串
            name = str(first)
        if name:
            return name.strip()
    return (detail.get("primaryGenreName") or "").strip()


def fetch(countries: tuple[str, ...] = ("us",)) -> list[RawItem]:
    items: list[RawItem] = []
    with httpx.Client(
        headers={"User-Agent": "appstore-scene-pipeline/1.0"}
    ) as client:
        for country in countries:
            for chart in CHARTS:
                try:
                    apps = _fetch_chart(client, country, chart)
                except httpx.HTTPStatusError as exc:
                    log.error("chart %s/%s skipped: %s", country, chart, exc)
                    continue
                except Exception as exc:
                    log.exception("chart %s/%s failed: %s", country, chart, exc)
                    continue

                ids = [str(a["id"]) for a in apps if a.get("id")]
                details = _lookup_batch(client, ids, country)

                for idx, app in enumerate(apps, start=1):
                    app_id = str(app.get("id", ""))
                    if not app_id:
                        continue
                    detail = details.get(app_id, {})
                    description = detail.get("description", "")
                    if not description.strip():
                        continue

                    genre = _primary_genre(app, detail)
                    # 主导分类 = chart（top-free / top-paid），genre 作为次级标签
                    categories = [chart] + ([genre] if genre else [])

                    items.append(
                        RawItem(
                            source="appstore",
                            source_id=f"{country}:{chart}:{app_id}",
                            title=app.get("name") or detail.get("trackName", ""),
                            raw_text=description,
                            url=app.get("url") or detail.get("trackViewUrl", ""),
                            categories=categories,
                            extra={
                                "country": country,
                                "chart": chart,
                                "rank": idx,
                                "developer": app.get("artistName", ""),
                                "genre": genre,
                                "price": detail.get("price"),
                                "average_rating": detail.get("averageUserRating"),
                                "rating_count": detail.get("userRatingCount"),
                            },
                        )
                    )
    return items