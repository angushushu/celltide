"""`celltide service`: run the server as a systemd service on a Linux server.

Everything lives in the current folder: server.properties is the world's
settings and the service runs from here, with the Python that runs this command.
"""
from __future__ import annotations

import getpass
import os
import re
import shutil
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

SERVICE = "celltide"
OLD_SERVICE = "cellgame"     # the name before 0.3.0
UNIT_DIR = Path("/etc/systemd/system")
DEFAULT_PORT = 8765
DEFAULT_WEB_PORT = 8080
SELF = "celltide service"

USAGE = """celltide service：在 Linux 服务器上把服务端注册成开机自启的服务（设置在当前目录的 server.properties）

  celltide service up [--port 8765] [--web-port 8080]   有 systemd 就安装并启动，没有就在前台运行
  celltide service install [--port N] [--web-port N]    放行端口、注册开机自启的服务并启动
  celltide service port 25565 [--web-port 9000]          换端口（写进 server.properties）并重启
  celltide service status | logs | start | stop | restart
  celltide service config                                检查 server.properties，列出最终生效的设置
  celltide service run [服务端参数]                      不装服务，直接在前台运行（Ctrl+C 停止）
  celltide service uninstall                             删除开机服务（文件和设置都保留）

云服务器还要在控制台的安全组里放行游戏端口（TCP）。"""


class ServiceError(SystemExit):
    def __init__(self, message: str):
        super().__init__(f"[celltide] {message}")


def say(message: str) -> None:
    print(f"[celltide] {message}", flush=True)


# ── settings file ─────────────────────────────────────────────────────────
def setting(props: Path, key: str) -> str:
    """The last value written for `key`, or an empty string."""
    found = ""
    if props.is_file():
        pattern = re.compile(rf"^\s*{re.escape(key)}\s*=\s*(.*?)\s*$")
        for line in props.read_text(encoding="utf-8").splitlines():
            match = pattern.match(line)
            if match:
                found = match.group(1)
    return found


def set_setting(props: Path, key: str, value: str) -> None:
    lines = props.read_text(encoding="utf-8").splitlines() if props.is_file() else []
    pattern = re.compile(rf"^\s*{re.escape(key)}\s*=")
    if any(pattern.match(line) for line in lines):
        lines = [f"{key}={value}" if pattern.match(line) else line for line in lines]
    else:
        lines.append(f"{key}={value}")
    props.write_text("\n".join(lines) + "\n", encoding="utf-8")


def game_port(props: Path) -> int:
    return int(setting(props, "server-port") or DEFAULT_PORT)


def web_port(props: Path) -> int:
    return int(setting(props, "web-port") or DEFAULT_WEB_PORT)


def valid_port(text: str) -> int:
    if not text.isdigit() or not 1 <= int(text) <= 65535:
        raise ServiceError(f"端口须为 1–65535 的整数：{text}")
    return int(text)


def _systemd_escape(value: Path | str, *, quote: bool = False) -> str:
    text = str(value).replace("%", "%%")
    if quote:
        text = text.replace("\\", "\\\\").replace('"', '\\"')
    return text


def render_unit(user: str, folder: Path | str, python: str, props: Path | str) -> str:
    wd = _systemd_escape(folder)
    py = _systemd_escape(python, quote=True)
    cfg = _systemd_escape(props, quote=True)
    return f"""[Unit]
Description=Cell Tide server
After=network-online.target
Wants=network-online.target

[Service]
User={user}
WorkingDirectory={wd}
ExecStart="{py}" -m celltide server --config "{cfg}"
Restart=on-failure
RestartSec=5

[Install]
WantedBy=multi-user.target
"""


# ── system ────────────────────────────────────────────────────────────────
def has_systemd() -> bool:
    return shutil.which("systemctl") is not None and Path("/run/systemd/system").is_dir()


def can_be_root() -> bool:
    return os.geteuid() == 0 or shutil.which("sudo") is not None


def as_root(*command: str, **options) -> subprocess.CompletedProcess:
    if os.geteuid() != 0:
        if shutil.which("sudo") is None:
            raise ServiceError(f"需要 root 权限运行：{' '.join(command)}")
        command = ("sudo", *command)
    return subprocess.run(command, **options)


