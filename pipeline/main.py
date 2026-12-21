# pipeline/main.py
from __future__ import annotations
import logging
import sqlite3
import json
from pipeline.fetchers import appstore as appstore_fetcher
from pipeline.models import CREATE_TABLE_SQL, RawItem
from pipeline.fetchers import producthunt, appstore, sspai
from pipeline import extractor, render

items = appstore_fetcher.fetch(countries=("us","cn"))
logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
log = logging.getLogger(__name__)

DB_PATH = "data.sqlite"


def _init_db() -> None:
    with sqlite3.connect(DB_PATH) as conn:
        conn.execute(CREATE_TABLE_SQL)


def _insert(conn: sqlite3.Connection, item: RawItem, scene) -> None:
    conn.execute(
        """
        INSERT OR IGNORE INTO items
          (source, source_id, title, raw_text, url, categories,
           target_user, problem_solved, monetization, confidence)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            item.source, item.source_id, item.title, item.raw_text, item.url,
            json.dumps(item.categories, ensure_ascii=False),
            scene.target_user if scene else None,
            scene.problem_solved if scene else None,
            scene.monetization.value if scene else None,
            scene.confidence if scene else 0.0,
        ),
    )

def _process(conn: sqlite3.Connection, item: RawItem) -> bool:
    """返回 True 表示实际写入了新行。"""
    # 先查重，命中则跳过 LLM 调用
    exists = conn.execute(
        "SELECT 1 FROM items WHERE source = ? AND source_id = ?",
        (item.source, item.source_id),
    ).fetchone()
    if exists:
        return False

    scene = extractor.extract(item.raw_text)
    _insert(conn, item, scene)
    return True


def main() -> None:
    _init_db()
    with sqlite3.connect(DB_PATH) as conn:
        inserted = 0
        skipped = 0
        for name, fetcher in [
            ("producthunt", producthunt.fetch),
            ("appstore", appstore.fetch),
            ("sspai", sspai.fetch),
        ]:
            try:
                items = fetcher()
                log.info("%s fetched %d items", name, len(items))
            except Exception as exc:
                log.exception("%s fetch failed: %s", name, exc)
                continue

            for item in items:
                if _process(conn, item):
                    inserted += 1
                else:
                    skipped += 1
        conn.commit()
        log.info("inserted=%d skipped(duplicate)=%d", inserted, skipped)

    render.render(DB_PATH)


if __name__ == "__main__":
    main()