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


def fetch() -> list[RawItem]:
    ids = _top_ids()
    if not ids:
        return []
    apps = _lookup(ids)

    items: list[RawItem] = []
    for app in apps:
        desc = app.get("description", "")
        if not desc:
            continue  # 没有描述的条目不进入 LLM，避免浪费调用
        items.append(
            RawItem(
                source="appstore",
                source_id=str(app["trackId"]),
                title=app.get("trackName", ""),
                raw_text=desc,
                url=app.get("trackViewUrl", ""),
            )
        )
    return items