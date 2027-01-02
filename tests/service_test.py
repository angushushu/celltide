"""`celltide service`: settings file edits, the systemd unit and the checks before anything is installed."""
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from shared.output import print_any_text  # noqa: E402
from celltide import service  # noqa: E402

print_any_text()


def fails(call, *arguments, expect: str) -> None:
    try:
        call(*arguments)
    except SystemExit as stopped:
        assert expect in str(stopped), stopped
    else:
        raise AssertionError(f"no error for {arguments}")


def test_settings_are_read_and_written_in_place():
    with tempfile.TemporaryDirectory() as folder:
        props = Path(folder) / "server.properties"
        assert service.game_port(props) == 8765 and service.web_port(props) == 8080, "defaults without a file"
        props.write_text("# ports\nserver-port = 7000\nweb-port=\nserver-ip=0.0.0.0\n", encoding="utf-8")
        assert service.game_port(props) == 7000
        assert service.web_port(props) == 8080, "an empty port means the default"
        service.set_setting(props, "server-port", "25565")
        service.set_setting(props, "web-port", "9000")
        assert props.read_text(encoding="utf-8").splitlines() == \
            ["# ports", "server-port=25565", "web-port=9000", "server-ip=0.0.0.0"]
        assert service.setting(props, "server-ip") == "0.0.0.0"
        service.set_setting(props, "new-key", "1")
        assert service.setting(props, "new-key") == "1" and service.game_port(props) == 25565


def test_ports_must_be_real_ports():
    assert service.valid_port("1") == 1 and service.valid_port("65535") == 65535
    for bad in ("0", "65536", "-1", "80a", ""):
        fails(service.valid_port, bad, expect="端口")
    assert service.parse_ports(["--port", "9000", "--web-port", "9001"]) == (9000, 9001)
    assert service.parse_ports([]) == (0, 0)
    fails(service.parse_ports, ["--bogus"], expect="未知参数")
    fails(service.parse_ports, ["--port"], expect="未知参数")


def test_the_unit_runs_celltide_from_this_folder():
    unit = service.render_unit("alice", "/srv/my world", "/srv/my world/venv/bin/python",
                               "/srv/my world/server.properties")
    assert "User=alice\nWorkingDirectory=/srv/my world\n" in unit
    assert 'ExecStart="/srv/my world/venv/bin/python" -m celltide server --config "/srv/my world/server.properties"' in unit
    assert "Restart=on-failure" in unit and "WantedBy=multi-user.target" in unit
    escaped = service.render_unit("alice", "/srv/100%dir", '/srv/py"1', "/srv/100%dir/server.properties")
    assert "WorkingDirectory=/srv/100%%dir\n" in escaped
    assert r'ExecStart="/srv/py\"1" -m celltide server --config "/srv/100%%dir/server.properties"' in escaped


def test_up_fallback_translates_web_port_and_failed_port_rolls_back():
    from unittest.mock import patch
    with tempfile.TemporaryDirectory() as folder:
        found = service.Service(Path(folder))
        ran = []
        with patch.object(service, "has_systemd", return_value=False), \
                patch.object(found, "run", lambda args: ran.append(args)):
            found.up(["--port", "9000", "--web-port", "9001"])
        assert ran == [["--port", "9000", "--http-port", "9001"]], ran

        found.props.write_text("server-port=8765\nweb-port=8080\n", encoding="utf-8")
        with patch.object(found, "check_config", side_effect=service.ServiceError("端口冲突")):
            fails(found.port, ["8080"], expect="端口冲突")
        assert found.props.read_text(encoding="utf-8") == "server-port=8765\nweb-port=8080\n"


def test_the_server_is_started_with_this_python_and_the_folders_settings():
    with tempfile.TemporaryDirectory() as folder:
        found = service.Service(Path(folder))
        assert found.server_command("--port", "9") == [
            sys.executable, "-m", "celltide", "server", "--config", str(Path(folder).resolve() / "server.properties"),
            "--port", "9"]


def test_managing_a_service_that_is_not_installed_says_how_to_install_it():
    if sys.platform == "win32":
        return
    with tempfile.TemporaryDirectory() as folder:
        found = service.Service(Path(folder))
        found.unit = Path(folder) / "none.service"
        fails(found.control, "status", expect="celltide service install")


def test_unknown_commands_and_help():
    if sys.platform == "win32":
        fails(service.main, ["help"], expect="Linux")
        return
    fails(service.main, ["fly"], expect="celltide service help")
    service.main(["help"])


if __name__ == "__main__":
    for name, test in list(globals().items()):
        if name.startswith("test_"):
            test()
    print("SERVICE TEST PASSED")
