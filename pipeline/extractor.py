# pipeline/extractor.py
from __future__ import annotations
import logging
from openai import OpenAI
from pipeline.models import Scene

logger = logging.getLogger(__name__)
client = OpenAI()  # 读取 OPENAI_API_KEY

SYSTEM_PROMPT = """你是一个产品分析师。从下面的产品描述或文章摘要中抽取场景三元组。
target_user 必须具体到角色（如"独立开发者"、"跨境电商运营"），禁止写"所有人"或"用户"。
problem_solved 用一句话概括，不超过 30 字。
monetization 只能从枚举中选择；无法判断时填 unknown，不要猜测。
confidence 表示你对本次抽取准确度的整体判断。"""


def extract(raw_text: str) -> Scene | None:
    try:
        completion = client.chat.completions.parse(
            model="gpt-4o-mini",
            messages=[
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": raw_text[:3000]},
            ],
            response_format=Scene,
        )
        scene = completion.choices[0].message.parsed
        if scene.confidence < 0.3:
            logger.warning("low confidence %.2f: %s", scene.confidence, raw_text[:80])
        return scene
    except Exception as exc:
        logger.exception("extract failed: %s", exc)
        return None