class Service:
    def __init__(self, folder: Path | None = None):
        self.folder = (folder or Path.cwd()).resolve()
        self.props = self.folder / "server.properties"
        self.unit = UNIT_DIR / f"{SERVICE}.service"
        self.old_unit = UNIT_DIR / f"{OLD_SERVICE}.service"

    # -- the game itself
    def server_command(self, *extra: str) -> list[str]:
        return [sys.executable, "-m", "celltide", "server", "--config", str(self.props), *extra]

    def check_config(self, quiet: bool = False) -> None:
        result = subprocess.run(self.server_command("--check-config"), cwd=self.folder,
                                capture_output=quiet, text=True, encoding="utf-8")
        if result.returncode:
            raise ServiceError((result.stderr or "设置检查没有通过").strip())

    def _chown_if_sudo(self, path: Path) -> None:
        sudo_user = os.environ.get("SUDO_USER")
        if sudo_user and hasattr(os, "geteuid") and os.geteuid() == 0 and path.exists():
            try:
                shutil.chown(path, user=sudo_user, group=sudo_user)
            except (LookupError, OSError):
                try:
                    shutil.chown(path, user=sudo_user)
                except (LookupError, OSError):
                    pass

    def ensure_props(self) -> None:
        if not self.props.is_file():
            self.check_config(quiet=True)
            self._chown_if_sudo(self.props)

    def _apply_ports_and_check(self, port: int, web: int, *, quiet: bool = False) -> None:
        had_file = self.props.is_file()
        backup = self.props.read_text(encoding="utf-8") if had_file else None
        try:
            self.ensure_props()
            if port:
                set_setting(self.props, "server-port", str(port))
            if web:
                set_setting(self.props, "web-port", str(web))
            self._chown_if_sudo(self.props)
            if not quiet and setting(self.props, "server-ip") == "127.0.0.1":
                say("注意：server-ip=127.0.0.1 只允许本机连接，开外网服请改成 0.0.0.0")
            self.check_config(quiet=quiet)
        except BaseException:
            if backup is not None:
                self.props.write_text(backup, encoding="utf-8")
                self._chown_if_sudo(self.props)
            elif not had_file and self.props.is_file():
                self.props.unlink(missing_ok=True)
            raise

    # -- firewall and systemd
    def open_ports(self, *ports: int) -> None:
        for port in ports:
            if shutil.which("ufw") and "Status: active" in as_root("ufw", "status", capture_output=True, text=True).stdout:
                if as_root("ufw", "allow", f"{port}/tcp", capture_output=True).returncode == 0:
                    say(f"ufw 已放行 TCP {port}")
            if shutil.which("firewall-cmd") and as_root("firewall-cmd", "--state", capture_output=True).returncode == 0:
                added = as_root("firewall-cmd", "--quiet", "--permanent", f"--add-port={port}/tcp")
                if added.returncode == 0 and as_root("firewall-cmd", "--quiet", "--reload").returncode == 0:
                    say(f"firewalld 已放行 TCP {port}")

    def need_service(self) -> None:
        if not (has_systemd() and self.unit.is_file()):
            raise ServiceError(f"还没有安装服务：先运行 {SELF} install（或用 {SELF} run 在前台运行）")

    def refuse_old_service(self) -> None:
        # A service from before the rename holds the same port and may belong to another copy.
        if has_systemd() and self.old_unit.is_file():
            raise ServiceError(
                f"这台机器上还有改名前的服务 {OLD_SERVICE}，会和新服务抢端口。先停用它再重新安装：\n"
                f"  sudo systemctl disable --now {OLD_SERVICE} && sudo rm {self.old_unit} && sudo systemctl daemon-reload")

    def write_unit(self) -> None:
        user = os.environ.get("SUDO_USER") or getpass.getuser()
        text = render_unit(user, self.folder, sys.executable, self.props)
        as_root("tee", str(self.unit), input=text, stdout=subprocess.DEVNULL, text=True, check=True)
        as_root("systemctl", "daemon-reload", check=True)

    def summary(self) -> None:
        ip = public_ip() or "你的服务器公网IP"
        port, web = game_port(self.props), web_port(self.props)
        say("开服完成。")
        print(f"  玩家连接地址：ws://{ip}:{port}")
        print(f"  观察台网页：  http://{ip}:{web}/")
        print(f"  云服务器请在控制台的安全组里放行 TCP {port}（观察台还需要 {web}）。")
        print(f"  常用：{SELF} status | logs | restart | port <新端口>")

    # -- commands
    def install(self, args: list[str]) -> None:
        port, web = parse_ports(args)
        self.refuse_old_service()
        self._apply_ports_and_check(port, web, quiet=False)
        self.open_ports(game_port(self.props), web_port(self.props))
        if not has_systemd():
            say(f"这台机器没有 systemd，无法注册服务。用 {SELF} run 在前台运行（可配合 tmux 或 screen）。")
            return
        old = ""
        if self.unit.is_file():
            found = re.search(r"^WorkingDirectory=(.*)$", self.unit.read_text(encoding="utf-8"), re.M)
            old = found.group(1) if found else ""
        self.write_unit()
        as_root("systemctl", "enable", "--quiet", SERVICE, check=True)
        as_root("systemctl", "restart", SERVICE, check=True)
        time.sleep(2)
        if as_root("systemctl", "is-active", "--quiet", SERVICE).returncode:
            as_root("journalctl", "-u", SERVICE, "-n", "20", "--no-pager")
            raise ServiceError("服务没有启动成功，见上面的日志")
        say(f"已注册开机自启服务 {SERVICE} 并启动")
        self.summary()
        if old and Path(old) != self.folder:
            say(f"服务原来在 {old} 运行，现在改用 {self.folder} 和这里的 server.properties。")
            if (Path(old) / "server.properties").is_file():
                print(f'  想沿用原来的设置：cp "{old}/server.properties" "{self.props}" && {SELF} restart')

    def run(self, args: list[str]) -> None:
        os.chdir(self.folder)
        os.execv(sys.executable, self.server_command(*args))

    def up(self, args: list[str]) -> None:
        if has_systemd() and can_be_root():
            self.install(args)
        else:
            say("这台机器不能注册服务，直接在前台运行（Ctrl+C 停止）。")
            forwarded = [
                "--http-port" if a == "--web-port"
                else ("--http-port=" + a.split("=", 1)[1] if a.startswith("--web-port=") else a)
                for a in args
            ]
            self.run(forwarded)

    def port(self, args: list[str]) -> None:
        usage = f"用法：{SELF} port <游戏端口> [--web-port <网页端口>]"
        if not args:
            raise ServiceError(usage)
        port = valid_port(args[0])
        web = 0
        if len(args) > 1:
            if args[1] != "--web-port" or len(args) != 3:
                raise ServiceError(usage)
            web = valid_port(args[2])
        self._apply_ports_and_check(port, web, quiet=True)
        self.open_ports(port, *([web] if web else []))
        say(f"游戏端口已改为 {port}" + (f"，网页端口 {web}" if web else ""))
        if has_systemd() and self.unit.is_file():
            as_root("systemctl", "restart", SERVICE, check=True)
            self.summary()

    def control(self, action: str) -> None:
        self.need_service()
        if action == "logs":
            as_root("journalctl", "-u", SERVICE, "-f", "-n", "50")
            return
        if action != "status":
            as_root("systemctl", action, SERVICE, check=True)
        shown = as_root("systemctl", "--no-pager", "status", SERVICE, capture_output=True, text=True).stdout
        print("\n".join(shown.splitlines()[: 5 if action != "status" else None]))

    def uninstall(self) -> None:
        if not (has_systemd() and self.unit.is_file()):
            say("没有安装服务")
            return
        as_root("systemctl", "disable", "--now", SERVICE, capture_output=True)
        as_root("rm", "-f", str(self.unit))
        as_root("systemctl", "daemon-reload")
        say(f"已删除服务 {SERVICE}；文件和 server.properties 都保留")


