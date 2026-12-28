"""Pack the npm package, install it away from the checkout and play, ports set only in the settings files.

The first run builds the package's Python environment and downloads numpy and websockets.
"""
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tests"))
from packaging_test import play_with_settings_files  # noqa: E402


def stop(process):
    """npm's command is a shell shim around node around Python: stop all of them."""
    if os.name == "nt":
        subprocess.run(["taskkill", "/PID", str(process.pid), "/T", "/F"], capture_output=True)
    else:
        os.killpg(process.pid, 15)
    process.wait(timeout=20)


def main():
    npm = shutil.which("npm")
    assert npm, "npm is needed for this test"
    with tempfile.TemporaryDirectory(prefix="celltide-npm-", ignore_cleanup_errors=True) as directory:
        root = Path(directory)
        subprocess.run([npm, "pack", "--pack-destination", str(root)], cwd=ROOT, check=True, capture_output=True)
        tarball, = root.glob("celltide-*.tgz")
        subprocess.run([npm, "install", "--global", "--prefix", str(root / "prefix"), str(tarball)],
                       cwd=root, check=True, capture_output=True)
        command = str(root / "prefix" / "celltide.cmd" if os.name == "nt" else root / "prefix" / "bin" / "celltide")
        env = {**os.environ, "CELLTIDE_HOME": str(root / "home"), "PYTHONUNBUFFERED": "1"}
        env.pop("PYTHONPATH", None)
        run = root / "world"
        run.mkdir()
        version = subprocess.check_output([command, "--version"], cwd=run, env=env, text=True).strip()
        assert version == json.loads((ROOT / "package.json").read_text(encoding="utf-8"))["version"], version
        # The first real command prepares Python.
        first = subprocess.run([command, "contract"], cwd=run, env=env, capture_output=True, check=True, timeout=600)
        assert json.loads(first.stdout)["contract_version"], "setup messages must not mix into the output"
        play_with_settings_files([command], run, env, stop, ports=(19880, 19881, 19882))
        print("NPM PACKAGE TEST PASSED")


if __name__ == "__main__":
    main()
