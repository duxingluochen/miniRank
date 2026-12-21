# pipeline/render.py
from __future__ import annotations
import json
import sqlite3
from datetime import date
from jinja2 import Template

TEMPLATE = """
<!doctype html>
<html lang="zh">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>场景看板 · {{ day }}</title>
<style>
  body { font-family: -apple-system, "Segoe UI", sans-serif; max-width: 1100px;
         margin: 2rem auto; padding: 0 1rem; color: #1f2937; }
  h1 { font-size: 1.4rem; border-bottom: 1px solid #e5e7eb; padding-bottom: .6rem; }
  .source { margin-top: 2rem; }
  .source > h2 { font-size: 1.05rem; color: #6b7280; text-transform: uppercase;
                 letter-spacing: .05em; }
  .cat { margin: 1rem 0 0 1rem; }
  .cat > h3 { font-size: .92rem; color: #374151; margin: .6rem 0 .3rem; }
  .card { border: 1px solid #e5e7eb; border-radius: 8px; padding: .9rem 1rem;
          margin: .5rem 0; }
  .title { font-weight: 600; }
  .meta { font-size: .82rem; color: #6b7280; margin-top: .2rem; }
  .tags { margin-top: .35rem; }
  .tag { display: inline-block; background: #eef2ff; color: #3730a3;
         font-size: .72rem; padding: 1px 6px; border-radius: 4px;
         margin-right: .3rem; }
  .scene { margin-top: .5rem; font-size: .9rem; }
  .scene span { display: inline-block; margin-right: 1rem; }
  .low { opacity: .55; }
  .badge { background: #fef3c7; color: #92400e; font-size: .75rem;
           padding: 1px 6px; border-radius: 4px; margin-left: .4rem; }
</style>
</head>
<body>
<h1>场景看板 · {{ day }}</h1>
{% for source, cats in grouped.items() %}
<div class="source">
  <h2>{{ source }}（{{ cats.values()|map('length')|sum }}）</h2>
  {% for cat, rows in cats.items() %}
  <div class="cat">
    <h3>{{ cat }}（{{ rows|length }}）</h3>
    {% for r in rows %}
    <div class="card {% if r.confidence is not none and r.confidence < 0.5 %}low{% endif %}">
      <div class="title">{{ r.title or "(无标题)" }}
        {% if r.confidence is not none and r.confidence < 0.5 %}
        <span class="badge">待复核</span>
        {% endif %}
      </div>
      <div class="meta">
        {% if r.url %}<a href="{{ r.url }}">原文</a> · {% endif %}
        confidence {{ "%.2f"|format(r.confidence) if r.confidence is not none else "—" }}
      </div>
      {% if r.tags %}
      <div class="tags">
        {% for t in r.tags %}<span class="tag">{{ t }}</span>{% endfor %}
      </div>
      {% endif %}
      {% if r.target_user or r.problem_solved %}
      <div class="scene">
        <span><strong>谁在用：</strong>{{ r.target_user or "—" }}</span>
        <span><strong>解决什么：</strong>{{ r.problem_solved or "—" }}</span>
        <span><strong>变现：</strong>{{ r.monetization or "—" }}</span>
      </div>
      {% endif %}
    </div>
    {% endfor %}
  </div>
  {% endfor %}
</div>
{% endfor %}
</body>
</html>
"""


def _load_tags(raw) -> list[str]:
    if not raw:
        return []
    try:
        data = json.loads(raw)
        return data if isinstance(data, list) else []
    except (TypeError, ValueError):
        return []


def render(db_path: str, out_path: str = "index.html") -> None:
    day = date.today().isoformat()
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    rows = conn.execute(
        "SELECT * FROM items WHERE date(fetched_at) = ? "
        "ORDER BY source, confidence DESC",
        (day,),
    ).fetchall()
    conn.close()

    # 二级分组：source → 主导分类 → rows
    grouped: dict[str, dict[str, list[dict]]] = {}
    for r in rows:
        tags = _load_tags(r["categories"])
        primary = tags[0] if tags else "未分类"
        row_dict = dict(r)
        row_dict["tags"] = tags[1:]       # 次级标签展示为徽章
        row_dict["primary_cat"] = primary
        grouped.setdefault(r["source"], {}).setdefault(primary, []).append(row_dict)

    # 分类内按 confidence 排序，分类按条目数降序
    for source, cats in grouped.items():
        for cat in cats:
            cats[cat].sort(key=lambda x: x["confidence"] or 0, reverse=True)
        grouped[source] = dict(
            sorted(cats.items(), key=lambda kv: len(kv[1]), reverse=True)
        )

    html = Template(TEMPLATE).render(day=day, grouped=grouped)
    with open(out_path, "w", encoding="utf-8") as f:
        f.write(html)