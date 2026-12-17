# pipeline/models.py
from __future__ import annotations
from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
from pydantic import BaseModel, Field


class Monetization(str, Enum):
    subscription = "subscription"
    one_time = "one_time"
    ads = "ads"
    commission = "commission"
    freemium = "freemium"
    unknown = "unknown"


class Scene(BaseModel):
    """LLM 结构化抽取的输出模型。"""
    target_user: str = Field(
        description="具体角色，如'独立开发者'、'远程团队 PM'。禁止写'所有人'或'用户'"
    )
    problem_solved: str = Field(
        description="解决什么问题，一句话，不超过 30 字"
    )
    monetization: Monetization = Field(
        description="变现方式。无法从原文判断时填 unknown"
    )
    confidence: float = Field(
        ge=0.0, le=1.0,
        description="你对本次抽取整体准确度的置信度"
    )


@dataclass
class RawItem:
    """三个 fetcher 的统一输出接口。"""
    source: str          # "producthunt" | "appstore" | "sspai"
    source_id: str       # PH slug / App Store trackId / 少数派文章 id
    title: str
    raw_text: str        # 用于 LLM 抽取的原始文本
    url: str = ""
    extra: dict = field(default_factory=dict)


CREATE_TABLE_SQL = """
CREATE TABLE IF NOT EXISTS items (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    source TEXT NOT NULL,
    source_id TEXT NOT NULL,
    title TEXT,
    raw_text TEXT,
    url TEXT,
    target_user TEXT,
    problem_solved TEXT,
    monetization TEXT,
    confidence REAL,
    fetched_at TEXT NOT NULL DEFAULT (datetime('now')),
    UNIQUE(source, source_id)
);
"""