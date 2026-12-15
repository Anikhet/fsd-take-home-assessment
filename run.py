"""Start the Event Sync Service: python3 run.py

Installs what is missing, builds the page, and serves everything on one port.
"python3 run.py test" runs every check instead: lint, types, tests, and the page build.
Uses only the standard library, and runs on older Pythons so that it can find a newer one.
"""

import os
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
BACKEND = ROOT / "backend"
FRONTEND = ROOT / "frontend"
VENV = BACKEND / ".venv"
VENV_PYTHON = VENV / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
MIN_PYTHON = (3, 12)


def run(*command, cwd):
    result = subprocess.run([str(part) for part in command], cwd=str(cwd))
    if result.returncode:
        sys.exit("\nThis step failed: " + " ".join(str(part) for part in command))


def find_python():
    if sys.version_info >= MIN_PYTHON:
        return sys.executable
    for minor in range(MIN_PYTHON[1], 20):
        found = shutil.which(f"python3.{minor}")
        if found:
            return found
    sys.exit(f"Python {MIN_PYTHON[0]}.{MIN_PYTHON[1]} or later is required. This is {sys.version.split()[0]}.")


def install_backend(requirements):
    if not VENV_PYTHON.exists():
        run(find_python(), "-m", "venv", VENV, cwd=BACKEND)
    run(VENV_PYTHON, "-m", "pip", "install", "-q", "--disable-pip-version-check", "-r", requirements, cwd=BACKEND)


def install_frontend():
    npm = shutil.which("npm")
    if npm is None:
        sys.exit("Node.js is required to build the page. Install version 22 (22.12 or later) or 24.")
    # npm writes this file when an install finishes, so a newer lockfile means an install is needed.
    installed = FRONTEND / "node_modules" / ".package-lock.json"
    if not installed.exists() or installed.stat().st_mtime < (FRONTEND / "package-lock.json").stat().st_mtime:
        run(npm, "ci", "--no-audit", "--no-fund", "--engine-strict", cwd=FRONTEND)
    return npm


def main():
    if sys.argv[1:] == ["test"]:
        install_backend("requirements-dev.txt")
        npm = install_frontend()
        run(VENV_PYTHON, "-m", "ruff", "check", ".", cwd=BACKEND)
        run(VENV_PYTHON, "-m", "ruff", "format", "--check", ".", cwd=BACKEND)
        run(VENV_PYTHON, "-m", "mypy", cwd=BACKEND)
        run(VENV_PYTHON, "-m", "pytest", "-q", cwd=BACKEND)
        run(npm, "test", cwd=FRONTEND)
        run(npm, "run", "build", cwd=FRONTEND)
        return
    install_backend("requirements.txt")
    run(install_frontend(), "run", "build", cwd=FRONTEND)
    port = os.environ.get("PORT", "8000")
    print(f"\nOpen http://127.0.0.1:{port} (press Ctrl+C to stop)\n", flush=True)
    try:
        run(VENV_PYTHON, "-m", "uvicorn", "--factory", "app.main:create_app", "--port", port, cwd=BACKEND)
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
