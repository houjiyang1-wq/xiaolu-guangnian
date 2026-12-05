from collections import OrderedDict
from datetime import datetime, timezone

from .models import Memory
from .text import excerpt


def build_memoir(memories: list[Memory]) -> dict:
    if not memories:
        return {
            "title": "我的时光回忆录",
            "generated_at": datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"),
            "source_count": 0,
            "chapters": [],
            "note": "还没有足够的回忆。先去和小鹿聊一段，再回来整理。",
        }

    ordered = sorted(memories, key=lambda memory: (memory.occurred_at, memory.created_at))
    by_year: OrderedDict[str, list[Memory]] = OrderedDict()
    for memory in ordered:
        year = memory.occurred_at[:4] or "未知年份"
        by_year.setdefault(year, []).append(memory)

    chapters = []
    source_index = 1
    for year, year_memories in by_year.items():
        entries = []
        for memory in year_memories:
            entries.append(
                {
                    "citation": f"M{source_index}",
                    "memory_id": memory.id,
                    "title": memory.title,
                    "occurred_at": memory.occurred_at,
                    "people": memory.people,
                    "places": memory.places,
                    "quote": excerpt(memory.transcript, "", 320),
                }
            )
            source_index += 1
        chapters.append(
            {
                "id": f"year-{year}",
                "title": f"{year} · 那些被记住的日子",
                "summary": f"收录了 {len(year_memories)} 段回忆。先把它们放在一起，看看这一年的光。",
                "entries": entries,
            }
        )

    return {
        "title": "我的时光回忆录",
        "generated_at": datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"),
        "source_count": len(memories),
        "chapters": chapters,
        "note": "这是由原始回忆整理出的阶段草稿；引用可以回到对话原文，不把推测当成事实。",
    }
