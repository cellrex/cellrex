"""Headless smoke tests for the Streamlit frontend.

Pages are executed with Streamlit's AppTest (no browser needed) against a real
backend; see conftest.py. Requires backend and frontend requirements.
"""

import importlib
import pkgutil
from pathlib import Path

import pytest

FRONTEND_DIR = Path(__file__).resolve().parents[1]

PAGES = sorted((FRONTEND_DIR / "pages").glob("*.py"))
SCRIPTS = [FRONTEND_DIR / "Welcome.py", *PAGES]


def _page(name: str):
    return next(p for p in PAGES if name in p.name)


def _run(script):
    from streamlit.testing.v1 import AppTest

    at = AppTest.from_file(str(script), default_timeout=60)
    at.run()
    return at


def _assert_clean(at):
    assert not at.exception, [e.value for e in at.exception]
    # Streamlit reports deprecated/removed API usage as in-app warnings;
    # fail on them so upgrades don't silently degrade the UI.
    deprecations = [
        w.value for w in at.warning if "deprecated" in w.value or "removed" in w.value
    ]
    assert not deprecations, deprecations


@pytest.mark.parametrize("package", ["core", "component"])
def test_frontend_modules_import(package):
    for module in pkgutil.iter_modules([str(FRONTEND_DIR / package)]):
        importlib.import_module(f"{package}.{module.name}")


@pytest.mark.parametrize("script", SCRIPTS, ids=lambda p: p.stem)
def test_page_renders_without_exception(script):
    _assert_clean(_run(script))


def test_upload_page_lists_files_from_upload_folder(backend):
    (backend.root / "upload" / "recording_001.h5").write_bytes(b"\0" * 128)

    at = _run(_page("Upload"))

    _assert_clean(at)
    assert not [e.value for e in at.error if "Upload folder" in e.value]
    assert "recording_001.h5" in str([s.options for s in at.selectbox])


def test_dashboard_renders_charts_with_data(backend):
    backend.seed_biofiles(12)

    at = _run(_page("Dashboard"))

    _assert_clean(at)
    metrics = {m.label: m.value for m in at.metric}
    assert int(metrics["Total count"]) >= 12
    assert len(at.get("plotly_chart")) == 6


def test_search_page_renders_with_data(backend):
    backend.seed_biofiles(3)

    at = _run(_page("Search"))

    _assert_clean(at)
