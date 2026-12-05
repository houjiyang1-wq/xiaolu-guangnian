import json
import math
import re
import sqlite3
import uuid
from contextlib import contextmanager
from datetime import date, datetime, timezone
from pathlib import Path
from typing import Any

from .errors import NotFoundError, ValidationError
from .models import Memory
from .text import build_fts_query, build_search_text, query_tokens, recency_score


SCHEMA = """
CREATE TABLE IF NOT EXISTS memories (
    rowid INTEGER PRIMARY KEY AUTOINCREMENT,
    id TEXT NOT NULL UNIQUE,
    occurred_at TEXT NOT NULL,
    created_at TEXT NOT NULL,
    source TEXT NOT NULL,
    title TEXT NOT NULL,
    transcript TEXT NOT NULL,
    summary TEXT NOT NULL,
    search_text TEXT NOT NULL,
    people_json TEXT NOT NULL,
    places_json TEXT NOT NULL,
    tags_json TEXT NOT NULL,
    importance REAL NOT NULL CHECK (importance >= 0 AND importance <= 1),
    visibility TEXT NOT NULL CHECK (visibility IN ('private', 'family', 'public')),
    client_event_id TEXT
);

CREATE UNIQUE INDEX IF NOT EXISTS memories_client_event_id
    ON memories(client_event_id)
    WHERE client_event_id IS NOT NULL;

CREATE VIRTUAL TABLE IF NOT EXISTS memories_fts USING fts5(
    memory_id UNINDEXED,
    search_text,
    tokenize = 'unicode61 remove_diacritics 2'
);

CREATE TRIGGER IF NOT EXISTS memories_after_insert
AFTER INSERT ON memories
BEGIN
    INSERT INTO memories_fts(memory_id, search_text)
    VALUES (new.id, new.search_text);
END;

CREATE TRIGGER IF NOT EXISTS memories_after_update
AFTER UPDATE ON memories
BEGIN
    DELETE FROM memories_fts WHERE memory_id = old.id;
    INSERT INTO memories_fts(memory_id, search_text)
    VALUES (new.id, new.search_text);
END;

CREATE TRIGGER IF NOT EXISTS memories_after_delete
AFTER DELETE ON memories
BEGIN
    DELETE FROM memories_fts WHERE memory_id = old.id;
END;
"""

_VISIBILITY_FOR_AUDIENCE = {
    "owner": ("private", "family", "public"),
    "family": ("family", "public"),
    "public": ("public",),
}

_ISO_TIME = re.compile(
    r"(?<=\d[T ])(\d{1,2}):(\d{1,2})(?::(\d{1,2})(\.\d+)?)?"
)


