import argparse
import os
from http.server import ThreadingHTTPServer
from pathlib import Path

from .http_api import ApiHandler, ApiState
from .store import MemoirStore


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="AI 回忆录上下文服务")
    parser.add_argument("--db", default="data/memoir.db", help="SQLite 数据库路径")
    parser.add_argument("--host", default="127.0.0.1", help="监听地址")
    parser.add_argument("--port", default=8787, type=int, help="监听端口")
    args = parser.parse_args(argv)

    token = os.environ.get("MEMOIR_API_TOKEN")
    if args.host not in {"127.0.0.1", "localhost", "::1"} and not token:
        parser.error("监听非本机地址时必须设置 MEMOIR_API_TOKEN")

    store = MemoirStore(Path(args.db))
    store.initialize()
    static_dir = Path(__file__).resolve().parent.parent / "static"
    handler = type(
        "BoundApiHandler",
        (ApiHandler,),
        {"state": ApiState(store, static_dir)},
    )
    server = ThreadingHTTPServer((args.host, args.port), handler)
    print(f"memoir context listening on http://{args.host}:{args.port}")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nstopping")
    finally:
        server.server_close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
