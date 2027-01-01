"""The `celltide` command: host a world or join one.

`celltide server` and `celltide client` keep their settings, ports included, in
server.properties and client.properties in the current folder. The first run
writes the file, with every option explained.
"""
from __future__ import annotations

import sys

from . import __version__
from .shared.output import print_any_text

USAGE = """Cell Tide {version}

  celltide game       单人游玩：本机开一个世界并打开玩家页面（Ctrl+C 同时退出）
  celltide server     开一个世界（设置在当前目录的 server.properties）
  celltide client     加入世界并打开玩家页面（设置在当前目录的 client.properties）
  celltide service    Linux 服务器：注册开机自启服务（service install | status | logs | port ……）
  celltide contract   打印公开接口（--schema 输出 JSON Schema）

端口写在设置文件里：
  server.properties   server-port=8765  游戏端口    web-port=8080  观察页面
  client.properties   web-port=8081     玩家页面    server=ws://地址:8765
也可以临时指定：--port、--http-port。全部选项：celltide server --help / client --help"""


def arguments(role: str, given: list[str]) -> list[str]:
    """What the server or client is started with: what was typed, plus the usual defaults."""
    # Everything after --agent belongs to the agent's own command.
    end = given.index("--agent") if "--agent" in given else len(given)
    own, agent = given[:end], given[end:]
    added = []
    if not any(item == "--config" or item.startswith("--config=") for item in own):
        added = ["--config", f"{role}.properties"]
    if role == "client":
        quiet = {"--no-browser", "--headless", "--open-browser", "-h", "--help"}
        if not quiet & set(own):
            added.append("--open-browser")
        own = [item for item in own if item != "--no-browser"]
    return [*added, *own, *agent]


def run(role: str, given: list[str]) -> None:
    if role == "server":
        from .server.main import main as start
    else:
        from .client.main import main as start
    sys.argv = [f"celltide {role}", *arguments(role, given)]
    start()


def game(given: list[str]) -> None:
    """Play alone: a local world in a child process, then the client; both stop together."""
    import subprocess
    import time

    print("[celltide] starting the world in the background ...", flush=True)
    world = subprocess.Popen([sys.executable, "-m", "celltide", "server"])
    try:
        time.sleep(2)
        if world.poll() is not None:
            raise SystemExit(f"[celltide] the server stopped at once (exit {world.returncode}).")
        print("[celltide] starting the client; the species lab opens in your browser. Ctrl+C stops both.", flush=True)
        run("client", given)
    except KeyboardInterrupt:
        pass
    finally:
        if world.poll() is None:
            world.terminate()
            try:
                world.wait(timeout=10)
            except subprocess.TimeoutExpired:
                world.kill()


def server() -> None:
    run("server", sys.argv[1:])


def client() -> None:
    run("client", sys.argv[1:])


def main() -> None:
    print_any_text()
    if len(sys.argv) < 2 or sys.argv[1] in ("-h", "--help", "help"):
        print(USAGE.format(version=__version__))
        return
    role, rest = sys.argv[1], sys.argv[2:]
    if role in ("-V", "--version"):
        print(__version__)
    elif role == "contract":
        import json
        from .shared.contract import describe_contract, protocol_schema
        print(json.dumps(protocol_schema() if "--schema" in rest else describe_contract(), ensure_ascii=False, indent=2))
    elif role in ("game", "play"):
        game(rest)
    elif role == "service":
        from .service import main as manage
        manage(rest)
    elif role in ("server", "client"):
        run(role, rest)
    else:
        raise SystemExit(f"Unknown command: {role}. Use game, server, client, service or contract.")


if __name__ == "__main__":
    main()
