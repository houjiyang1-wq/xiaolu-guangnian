from .errors import ValidationError
from .models import Memory
from .text import excerpt


SYSTEM_INSTRUCTIONS = """你是一个陪伴型回忆助手。
只使用下方“回忆证据”中的事实作答。
不要补写、猜测或把相似经历当成用户本人经历。
如果证据不足，直接说明“现有回忆里没有足够信息”。
每个关键事实后使用 [M1]、[M2] 这样的引用标记。
回答要温暖、具体、简短，适合硬件设备朗读。"""


def build_context(
    question: str,
    memories: list[Memory],
    max_chars: int = 6000,
) -> dict:
    if not isinstance(question, str) or not question.strip():
        raise ValidationError("question 不能为空")
    if not 240 <= max_chars <= 30000:
        raise ValidationError("max_chars 必须在 240 到 30000 之间")

    blocks: list[str] = []
    sources: list[dict] = []
    used_chars = len(SYSTEM_INSTRUCTIONS) + len(question) + 128

    for index, memory in enumerate(memories, start=1):
        block = _format_memory(index, memory, question)
        if used_chars + len(block) > max_chars:
            if not blocks:
                available = max(120, max_chars - used_chars - 32)
                block = block[:available] + "…"
            else:
                break
        blocks.append(block)
        used_chars += len(block)
        sources.append(
            {
                "citation": f"M{index}",
                "memory_id": memory.id,
                "title": memory.title,
                "occurred_at": memory.occurred_at,
            }
        )

    evidence = "\n\n".join(blocks) if blocks else "（没有检索到相关回忆）"
    prompt = (
        f"{SYSTEM_INSTRUCTIONS}\n\n"
        f"回忆证据：\n{evidence}\n\n"
        f"用户问题：{question.strip()}\n"
        "请依据证据回答。"
    )
    return {
        "prompt": prompt,
        "sources": sources,
        "used_chars": used_chars,
        "truncated": used_chars >= max_chars,
    }


def _format_memory(index: int, memory: Memory, question: str) -> str:
    details = [f"[M{index}] {memory.occurred_at} · {memory.title}"]
    if memory.people:
        details.append(f"人物：{'、'.join(memory.people)}")
    if memory.places:
        details.append(f"地点：{'、'.join(memory.places)}")
    if memory.tags:
        details.append(f"标签：{'、'.join(memory.tags)}")
    details.append(f"摘要：{memory.summary}")
    details.append(f"原文片段：{excerpt(memory.transcript, question, 900)}")
    return "\n".join(details)