def parse_ports(args: list[str]) -> tuple[int, int]:
    port = web = 0
    rest = list(args)
    while rest:
        flag = rest.pop(0)
        if flag in ("--port", "--web-port") and rest:
            value = valid_port(rest.pop(0))
            port, web = (value, web) if flag == "--port" else (port, value)
        else:
            raise ServiceError(f"未知参数：{flag}")
    return port, web


def public_ip() -> str:
    """Alibaba Cloud ECS instance metadata; empty anywhere else."""
    for name in ("eipv4", "public-ipv4"):
        try:
            with urllib.request.urlopen(f"http://100.100.100.200/latest/meta-data/{name}", timeout=2) as reply:
                text = reply.read(64).decode("ascii", "ignore").strip()
        except (OSError, ValueError):
            continue
        if re.fullmatch(r"[0-9.]+", text):
            return text
    return ""


def main(args: list[str], folder: Path | None = None) -> None:
    if sys.platform == "win32":
        raise ServiceError("celltide service 只用于 Linux 服务器；Windows 请直接用 celltide server")
    command, rest = (args[0], args[1:]) if args else ("up", [])
    service = Service(folder)
    if command in ("-h", "--help", "help"):
        print(USAGE)
    elif command == "up":
        service.up(rest)
    elif command == "install":
        service.install(rest)
    elif command == "run":
        service.run(rest)
    elif command == "port":
        service.port(rest)
    elif command == "config":
        service.check_config()
    elif command in ("start", "stop", "restart", "status", "logs"):
        service.control(command)
    elif command == "uninstall":
        service.uninstall()
    else:
        raise ServiceError(f"未知命令：{command}（运行 {SELF} help 查看用法）")
