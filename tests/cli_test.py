"""The `celltide` command: settings files in the current folder, without being asked."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from celltide.__main__ import arguments


def test_each_role_reads_its_settings_file():
    assert arguments("server", []) == ["--config", "server.properties"]
    assert arguments("client", [])[:2] == ["--config", "client.properties"]


def test_a_given_settings_file_wins():
    for given in (["--config", "my.properties"], ["--config=my.properties"]):
        assert arguments("server", given) == given


def test_the_client_opens_its_page():
    assert "--open-browser" in arguments("client", [])
    assert "--open-browser" not in arguments("client", ["--no-browser"])
    assert "--no-browser" not in arguments("client", ["--no-browser"])
    assert arguments("client", ["--open-browser"]).count("--open-browser") == 1
    assert "--open-browser" not in arguments("client", ["--headless"])
    assert "--open-browser" not in arguments("server", [])


def test_an_agent_command_keeps_its_own_arguments():
    given = ["--headless", "--agent", "bot", "--config", "bot.cfg", "--no-browser"]
    found = arguments("client", given)
    assert found[-4:] == ["bot", "--config", "bot.cfg", "--no-browser"], found
    assert found[:2] == ["--config", "client.properties"] and "--open-browser" not in found


def test_it_does_not_change_what_it_was_given():
    given = ["--no-browser"]
    arguments("client", given)
    assert given == ["--no-browser"]


if __name__ == "__main__":
    for name, test in list(globals().items()):
        if name.startswith("test_"):
            test()
    print("CLI TEST PASSED")
