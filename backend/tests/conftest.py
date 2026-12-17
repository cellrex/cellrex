"""Shared fixtures for backend tests.

The backend resolves `upload/`, `config/`, `protocols/` and `static/` relative to
the working directory and reads its database location from the environment at
import time (as in the Docker image). The `client` fixture recreates that layout
in a temporary directory so tests never touch real data.
"""

import json
import os
import sys
from pathlib import Path

import pytest

BACKEND_DIR = Path(__file__).resolve().parents[1]
RESOURCES_DIR = Path(__file__).resolve().parent / "resources"


@pytest.fixture(scope="session")
def workdir(tmp_path_factory):
    root = tmp_path_factory.mktemp("cellrex")
    for name in ("upload", "config", "protocols", "sqlite", "data"):
        (root / name).mkdir()
    (root / "static").symlink_to(BACKEND_DIR / "static", target_is_directory=True)
    (root / "config" / "labdata.yml").write_text(
        (RESOURCES_DIR / "labdata.yml").read_text()
    )
    return root


@pytest.fixture(scope="session")
def client(workdir):
    from fastapi.testclient import TestClient

    mp = pytest.MonkeyPatch()
    mp.chdir(workdir)
    mp.setenv("DATABASE_BACKEND", "sqlite")
    mp.setenv("DATABASE_BACKEND_SQLITE_FILE", str(workdir / "sqlite" / "test.sqlite"))
    mp.syspath_prepend(str(BACKEND_DIR))

    import app as backend_app

    with TestClient(backend_app.app) as test_client:
        yield test_client

    mp.undo()
    sys.modules.pop("app", None)


@pytest.fixture
def filecontext():
    return json.loads((RESOURCES_DIR / "template_base.json").read_text())


@pytest.fixture
def make_biofile(filecontext):
    def _make(filepath: str, filehash: str = "abc123"):
        return {
            "filecontext": filecontext,
            "filepath": filepath,
            "filesize": 1234,
            "filehash": filehash,
            "filetype": "h5",
        }

    return _make


@pytest.fixture
def upload_file(workdir):
    path = workdir / "upload" / "smoke_test.txt"
    path.write_text("cellrex smoke test")
    yield path
    if path.exists():
        os.remove(path)
