# pipeline/render.py
from __future__ import annotations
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
  .source h2 { font-size: 1.05rem; color: #6b7280; text-transform: uppercase;
               letter-spacing: .05em; }
  .card { border: 1px solid #e5e7eb; border-radius: 8px; padding: .9rem 1rem;
          margin: .6rem 0; }
  .title { font-weight: 600; }
  .meta { font-size: .82rem; color: #6b7280; margin-top: .2rem; }
  .scene { margin-top: .5rem; font-size: .9rem; }
  .scene span { display: inline-block; margin-right: 1rem; }
  .low { opacity: .55; }
  .badge { background: #fef3c7; color: #92400e; font-size: .75rem;
           padding: 1px 6px; border-radius: 4px; margin-left: .4rem; }
</style>
</head>
<body>
<h1>场景看板 · {{ day }}</h1>
{% for source, rows in grouped.items() %}
<div class="source">
  <h2>{{ source }}（{{ rows|length }}）</h2>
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
</body>
</html>
"""


def render(db_path: str, out_path: str = "index.html") -> None:
    day = date.today().isoformat()
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    rows = conn.execute(
        "SELECT * FROM items WHERE date(fetched_at) = ? ORDER BY source, confidence DESC",
        (day,),
    ).fetchall()
    conn.close()

    grouped: dict[str, list[sqlite3.Row]] = {}
    for r in rows:
        grouped.setdefault(r["source"], []).append(r)

    html = Template(TEMPLATE).render(day=day, grouped=grouped)
    with open(out_path, "w", encoding="utf-8") as f:
        f.write(html)