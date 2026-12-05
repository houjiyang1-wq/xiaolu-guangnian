import math
import re
import unicodedata


_CJK_RANGES = (
    (0x3400, 0x4DBF),
    (0x4E00, 0x9FFF),
    (0xF900, 0xFAFF),
    (0x3040, 0x30FF),
    (0xAC00, 0xD7AF),
)

_QUERY_STOP_TOKENS = {
    "请问",
    "什么",
    "哪里",
    "哪儿",
    "哪天",
    "怎么",
    "如何",
    "是否",
    "告诉",
    "一下",
    "帮我",
    "我的",
    "我们",
    "这个",
    "那个",
}


def normalize_text(value: str) -> str:
    return unicodedata.normalize("NFKC", value).casefold()


def _is_cjk(character: str) -> bool:
    codepoint = ord(character)
    return any(start <= codepoint <= end for start, end in _CJK_RANGES)


def _is_word_character(character: str) -> bool:
    return character.isalnum() or character in {"_", "-"}


def _walk_runs(value: str):
    """Yield alternating CJK and non-CJK runs."""
    current_kind = None
    current = []
    for character in normalize_text(value):
        if _is_cjk(character):
            kind = "cjk"
        elif _is_word_character(character):
            kind = "word"
        else:
            if current:
                yield current_kind, "".join(current)
                current = []
                current_kind = None
            continue

        if current and kind != current_kind:
            yield current_kind, "".join(current)
            current = []
        current_kind = kind
        current.append(character)

    if current:
        yield current_kind, "".join(current)


def index_tokens(value: str) -> list[str]:
    """Create searchable tokens, including CJK unigrams and bigrams."""
    tokens: list[str] = []
    for kind, run in _walk_runs(value):
        if kind == "word":
            tokens.append(run)
            continue

        characters = list(run)
        tokens.extend(characters)
        tokens.extend(
            characters[index] + characters[index + 1]
            for index in range(len(characters) - 1)
        )
    return tokens


def query_tokens(value: str) -> list[str]:
    """Create query terms without flooding FTS with every CJK unigram."""
    tokens: list[str] = []
    for kind, run in _walk_runs(value):
        if kind == "word":
            tokens.append(run)
            continue

        characters = list(run)
        if len(characters) == 1:
            tokens.append(characters[0])
        else:
            tokens.extend(
                characters[index] + characters[index + 1]
                for index in range(len(characters) - 1)
            )
    return [
        token
        for token in dict.fromkeys(tokens)
        if token not in _QUERY_STOP_TOKENS
    ]


def build_search_text(*parts: str) -> str:
    tokens: list[str] = []
    for part in parts:
        if part:
            tokens.extend(index_tokens(part))
    return " ".join(dict.fromkeys(tokens))


def build_fts_query(value: str) -> str:
    tokens = query_tokens(value)[:32]
    if not tokens:
        return ""
    return " OR ".join(f'"{token.replace(chr(34), chr(34) * 2)}"' for token in tokens)


def excerpt(value: str, query: str, max_chars: int) -> str:
    compact = re.sub(r"\s+", " ", value).strip()
    if len(compact) <= max_chars:
        return compact

    lowered = normalize_text(compact)
    positions = [
        lowered.find(token)
        for token in query_tokens(query)[:8]
        if token and lowered.find(token) >= 0
    ]
    center = min(positions) if positions else 0
    start = max(0, center - max_chars // 3)
    end = min(len(compact), start + max_chars)
    prefix = "…" if start else ""
    suffix = "…" if end < len(compact) else ""
    return f"{prefix}{compact[start:end]}{suffix}"


def recency_score(occurred_at: str, now) -> float:
    from datetime import datetime, timezone

    parsed = datetime.fromisoformat(occurred_at.replace("Z", "+00:00"))
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=timezone.utc)
    age_days = max(0.0, (now - parsed.astimezone(timezone.utc)).total_seconds() / 86400)
    return math.exp(-age_days / 365.0)
