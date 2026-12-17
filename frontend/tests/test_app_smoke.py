"""Headless smoke tests for the Streamlit frontend.

A real backend is started with uvicorn in a temporary working directory, and the
frontend is pointed at it via CELLREX_BACKEND_URL. Pages are then executed with
Streamlit's AppTest (no browser needed). Requires backend and frontend
requirements to be installed.
"""

import importlib
import os
import pkgutil
import shutil
import socket
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

import pytest

REPO_DIR = Path(__file__).resolve().parents[2]
FRONTEND_DIR = REPO_DIR / "frontend"
BACKEND_DIR = REPO_DIR / "backend"
RESOURCES_DIR = BACKEND_DIR / "tests" / "resources"

PAGES = sorted((FRONTEND_DIR / "pages").glob("*.py"))


def _free_port() -> int:
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


@pytest.fixture(scope="module")
def backend_url(tmp_path_factory):
    workdir = tmp_path_factory.mktemp("backend")
    for name in ("upload", "config", "protocols", "sqlite", "data"):
        (workdir / name).mkdir()
    shutil.copytree(
        BACKEND_DIR, workdir / "app", ignore=shutil.ignore_patterns("tests")
    )
    shutil.copy(RESOURCES_DIR / "labdata.yml", workdir / "config" / "labdata.yml")
    for name in ("upload", "config", "protocols", "sqlite", "data"):
        (workdir / "app" / name).symlink_to(workdir / name, target_is_directory=True)

    port = _free_port()
    env = {
        **os.environ,
        "DATABASE_BACKEND": "sqlite",
        "DATABASE_BACKEND_SQLITE_FILE": str(workdir / "sqlite" / "test.sqlite"),
    }
    proc = subprocess.Popen(
        [sys.executable, "-m", "uvicorn", "app:app", "--port", str(port)],
        cwd=workdir / "app",
        env=env,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
    )
    url = f"http://127.0.0.1:{port}"
    try:
        for _ in range(100):
            try:
                urllib.request.urlopen(f"{url}/v1/biofiles/check/database", timeout=1)
                break
            except OSError:
                if proc.poll() is not None:
                    pytest.fail(f"Backend exited:\n{proc.stdout.read().decode()}")
                time.sleep(0.2)
        else:
            pytest.fail("Backend did not become ready in time")
        yield url
    finally:
        proc.terminate()
        proc.wait(timeout=10)


@pytest.fixture(autouse=True)
def frontend_env(monkeypatch, backend_url):
    monkeypatch.setenv("CELLREX_BACKEND_URL", backend_url)
    monkeypatch.chdir(FRONTEND_DIR)
    monkeypatch.syspath_prepend(str(FRONTEND_DIR))
    for name in list(sys.modules):
        if name.split(".")[0] in ("core", "component"):
            del sys.modules[name]


@pytest.mark.parametrize("package", ["core", "component"])
def test_frontend_modules_import(package):
    for module in pkgutil.iter_modules([str(FRONTEND_DIR / package)]):
        importlib.import_module(f"{package}.{module.name}")


@pytest.mark.parametrize(
    "script", [FRONTEND_DIR / "Welcome.py", *PAGES], ids=lambda p: p.stem
)
def test_page_renders_without_exception(script):
    from streamlit.testing.v1 import AppTest

    at = AppTest.from_file(str(script), default_timeout=60)
    at.run()

    assert not at.exception, [e.value for e in at.exception]
