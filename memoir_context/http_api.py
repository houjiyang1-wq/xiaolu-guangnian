import json
import mimetypes
import os
import re
from dataclasses import dataclass
from http.server import BaseHTTPRequestHandler
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

from .context import build_context
from .errors import MemoirError, NotFoundError, ValidationError
from .llm import LLMError, LLMNotConfigured, answer_with_context
from .memoir import build_memoir
from .store import MemoirStore


@dataclass(frozen=True)
class ApiState:
    store: MemoirStore
    static_dir: Path | None = None


class ApiHandler(BaseHTTPRequestHandler):
    state: ApiState
    server_version = "MemoirContext/0.1"

    def do_GET(self) -> None:
        try:
            path = urlsplit(self.path).path
            if path in {"/", "/index.html"}:
                self._serve_static("index.html")
                return
            if path.startswith("/static/"):
                self._serve_static(path.removeprefix("/static/"))
                return
            if path == "/health":
                self._send_json(200, {"ok": True})
                return
            self._require_auth()
            if path == "/v1/memories":
                query = parse_qs(urlsplit(self.path).query)
                limit = query.get("limit", ["50"])[0]
                memories = self.state.store.list_memories(limit=limit)
                self._send_json(
                    200,
                    {"memories": [memory.as_dict() for memory in memories]},
                )
                return
            if path == "/v1/memoir":
                query = parse_qs(urlsplit(self.path).query)
                limit = query.get("limit", ["100"])[0]
                memories = self.state.store.list_memories(limit=limit)
                self._send_json(200, build_memoir(memories))
                return
            self._send_error(404, "not found")
        except Exception as error:
            self._handle_error(error)

    def do_POST(self) -> None:
        try:
            path = urlsplit(self.path).path
            self._require_auth()
            payload = self._read_json()
            if path == "/v1/memories":
                memory, deduplicated = self.state.store.add_memory(payload)
                self._send_json(
                    200 if deduplicated else 201,
                    {"memory": memory.as_dict(), "deduplicated": deduplicated},
                )
                return
            if path in {"/v1/context", "/v1/ask"}:
                self._handle_question(path, payload)
                return
            if path == "/v1/tools/remember":
                self._handle_tool_remember(payload)
                return
            if path == "/v1/tools/recall":
                self._handle_tool_recall(payload)
                return
            if path == "/v1/tools/companion-prompt":
                self._handle_tool_companion_prompt()
                return
            if path == "/v1/tools/recent":
                self._handle_tool_recent(payload)
                return
            self._send_error(404, "not found")
        except Exception as error:
            self._handle_error(error)

    def do_DELETE(self) -> None:
        try:
            self._require_auth()
            path = urlsplit(self.path).path
            match = re.fullmatch(r"/v1/memories/([^/]+)", path)
            if not match:
                self._send_error(404, "not found")
                return
            self.state.store.delete_memory(match.group(1))
            self._send_json(200, {"deleted": True})
        except Exception as error:
            self._handle_error(error)

    def _handle_question(self, path: str, payload: dict) -> None:
        question = payload.get("question")
        if not isinstance(question, str) or not question.strip():
            raise ValidationError("question 必须是非空字符串")
        memories = self.state.store.search(
            query=question,
            limit=payload.get("limit", 8),
            audience=payload.get("audience", "owner"),
            date_from=payload.get("date_from"),
            date_to=payload.get("date_to"),
            people=payload.get("people"),
            tags=payload.get("tags"),
        )
        context = build_context(
            question=question,
            memories=memories,
            max_chars=payload.get("max_chars", 6000),
        )
        if path == "/v1/context":
            self._send_json(
                200,
                {
                    "context": context["prompt"],
                    "sources": context["sources"],
                    "used_chars": context["used_chars"],
                    "truncated": context["truncated"],
                },
            )
            return

        if not memories:
            self._send_json(
                200,
                {
                    "answer": "现有回忆里没有足够信息。",
                    "sources": [],
                },
            )
            return
        answer = answer_with_context(context["prompt"])
        self._send_json(
            200,
            {"answer": answer, "sources": context["sources"]},
        )

    def _handle_tool_remember(self, payload: dict) -> None:
        transcript = payload.get("transcript")
        if not isinstance(transcript, str) or not transcript.strip():
            raise ValidationError("transcript 必须是非空字符串")
        memory, deduplicated = self.state.store.add_memory(
            {
                "transcript": transcript,
                "title": payload.get("title"),
                "summary": payload.get("summary"),
                "occurred_at": payload.get("occurred_at"),
                "people": payload.get("people"),
                "places": payload.get("places"),
                "tags": payload.get("tags"),
                "importance": payload.get("importance", 0.7),
                "visibility": payload.get("visibility", "private"),
                "client_event_id": payload.get("client_event_id"),
                "source": "pinecam",
            }
        )
        if deduplicated:
            text = f"这段回忆已经记过了：{memory.title}。"
        else:
            text = f"已记住：{memory.title}（{memory.occurred_at[:10]}）。"
        self._send_text(200, text)

    def _handle_tool_recall(self, payload: dict) -> None:
        question = payload.get("question")
        if not isinstance(question, str) or not question.strip():
            raise ValidationError("question 必须是非空字符串")
        memories = self.state.store.search(
            query=question,
            limit=payload.get("limit", 5),
            audience=payload.get("audience", "owner"),
        )
        if not memories:
            self._send_text(
                200,
                "没有找到可核对的回忆。不要编造；直接告诉用户你不知道，并邀请他补充。",
            )
            return
        context = build_context(
            question=question,
            memories=memories,
            max_chars=payload.get("max_chars", 2600),
        )
        self._send_text(
            200,
            context["prompt"]
            + "\n\n请把上面的证据转成自然口语，不要读出工具名或 JSON。",
        )

    def _handle_tool_companion_prompt(self) -> None:
        memories = self.state.store.list_memories(limit=20)
        if not memories:
            self._send_text(
                200,
                "现在还没有长期回忆。先邀请用户讲一件今天发生的小事，只问一个问题。",
            )
            return
        memory = max(
            memories,
            key=lambda item: (item.importance, item.occurred_at),
        )
        self._send_text(
            200,
            (
                f"可以主动邀请用户聊这段回忆：{memory.title}"
                f"（{memory.occurred_at[:10]}）。"
                f"线索：{memory.summary} "
                "只问一个开放问题，不要连续追问；如果用户不想聊，就换一个轻松的话题。"
            ),
        )

    def _handle_tool_recent(self, payload: dict) -> None:
        limit = payload.get("limit", 5)
        memories = self.state.store.list_memories(limit=limit)
        if not memories:
            self._send_text(200, "还没有长期回忆。")
            return
        lines = ["最近留下的回忆："]
        for memory in memories:
            lines.append(
                f"- {memory.occurred_at[:10]} {memory.title}：{memory.summary}"
            )
        self._send_text(200, "\n".join(lines))

    def _read_json(self) -> dict:
        raw_length = self.headers.get("Content-Length")
        if raw_length is None:
            raise ValidationError("缺少 Content-Length")
        try:
            length = int(raw_length)
        except ValueError as error:
            raise ValidationError("Content-Length 无效") from error
        if not 0 < length <= 1_000_000:
            raise ValidationError("请求体过大或为空")
        body = self.rfile.read(length)
        try:
            payload = json.loads(body.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError) as error:
            raise ValidationError("请求体必须是 UTF-8 JSON") from error
        if not isinstance(payload, dict):
            raise ValidationError("请求体必须是 JSON 对象")
        return payload

    def _require_auth(self) -> None:
        expected = os.environ.get("MEMOIR_API_TOKEN")
        if not expected:
            return
        supplied = self.headers.get("Authorization", "")
        if supplied != f"Bearer {expected}":
            self._send_error(401, "unauthorized")
            raise _ResponseSent()

    def _send_json(self, status: int, payload: dict) -> None:
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self._send_body(status, body, "application/json; charset=utf-8")

    def _serve_static(self, relative_path: str) -> None:
        if self.state.static_dir is None:
            self._send_error(404, "not found")
            return
        root = self.state.static_dir.resolve()
        candidate = (root / relative_path).resolve()
        if candidate != root and root not in candidate.parents:
            self._send_error(404, "not found")
            return
        if not candidate.is_file():
            self._send_error(404, "not found")
            return
        content_type, _ = mimetypes.guess_type(candidate.name)
        self._send_body(
            200,
            candidate.read_bytes(),
            content_type or "application/octet-stream",
        )

    def _send_body(self, status: int, body: bytes, content_type: str) -> None:
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.end_headers()
        self.wfile.write(body)

    def _send_error(self, status: int, message: str) -> None:
        self._send_json(status, {"error": message})

    def _send_text(self, status: int, text: str) -> None:
        self._send_body(
            status,
            text.encode("utf-8"),
            "text/plain; charset=utf-8",
        )

    def _handle_error(self, error: Exception) -> None:
        if isinstance(error, _ResponseSent):
            return
        if isinstance(error, NotFoundError):
            self._send_error(404, str(error))
        elif isinstance(error, ValidationError):
            self._send_error(400, str(error))
        elif isinstance(error, LLMNotConfigured):
            self._send_error(503, str(error))
        elif isinstance(error, LLMError):
            self._send_error(502, str(error))
        elif isinstance(error, (OSError, MemoirError)):
            self._send_error(500, str(error))
        else:
            self._send_error(500, "internal server error")
            self.log_error("unhandled error: %r", error)


class _ResponseSent(Exception):
    pass