class MemoirStore:
    def __init__(self, database_path: str | Path):
        self.database_path = Path(database_path)

    def initialize(self) -> None:
        self.database_path.parent.mkdir(parents=True, exist_ok=True)
        with self._connect() as connection:
            connection.executescript(SCHEMA)

    @contextmanager
    def _connect(self):
        connection = sqlite3.connect(self.database_path)
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA foreign_keys = ON")
        try:
            yield connection
            connection.commit()
        except Exception:
            connection.rollback()
            raise
        finally:
            connection.close()

    def add_memory(self, payload: dict[str, Any]) -> tuple[Memory, bool]:
        if not isinstance(payload, dict):
            raise ValidationError("请求体必须是 JSON 对象")

        transcript = _required_text(payload, "transcript")
        title = _optional_text(payload, "title") or _derive_title(transcript)
        summary = _optional_text(payload, "summary") or _derive_summary(transcript)
        occurred_at = _normalize_timestamp(payload.get("occurred_at"), "occurred_at")
        source = _optional_text(payload, "source") or "device"
        people = _string_list(payload.get("people"), "people")
        places = _string_list(payload.get("places"), "places")
        tags = _string_list(payload.get("tags"), "tags")
        importance = _importance(payload.get("importance", 0.5))
        visibility = _visibility(payload.get("visibility", "private"))
        client_event_id = _optional_text(payload, "client_event_id")
        memory_id = str(uuid.uuid4())
        created_at = datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")
        search_text = build_search_text(
            title,
            summary,
            transcript,
            " ".join(people),
            " ".join(places),
            " ".join(tags),
        )

        with self._connect() as connection:
            if client_event_id:
                existing = connection.execute(
                    "SELECT * FROM memories WHERE client_event_id = ?",
                    (client_event_id,),
                ).fetchone()
                if existing:
                    return _row_to_memory(existing), True

            try:
                connection.execute(
                    """
                    INSERT INTO memories (
                        id, occurred_at, created_at, source, title, transcript,
                        summary, search_text, people_json, places_json, tags_json,
                        importance, visibility, client_event_id
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        memory_id,
                        occurred_at,
                        created_at,
                        source,
                        title,
                        transcript,
                        summary,
                        search_text,
                        json.dumps(people, ensure_ascii=False),
                        json.dumps(places, ensure_ascii=False),
                        json.dumps(tags, ensure_ascii=False),
                        importance,
                        visibility,
                        client_event_id,
                    ),
                )
            except sqlite3.IntegrityError:
                if client_event_id:
                    existing = connection.execute(
                        "SELECT * FROM memories WHERE client_event_id = ?",
                        (client_event_id,),
                    ).fetchone()
                    if existing:
                        return _row_to_memory(existing), True
                raise

        return self.get_memory(memory_id), False

    def get_memory(self, memory_id: str) -> Memory:
        with self._connect() as connection:
            row = connection.execute(
                "SELECT * FROM memories WHERE id = ?",
                (memory_id,),
            ).fetchone()
        if row is None:
            raise NotFoundError("memory not found")
        return _row_to_memory(row)

    def list_memories(self, limit: int = 50) -> list[Memory]:
        limit = _positive_limit(limit)
        with self._connect() as connection:
            rows = connection.execute(
                """
                SELECT * FROM memories
                ORDER BY occurred_at DESC, created_at DESC
                LIMIT ?
                """,
                (limit,),
            ).fetchall()
        return [_row_to_memory(row) for row in rows]

    def delete_memory(self, memory_id: str) -> None:
        with self._connect() as connection:
            cursor = connection.execute(
                "DELETE FROM memories WHERE id = ?",
                (memory_id,),
            )
        if cursor.rowcount == 0:
            raise NotFoundError("memory not found")

    def search(
        self,
        query: str,
        limit: int = 8,
        audience: str = "owner",
        date_from: str | None = None,
        date_to: str | None = None,
        people: list[str] | None = None,
        tags: list[str] | None = None,
    ) -> list[Memory]:
        if not isinstance(query, str) or not query.strip():
            raise ValidationError("query 不能为空")
        if audience not in _VISIBILITY_FOR_AUDIENCE:
            raise ValidationError("audience 必须是 owner、family 或 public")

        limit = _positive_limit(limit)
        match_query = build_fts_query(query)
        if not match_query:
            return []
        query_terms = query_tokens(query)

        conditions = ["memories_fts MATCH ?"]
        parameters: list[Any] = [match_query]
        visibility_values = _VISIBILITY_FOR_AUDIENCE[audience]
        placeholders = ", ".join("?" for _ in visibility_values)
        conditions.append(f"m.visibility IN ({placeholders})")
        parameters.extend(visibility_values)

        if date_from:
            conditions.append("julianday(m.occurred_at) >= julianday(?)")
            parameters.append(_normalize_timestamp(date_from, "date_from"))
        if date_to:
            conditions.append("julianday(m.occurred_at) <= julianday(?)")
            parameters.append(_normalize_timestamp(date_to, "date_to"))
        for person in _string_list(people, "people"):
            conditions.append(
                "EXISTS (SELECT 1 FROM json_each(m.people_json) AS person "
                "WHERE lower(person.value) = lower(?))"
            )
            parameters.append(person)
        for tag in _string_list(tags, "tags"):
            conditions.append(
                "EXISTS (SELECT 1 FROM json_each(m.tags_json) AS tag "
                "WHERE lower(tag.value) = lower(?))"
            )
            parameters.append(tag)

        fetch_limit = min(max(limit * 5, 20), 200)
        parameters.append(fetch_limit)
        sql = f"""
            SELECT m.*, -bm25(memories_fts) AS lexical_score
            FROM memories AS m
            JOIN memories_fts ON memories_fts.memory_id = m.id
            WHERE {' AND '.join(conditions)}
            ORDER BY lexical_score DESC
            LIMIT ?
        """
        with self._connect() as connection:
            rows = connection.execute(sql, parameters).fetchall()

        now = datetime.now(timezone.utc)
        ranked = []
        required_coverage = (
            max(2, math.ceil(len(query_terms) * 0.28))
            if len(query_terms) >= 2
            else 1
        )
        for row in rows:
            search_tokens = set(row["search_text"].split())
            coverage = sum(1 for term in query_terms if term in search_tokens)
            if coverage < required_coverage:
                continue
            lexical_score = float(row["lexical_score"] or 0)
            freshness = recency_score(row["occurred_at"], now)
            final_score = lexical_score + 0.35 * row["importance"] + 0.15 * freshness
            ranked.append((final_score, row))
        ranked.sort(key=lambda item: (item[0], item[1]["occurred_at"]), reverse=True)
        return [_row_to_memory(row) for _, row in ranked[:limit]]


def _row_to_memory(row: sqlite3.Row) -> Memory:
    return Memory(
        id=row["id"],
        occurred_at=row["occurred_at"],
        created_at=row["created_at"],
        source=row["source"],
        title=row["title"],
        transcript=row["transcript"],
        summary=row["summary"],
        people=json.loads(row["people_json"]),
        places=json.loads(row["places_json"]),
        tags=json.loads(row["tags_json"]),
        importance=float(row["importance"]),
        visibility=row["visibility"],
        client_event_id=row["client_event_id"],
    )


def _required_text(payload: dict[str, Any], field: str) -> str:
    value = payload.get(field)
    if not isinstance(value, str) or not value.strip():
        raise ValidationError(f"{field} 必须是非空字符串")
    return value.strip()


def _optional_text(payload: dict[str, Any], field: str) -> str | None:
    value = payload.get(field)
    if value is None:
        return None
    if not isinstance(value, str):
        raise ValidationError(f"{field} 必须是字符串")
    cleaned = value.strip()
    return cleaned or None


def _string_list(value: Any, field: str) -> list[str]:
    if value is None:
        return []
    if not isinstance(value, list) or not all(isinstance(item, str) for item in value):
        raise ValidationError(f"{field} 必须是字符串数组")
    cleaned = [item.strip() for item in value if item.strip()]
    return list(dict.fromkeys(cleaned))


def _importance(value: Any) -> float:
    if isinstance(value, bool):
        raise ValidationError("importance 必须是 0 到 1 之间的数字")
    try:
        number = float(value)
    except (TypeError, ValueError) as error:
        raise ValidationError("importance 必须是 0 到 1 之间的数字") from error
    if not math.isfinite(number) or not 0 <= number <= 1:
        raise ValidationError("importance 必须是 0 到 1 之间的数字")
    return number


def _visibility(value: Any) -> str:
    if value not in _VISIBILITY_FOR_AUDIENCE["owner"]:
        raise ValidationError("visibility 必须是 private、family 或 public")
    return value


def _positive_limit(value: Any) -> int:
    if isinstance(value, bool):
        raise ValidationError("limit 必须是 1 到 100 的整数")
    try:
        number = int(value)
    except (TypeError, ValueError) as error:
        raise ValidationError("limit 必须是 1 到 100 的整数") from error
    if not 1 <= number <= 100:
        raise ValidationError("limit 必须是 1 到 100 的整数")
    return number


def _normalize_timestamp(value: Any, field: str) -> str:
    if isinstance(value, date) and not isinstance(value, datetime):
        parsed = datetime(value.year, value.month, value.day, tzinfo=timezone.utc)
    elif isinstance(value, str) and value.strip():
        raw = _pad_iso_time(value.strip())
        try:
            parsed = datetime.fromisoformat(raw.replace("Z", "+00:00"))
        except ValueError as error:
            raise ValidationError(f"{field} 必须是 ISO 8601 日期或时间") from error
        if parsed.tzinfo is None:
            parsed = parsed.replace(tzinfo=timezone.utc)
    else:
        parsed = datetime.now(timezone.utc)

    return parsed.astimezone(timezone.utc).isoformat().replace("+00:00", "Z")


def _pad_iso_time(value: str) -> str:
    def pad(match: re.Match[str]) -> str:
        hour, minute, second, fraction = match.groups()
        normalized = f"{int(hour):02d}:{int(minute):02d}"
        if second is not None:
            normalized += f":{int(second):02d}{fraction or ''}"
        return normalized

    return _ISO_TIME.sub(pad, value)


def _derive_title(transcript: str) -> str:
    first_line = transcript.splitlines()[0].strip()
    return first_line[:32] or "未命名回忆"


def _derive_summary(transcript: str) -> str:
    compact = " ".join(transcript.split())
    if len(compact) <= 120:
        return compact
    return compact[:117] + "..."
