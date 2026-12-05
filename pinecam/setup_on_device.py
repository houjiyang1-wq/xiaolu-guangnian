import copy
import json
import os
import shutil
import subprocess
from pathlib import Path


ROOT = Path("/root/xiaolu")
O5_APP_DIR = Path("/maixapp/modelbest/current/apps/map_omni_cam2")
O5_EXAMPLE = O5_APP_DIR / "config.example.json"
O5_TARGET = Path("/root/o5_config.json")
OVERLAY_PATH = Path(__file__).resolve().parent / "o5_overlay.json"
APP_SOURCE = Path(__file__).resolve().parent / "app"
APP_TARGET = Path("/maixapp/apps/xiaolu_guangnian")
SERVICE_SOURCE = Path(__file__).resolve().parent / "xiaolu-memoir.service"
SERVICE_TARGET = Path("/etc/systemd/system/xiaolu-memoir.service")


def merge_config(base: dict, overlay: dict) -> dict:
    merged = copy.deepcopy(base)
    for key, value in overlay.items():
        if key == "tools" and isinstance(value, dict):
            _merge_tools(merged, value)
        elif isinstance(value, dict) and isinstance(merged.get(key), dict):
            _merge_dict(merged[key], value)
        else:
            merged[key] = copy.deepcopy(value)
    return merged


def _merge_dict(base: dict, overlay: dict) -> None:
    for key, value in overlay.items():
        if isinstance(value, dict) and isinstance(base.get(key), dict):
            _merge_dict(base[key], value)
        else:
            base[key] = copy.deepcopy(value)


def _merge_tools(base: dict, overlay: dict) -> None:
    base_tools = base.setdefault("tools", {})
    overlay_custom = overlay.get("custom", {})
    base_custom = base_tools.setdefault("custom", {})
    overlay_http = overlay_custom.get("http", [])
    if overlay_http:
        existing = base_custom.get("http", [])
        by_name = {
            tool.get("name"): tool
            for tool in existing
            if isinstance(tool, dict) and tool.get("name")
        }
        for tool in overlay_http:
            by_name[tool["name"]] = copy.deepcopy(tool)
        base_custom["http"] = list(by_name.values())
    for key, value in overlay_custom.items():
        if key != "http":
            base_custom[key] = copy.deepcopy(value)


def install_service() -> None:
    if not SERVICE_SOURCE.is_file():
        raise FileNotFoundError(f"缺少服务文件：{SERVICE_SOURCE}")
    shutil.copy2(SERVICE_SOURCE, SERVICE_TARGET)
    subprocess.run(["systemctl", "daemon-reload"], check=True)
    subprocess.run(
        ["systemctl", "enable", "xiaolu-memoir.service"],
        check=True,
    )
    subprocess.run(
        ["systemctl", "restart", "xiaolu-memoir.service"],
        check=True,
    )


def ensure_harness_stopped() -> None:
    result = subprocess.run(
        ["pgrep", "-f", "o5-harness"],
        capture_output=True,
        text=True,
        check=False,
    )
    if result.stdout.strip():
        raise RuntimeError(
            "O5 Harness 仍在运行。请先在松果 CAM 首页退出 Harness，"
            "否则退出时可能把旧配置写回。"
        )


def install_app() -> None:
    if not APP_SOURCE.is_dir():
        raise FileNotFoundError(f"缺少应用目录：{APP_SOURCE}")
    shutil.copytree(APP_SOURCE, APP_TARGET, dirs_exist_ok=True)
    subprocess.run(
        ["/usr/local/bin/python3", "/maixapp/apps/gen_app_info.py"],
        check=True,
    )
    subprocess.run(["systemctl", "restart", "launcher.service"], check=True)


def main() -> int:
    if os.name != "posix":
        raise RuntimeError("setup_on_device.py 需要在松果 CAM 的 Ubuntu 板上运行")
    if not (ROOT / "memoir_context").is_dir():
        raise FileNotFoundError(f"缺少 {ROOT / 'memoir_context'}，请先上传代码")
    if not O5_EXAMPLE.is_file():
        raise FileNotFoundError(f"缺少 O5 默认配置：{O5_EXAMPLE}")
    ensure_harness_stopped()
    overlay = json.loads(OVERLAY_PATH.read_text(encoding="utf-8"))
    base_path = O5_TARGET if O5_TARGET.is_file() else O5_EXAMPLE
    base = json.loads(base_path.read_text(encoding="utf-8"))
    merged = merge_config(base, overlay)

    if O5_TARGET.exists():
        backup = O5_TARGET.with_suffix(".json.bak")
        shutil.copy2(O5_TARGET, backup)
        print(f"已备份原配置：{backup}")
    O5_TARGET.write_text(
        json.dumps(merged, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    install_service()
    install_app()
    print("小鹿光年记忆服务已安装并启动")
    print("小鹿光年应用已加入首页")
    print("请退出并重新打开 O5 Harness；配置会在重新启动时生效")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
