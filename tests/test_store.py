import tempfile
import unittest
from pathlib import Path

from memoir_context.context import build_context
from memoir_context.errors import NotFoundError, ValidationError
from memoir_context.store import MemoirStore


class MemoirStoreTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp_dir = tempfile.TemporaryDirectory()
        self.store = MemoirStore(Path(self.temp_dir.name) / "memoir.db")
        self.store.initialize()

    def tearDown(self) -> None:
        self.temp_dir.cleanup()

    def test_add_and_search_chinese_memory(self) -> None:
        memory, deduplicated = self.store.add_memory(
            {
                "occurred_at": "1988-04-02",
                "title": "外婆的春天",
                "transcript": "外婆年轻时在苏州当老师，最喜欢桂花糕。",
                "people": ["外婆"],
                "places": ["苏州"],
                "tags": ["家庭", "食物"],
                "importance": 0.9,
            }
        )

        self.assertFalse(deduplicated)
        results = self.store.search("外婆在苏州喜欢吃什么")
        self.assertEqual([result.id for result in results], [memory.id])
        self.assertEqual(results[0].people, ["外婆"])

    def test_query_does_not_return_only_one_word_overlap(self) -> None:
        train, _ = self.store.add_memory(
            {
                "transcript": "妈妈带我去北京，在火车上吃了两个茶叶蛋。",
                "people": ["妈妈"],
                "places": ["北京"],
            }
        )
        self.store.add_memory(
            {
                "transcript": "开学第一天，爸爸送我去学校。",
                "people": ["爸爸"],
                "places": ["学校"],
            }
        )

        results = self.store.search("妈妈第一次带我去北京是什么时候")

        self.assertEqual([result.id for result in results], [train.id])

    def test_client_event_id_is_idempotent(self) -> None:
        payload = {
            "client_event_id": "device-001:42",
            "transcript": "第一次学会骑自行车。",
        }
        first, first_deduplicated = self.store.add_memory(payload)
        second, second_deduplicated = self.store.add_memory(payload)

        self.assertFalse(first_deduplicated)
        self.assertTrue(second_deduplicated)
        self.assertEqual(first.id, second.id)
        self.assertEqual(len(self.store.list_memories()), 1)

    def test_delete_removes_search_index(self) -> None:
        memory, _ = self.store.add_memory(
            {"transcript": "在海边捡到一枚贝壳。"}
        )
        self.store.delete_memory(memory.id)

        self.assertEqual(self.store.search("贝壳"), [])
        with self.assertRaises(NotFoundError):
            self.store.get_memory(memory.id)

    def test_family_audience_excludes_private_memory(self) -> None:
        self.store.add_memory(
            {"transcript": "私密的日记内容。", "visibility": "private"}
        )
        family_memory, _ = self.store.add_memory(
            {"transcript": "全家一起过年。", "visibility": "family"}
        )

        results = self.store.search("全家 过年", audience="family")
        self.assertEqual([result.id for result in results], [family_memory.id])

    def test_context_has_citation_and_respects_budget(self) -> None:
        memory, _ = self.store.add_memory(
            {
                "occurred_at": "2001-09-01",
                "title": "开学第一天",
                "transcript": "爸爸送我去学校，路上买了一个豆浆。",
                "people": ["爸爸"],
            }
        )
        results = self.store.search("开学")
        context = build_context("开学那天发生了什么？", results, max_chars=1000)

        self.assertIn("[M1]", context["prompt"])
        self.assertEqual(context["sources"][0]["memory_id"], memory.id)
        self.assertLessEqual(context["used_chars"], 1000)
        self.assertFalse(context["truncated"])

    def test_invalid_importance_is_rejected(self) -> None:
        with self.assertRaises(ValidationError):
            self.store.add_memory(
                {"transcript": "一条记录", "importance": 1.5}
            )

    def test_single_digit_iso_time_is_normalized(self) -> None:
        memory, _ = self.store.add_memory(
            {
                "occurred_at": "2026-12-05T15:0:00+08:00",
                "transcript": "今天下午参加了硬件活动。",
            }
        )

        self.assertEqual(memory.occurred_at, "2026-12-05T07:00:00Z")

    def test_empty_query_is_rejected(self) -> None:
        with self.assertRaises(ValidationError):
            self.store.search("   ")


if __name__ == "__main__":
    unittest.main()
