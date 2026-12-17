# pipeline/fetchers/sspai.py
from __future__ import annotations
import httpx
from pipeline.models import RawItem

BASE = "https://sspai.com/api/v1/bullet/search/page/get"
PAGE_SIZE = 20
MAX_PAGES = 3  # 每天 60 条左右，足够覆盖


def fetch() -> list[RawItem]:
    items: list[RawItem] = []
    seen: set[str] = set()

    for page in range(MAX_PAGES):
        resp = httpx.get(
            BASE,
            params={
                "type": 0,
                "limit": PAGE_SIZE,
                "offset": page * PAGE_SIZE,
                "created_at": 0,
            },
            timeout=30,
        )
        resp.raise_for_status()
        data = resp.json()
        rows = data.get("data", []) or data.get("result", [])
        if not rows:
            break

        for row in rows:
            article_id = str(row.get("id", ""))
            if not article_id or article_id in seen:
                continue
            seen.add(article_id)

            title = row.get("title", "")
            summary = row.get("summary", "") or row.get("excerpt", "")
            body = row.get("content", "") or row.get("body", "")
            raw_text = "\n".join(x for x in [title, summary, body] if x)
            if not raw_text.strip():
                continue

            items.append(
                RawItem(
                    source="sspai",
                    source_id=article_id,
                    title=title,
                    raw_text=raw_text,
                    url=f"https://sspai.com/post/{article_id}",
                )
            )
    return items