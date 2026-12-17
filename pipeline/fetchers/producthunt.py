# pipeline/fetchers/producthunt.py
from __future__ import annotations
import os
import httpx
from pipeline.models import RawItem

PH_ENDPOINT = "https://api.producthunt.com/v2/api/graphql"

QUERY = """
query FeaturedPosts($first: Int!) {
  posts(first: $first, featured: true, order: VOTES) {
    edges {
      node {
        slug
        name
        tagline
        description
        url
      }
    }
  }
}
"""


def fetch(limit: int = 50) -> list[RawItem]:
    token = os.environ["PH_TOKEN"]
    headers = {
        "Authorization": f"Bearer {token}",
        "Content-Type": "application/json",
        "Accept": "application/json",
    }
    resp = httpx.post(
        PH_ENDPOINT,
        json={"query": QUERY, "variables": {"first": limit}},
        headers=headers,
        timeout=30,
    )
    resp.raise_for_status()
    posts = resp.json()["data"]["posts"]["edges"]

    items: list[RawItem] = []
    for edge in posts:
        node = edge["node"]
        raw_text = "\n".join(
            x for x in [node.get("tagline", ""), node.get("description", "")] if x
        )
        items.append(
            RawItem(
                source="producthunt",
                source_id=node["slug"],
                title=node["name"],
                raw_text=raw_text,
                url=node.get("url", ""),
            )
        )
    return items