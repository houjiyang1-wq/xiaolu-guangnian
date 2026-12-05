import json
import tempfile
import threading
import unittest
from http.server import ThreadingHTTPServer
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import Request, urlopen

from memoir_context.http_api import ApiHandler, ApiState
from memoir_context.store import MemoirStore


PROJECT_ROOT = Path(__file__).resolve().parent.parent


class HttpApiTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp_dir = tempfile.TemporaryDirectory()
        self.store = MemoirStore(Path(self.temp_dir.name) / "memoir.db")
        self.store.initialize()
        handler = type(
            "TestApiHandler",
            (ApiHandler,),
            {
                "state": ApiState(
                    self.store,
                    PROJECT_ROOT / "static",
                )
            },
        )
        self.server = ThreadingHTTPServer(("127.0.0.1", 0), handler)
        self.thread = threading.Thread(
            target=self.server.serve_forever,
            daemon=True,
        )
        self.thread.start()
        self.base_url = f"http://127.0.0.1:{self.server.server_port}"

    def tearDown(self) -> None:
        self.server.shutdown()
        self.server.server_close()
        self.thread.join(timeout=5)
        self.temp_dir.cleanup()

    def request_json(self, path: str, payload: dict | None = None) -> tuple[int, dict]:
        data = None
        headers = {}
        if payload is not None:
            data = json.dumps(payload, ensure_ascii=False).encode("utf-8")
            headers["Content-Type"] = "application/json; charset=utf-8"
        request = Request(f"{self.base_url}{path}", data=data, headers=headers)
        with urlopen(request) as response:
            return response.status, json.loads(response.read().decode("utf-8"))

    def request_text(self, path: str, payload: dict) -> tuple[int, str, str]:
        request = Request(
            f"{self.base_url}{path}",
            data=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
            headers={"Content-Type": "application/json; charset=utf-8"},
        )
        with urlopen(request) as response:
            return (
                response.status,
                response.headers["Content-Type"],
                response.read().decode("utf-8"),
            )

    def test_serves_index_page(self) -> None:
        with urlopen(f"{self.base_url}/") as response:
            body = response.read().decode("utf-8")
            content_type = response.headers["Content-Type"]

        self.assertEqual(response.status, 200)
        self.assertIn("text/html", content_type)
        self.assertIn("小鹿光年", body)

    def test_serves_static_asset(self) -> None:
        with urlopen(f"{self.base_url}/static/app.js") as response:
            body = response.read().decode("utf-8")

        self.assertEqual(response.status, 200)
        self.assertIn("const state", body)

    def test_rejects_static_path_traversal(self) -> None:
        try:
            urlopen(f"{self.base_url}/static/../README.md")
        except HTTPError as error:
            self.assertEqual(error.code, 404)
            error.close()
        else:
            self.fail("path traversal should return 404")

    def test_memory_round_trip_and_context(self) -> None:
        status, payload = self.request_json(
            "/v1/memories",
            {
                "client_event_id": "http-test-1",
                "occurred_at": "1998-06-01",
                "title": "第一次坐火车",
                "transcript": "妈妈带我去北京，在车上吃了两个茶叶蛋。",
                "people": ["妈妈"],
                "places": ["北京"],
                "tags": ["旅行"],
            },
        )
        self.assertEqual(status, 201)
        self.assertEqual(payload["memory"]["people"], ["妈妈"])

        status, context = self.request_json(
            "/v1/context",
            {
                "question": "妈妈第一次带我去北京是什么时候？",
                "max_chars": 2000,
            },
        )
        self.assertEqual(status, 200)
        self.assertEqual(len(context["sources"]), 1)
        self.assertIn("[M1]", context["context"])

    def test_memoir_endpoint_groups_memories(self) -> None:
        for year in ("1998", "2001"):
            self.request_json(
                "/v1/memories",
                {
                    "occurred_at": f"{year}-06-01",
                    "title": f"{year} 的夏天",
                    "transcript": f"{year} 年的一件小事。",
                },
            )

        status, memoir = self.request_json("/v1/memoir?limit=10")

        self.assertEqual(status, 200)
        self.assertEqual(memoir["source_count"], 2)
        self.assertEqual([chapter["id"] for chapter in memoir["chapters"]], ["year-1998", "year-2001"])
        self.assertIn("M1", memoir["chapters"][0]["entries"][0]["citation"])

    def test_pinecam_tools_remember_recall_and_companion(self) -> None:
        status, content_type, text = self.request_text(
            "/v1/tools/remember",
            {
                "transcript": "外婆年轻时在苏州当老师，最喜欢桂花糕。",
                "people": ["外婆"],
                "places": ["苏州"],
                "tags": ["家人", "食物"],
            },
        )
        self.assertEqual(status, 200)
        self.assertIn("text/plain", content_type)
        self.assertIn("已记住", text)

        status, _, recall = self.request_text(
            "/v1/tools/recall",
            {"question": "外婆喜欢吃什么？"},
        )
        self.assertEqual(status, 200)
        self.assertIn("[M1]", recall)
        self.assertIn("桂花糕", recall)

        status, _, companion = self.request_text(
            "/v1/tools/companion-prompt",
            {},
        )
        self.assertEqual(status, 200)
        self.assertIn("可以主动邀请", companion)

        status, _, recent = self.request_text(
            "/v1/tools/recent",
            {"limit": 3},
        )
        self.assertEqual(status, 200)
        self.assertIn("外婆", recent)

    def test_pinecam_remember_accepts_single_digit_iso_time(self) -> None:
        status, _, text = self.request_text(
            "/v1/tools/remember",
            {
                "occurred_at": "2026-12-05T15:0:00+08:00",
                "title": "硬件活动",
                "transcript": "今天下午参加了硬件活动。",
            },
        )

        self.assertEqual(status, 200)
        self.assertIn("已记住", text)
        status, memories = self.request_json("/v1/memories?limit=5")
        self.assertEqual(status, 200)
        self.assertEqual(
            memories["memories"][0]["occurred_at"],
            "2026-12-05T07:00:00Z",
        )


if __name__ == "__main__":
    unittest.main()
