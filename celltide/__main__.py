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


GAME_USAGE = """celltide game：单人游玩，在后台启动本机世界并打开玩家页面（Ctrl+C 同时退出）

  celltide game [服务端选项] [客户端选项]

常用选项：
  --port N               世界游戏端口（自动让客户端连接此端口）
  --world-preset NAME    世界预设（如 lush、deep-dive）
  --no-browser           不自动打开浏览器
  --http-port N          玩家页面端口（默认 8081）

完整选项见 celltide server --help 和 celltide client --help。"""

_SERVER_VALUE_FLAGS = {
    "--port", "--host", "--world-preset", "--world-rules", "--tick-ms",
    "--width", "--height", "--game-speed", "--seed", "--spawn",
    "--scoreboard", "--scoreboard-title", "--natives", "--replay",
}
_SERVER_BOOL_FLAGS = {"--no-natives", "--legacy", "--no-leaderboard"}


def split_game_args(given: list[str]) -> tuple[list[str], list[str]]:
    """Split arguments passed to `celltide game` into (server_args, client_args)."""
    end = given.index("--agent") if "--agent" in given else len(given)
    own, agent = given[:end], given[end:]
    server_args: list[str] = []
    client_args: list[str] = []
    server_port: str | None = None
    i = 0
    while i < len(own):
        arg = own[i]
        flag, eq, val = arg.partition("=")
        if flag in _SERVER_VALUE_FLAGS:
            if eq:
                server_args.append(arg)
                if flag == "--port":
                    server_port = val
                i += 1
            elif i + 1 < len(own):
                server_args.extend([arg, own[i + 1]])
                if flag == "--port":
                    server_port = own[i + 1]
                i += 2
            else:
                server_args.append(arg)
                i += 1
        elif flag in _SERVER_BOOL_FLAGS:
            server_args.append(arg)
            i += 1
        else:
            client_args.append(arg)
            i += 1
    if server_port and not any(a == "--server" or a.startswith("--server=") for a in client_args):
        client_args = ["--server", f"ws://127.0.0.1:{server_port}", *client_args]
    return server_args, [*client_args, *agent]


def game(given: list[str]) -> None:
    """Play alone: a local world in a child process, then the client; both stop together."""
    import subprocess
    import time

    print_any_text()
    end = given.index("--agent") if "--agent" in given else len(given)
    if any(arg in ("-h", "--help") for arg in given[:end]):
        print(GAME_USAGE)
        return
    server_args, client_args = split_game_args(given)
    print("[celltide] starting the world in the background ...", flush=True)
    world = subprocess.Popen([sys.executable, "-m", "celltide", "server", *server_args])
    try:
        time.sleep(2)
        if world.poll() is not None:
            raise SystemExit(f"[celltide] the server stopped at once (exit {world.returncode}).")
        print("[celltide] starting the client; the species lab opens in your browser. Ctrl+C stops both.", flush=True)
        run("client", client_args)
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
