"""Fixtures for frontend tests.

Mirrors the docker compose setup: a real backend runs with uvicorn in a
temporary directory, and the frontend runs from a directory in which `upload/`
and `data/` are the *same* folders the backend uses (in Docker these are shared
bind mounts). The frontend reaches the backend via CELLREX_BACKEND_URL.
"""

import json
import os
import shutil
import socket
import subprocess
import sys
import time
import urllib.request
import uuid
from dataclasses import dataclass
from pathlib import Path

import pytest

REPO_DIR = Path(__file__).resolve().parents[2]
FRONTEND_DIR = REPO_DIR / "frontend"
BACKEND_DIR = REPO_DIR / "backend"
RESOURCES_DIR = BACKEND_DIR / "tests" / "resources"
SHARED_DIRS = ("upload", "data")


@dataclass
class Backend:
    url: str
    root: Path

    def seed_biofiles(self, count: int) -> None:
        base = json.loads((RESOURCES_DIR / "template_base.json").read_text())
        species = ["Human", "Rat", "Mouse"]
        devices = ["MEA", "Microscope"]
        for i in range(count):
            filecontext = {
                **base,
                "species": species[i % len(species)],
                "experimenter": [f"User{i % 4}"],
                "labDeviceType": devices[i % len(devices)],
                "date": f"2024-0{1 + i % 9}-1{i % 9}",
                # Real uploads store datetime.now().isoformat() (with microseconds);
                # mix both forms, as found in real databases.
                "creationDate": f"2024-0{1 + i % 9}-2{i % 9}T10:00:00"
                + (".613656" if i % 2 else ""),
            }
            payload = {
                "filecontext": filecontext,
                "filepath": f"seed/{uuid.uuid4().hex}.h5",
                "filesize": 1_000_000 * (i + 1),
                "filehash": uuid.uuid4().hex,
                "filetype": "h5",
            }
            request = urllib.request.Request(
                f"{self.url}/v1/biofiles/",
                data=json.dumps(payload).encode(),
                headers={"Content-Type": "application/json"},
                method="POST",
            )
            urllib.request.urlopen(request, timeout=5)


def _free_port() -> int:
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


@pytest.fixture(scope="session")
def backend(tmp_path_factory):
    root = tmp_path_factory.mktemp("cellrex")
    for name in ("upload", "config", "protocols", "sqlite", "data"):
        (root / name).mkdir()
    shutil.copy(RESOURCES_DIR / "labdata.yml", root / "config" / "labdata.yml")

    app_dir = root / "backend"
    shutil.copytree(
        BACKEND_DIR,
        app_dir,
        ignore=shutil.ignore_patterns("tests", "__pycache__", *SHARED_DIRS),
    )
    for name in ("upload", "config", "protocols", "sqlite", "data"):
        (app_dir / name).symlink_to(root / name, target_is_directory=True)

    port = _free_port()
    env = {
        **os.environ,
        "DATABASE_BACKEND": "sqlite",
        "DATABASE_BACKEND_SQLITE_FILE": str(root / "sqlite" / "test.sqlite"),
    }
    proc = subprocess.Popen(
        [sys.executable, "-m", "uvicorn", "app:app", "--port", str(port)],
        cwd=app_dir,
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
        yield Backend(url=url, root=root)
    finally:
        proc.terminate()
        proc.wait(timeout=10)
        proc.stdout.close()


@pytest.fixture(scope="session")
def frontend_dir(backend):
    """A frontend working directory with upload/ and data/ shared with the backend."""
    workdir = backend.root / "frontend"
    workdir.mkdir()
    for entry in FRONTEND_DIR.iterdir():
        if entry.name not in SHARED_DIRS and entry.name != "tests":
            (workdir / entry.name).symlink_to(entry)
    for name in SHARED_DIRS:
        (workdir / name).symlink_to(backend.root / name, target_is_directory=True)
    return workdir


@pytest.fixture(autouse=True)
def frontend_env(monkeypatch, backend, frontend_dir):
    monkeypatch.setenv("CELLREX_BACKEND_URL", backend.url)
    monkeypatch.chdir(frontend_dir)
    monkeypatch.syspath_prepend(str(frontend_dir))
    for name in list(sys.modules):
        if name.split(".")[0] in ("core", "component"):
            del sys.modules[name]
