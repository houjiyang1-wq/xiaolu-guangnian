import json
import unittest
from pathlib import Path

from pinecam.setup_on_device import merge_config


PROJECT_ROOT = Path(__file__).resolve().parent.parent


class PinecamSetupTests(unittest.TestCase):
    def test_overlay_preserves_template_and_custom_tools(self) -> None:
        base = {
            "foreground": {
                "mode": "audio",
                "autoStartSession": False,
                "voice": "builtin:en-female",
            },
            "background": {"enabled": False},
            "tools": {
                "custom": {
                    "http": [
                        {"name": "keep_me", "url": "http://127.0.0.1:9000/keep"}
                    ]
                }
            },
        }
        overlay = {
            "foreground": {
                "mode": "omni",
                "autoStartSession": True,
            },
            "tools": {
                "custom": {
                    "http": [
                        {"name": "remember_moment", "url": "http://127.0.0.1:8787/v1/tools/remember"}
                    ]
                }
            },
        }

        merged = merge_config(base, overlay)

        self.assertEqual(merged["foreground"]["mode"], "omni")
        self.assertTrue(merged["foreground"]["autoStartSession"])
        self.assertEqual(merged["foreground"]["voice"], "builtin:en-female")
        self.assertFalse(merged["background"]["enabled"])
        names = [tool["name"] for tool in merged["tools"]["custom"]["http"]]
        self.assertEqual(names, ["keep_me", "remember_moment"])

    def test_overlay_contains_the_four_pinecam_tools(self) -> None:
        overlay = json.loads(
            (PROJECT_ROOT / "pinecam" / "o5_overlay.json").read_text(
                encoding="utf-8"
            )
        )
        tools = overlay["tools"]["custom"]["http"]
        self.assertEqual(
            [tool["name"] for tool in tools],
            [
                "remember_moment",
                "recall_moments",
                "get_companion_prompt",
                "list_recent_moments",
            ],
        )
        self.assertTrue(overlay["foregroundMemory"]["enabled"])
        self.assertTrue(overlay["foreground"]["voice"].endswith(".wav"))
        self.assertFalse(overlay["network"]["publicNetwork"])
        self.assertIn("必须在本轮先调用 remember_moment", overlay["foreground"]["taskPrompt"])
        self.assertIn("不要自行判断是否值得保存", tools[0]["description"])
        self.assertIn(
            "不确定就省略",
            tools[0]["parameters"]["properties"]["occurred_at"]["description"],
        )

        service = (
            PROJECT_ROOT / "pinecam" / "xiaolu-memoir.service"
        ).read_text(encoding="utf-8")
        self.assertIn("ExecStart=/usr/local/bin/python3", service)

    def test_app_bundle_is_present(self) -> None:
        app_dir = PROJECT_ROOT / "pinecam" / "app"
        self.assertTrue((app_dir / "icon.png").is_file())
        self.assertIn(
            "id: xiaolu_guangnian",
            (app_dir / "app.yaml").read_text(encoding="utf-8"),
        )
        main_py = (app_dir / "main.py").read_text(encoding="utf-8")
        self.assertIn("map_omni_cam2/main.py", main_py)
        self.assertIn("os.execv", main_py)


if __name__ == "__main__":
    unittest.main()
