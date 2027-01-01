"""`celltide game` stops its server when the client ends, whatever ended it.

A server left behind keeps the ports, and the next start fails. Python is
replaced here by a script that only sleeps, so no world is really started.
"""
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import celltide.__main__ as cli  # noqa: E402


def play(fake: str, client) -> list:
    """Runs game() with `fake` as Python and `client` as the client; returns the server processes."""
    started = []
    real = subprocess.Popen
    wait = time.sleep

    def record(*args, **kwargs):
        started.append(real(*args, **kwargs))
        return started[-1]

    with patch.object(sys, "executable", fake), patch.object(subprocess, "Popen", record), \
            patch.object(time, "sleep", lambda seconds: wait(0.5)), patch.object(cli, "run", client):
        try:
            cli.game(["--no-browser"])
        except SystemExit as stopped:
            started.append(stopped)
    return started


def main() -> None:
    if sys.platform == "win32":
        print("GAME TEST SKIPPED (the stand-in for Python is a shell script)")
        return
    with tempfile.TemporaryDirectory() as folder:
        sleeper = Path(folder) / "python"
        sleeper.write_text("#!/bin/sh\nexec sleep 60\n", encoding="utf-8")
        sleeper.chmod(0o755)
        quitter = Path(folder) / "quitter"
        quitter.write_text("#!/bin/sh\nexit 4\n", encoding="utf-8")
        quitter.chmod(0o755)

        asked = []
        server, = play(str(sleeper), lambda role, given: asked.append((role, given)))
        assert asked == [("client", ["--no-browser"])], asked
        assert server.poll() is not None, "the server outlived the game"

        def cancelled(role, given):
            raise KeyboardInterrupt

        server, = play(str(sleeper), cancelled)
        assert server.poll() is not None, "Ctrl+C left the server behind"

        def broken(role, given):
            raise RuntimeError("client crashed")

        try:
            play(str(sleeper), broken)
        except RuntimeError:
            pass
        else:
            raise AssertionError("a crash of the client was hidden")

        asked.clear()
        server, stopped = play(str(quitter), lambda role, given: asked.append(role))
        assert not asked, "the client started although the server had stopped"
        assert isinstance(stopped, SystemExit) and "4" in str(stopped), stopped
    print("GAME TEST PASSED")


if __name__ == "__main__":
    main()
