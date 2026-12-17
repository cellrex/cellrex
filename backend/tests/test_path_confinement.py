"""Paths handled by the API must stay inside the data/ and upload/ folders.

The API has no authentication, and paths arrive straight from requests (and,
via the MCP server, potentially from an LLM agent), so traversal attempts
must be rejected rather than executed.
"""

import pytest

API = "/v1"

OUTSIDE = [
    "../",
    "../../etc/passwd",
    "/etc/passwd",
    "sqlite",
    "data/../sqlite",
    "upload/../../",
]


@pytest.mark.parametrize("path", OUTSIDE)
@pytest.mark.parametrize("endpoint", ["exists", "list", "filesize"])
def test_read_endpoints_reject_paths_outside_roots(client, endpoint, path):
    response = client.get(f"{API}/filemanagement/{endpoint}/{path}")
    assert response.status_code in (400, 404), response.text
    # 404 only from routing (e.g. empty path), never from a real lookup outside
    if response.status_code == 404:
        assert "outside" not in response.text


@pytest.mark.parametrize("path", ["/etc/passwd", "sqlite", "data/../sqlite"])
def test_exists_outside_roots_is_rejected_not_answered(client, path):
    response = client.get(f"{API}/filemanagement/exists/{path}")
    assert response.status_code == 400, response.text
    assert "outside" in response.json()["detail"]


def test_read_endpoints_accept_paths_inside_roots(client, workdir):
    (workdir / "data" / "inside").mkdir(exist_ok=True)
    (workdir / "upload" / "inside.txt").write_text("x")
    assert client.get(f"{API}/filemanagement/exists/data/inside").status_code == 200
    assert client.get(f"{API}/filemanagement/list/data").status_code == 200
    assert (
        client.get(f"{API}/filemanagement/filesize/upload/inside.txt").status_code
        == 200
    )


@pytest.mark.parametrize(
    "overrides",
    [
        {"dstpath": "sqlite"},
        {"dstpath": "/tmp/evil"},
        {"dstpath": "data/../../evil"},
        {"srcpath": "sqlite"},
        {"filename": "../sqlite/test.sqlite"},
    ],
    ids=lambda o: f"{next(iter(o))}={next(iter(o.values()))}",
)
def test_move_rejects_paths_outside_roots(client, workdir, filecontext, overrides):
    (workdir / "upload" / "victim.h5").write_bytes(b"x")
    body = {
        "filename": "victim.h5",
        "srcpath": "upload",
        "dstpath": "data/ok",
        "filecontext": filecontext,
        **overrides,
    }
    response = client.post(f"{API}/filemanagement/move", json=body)
    assert response.status_code == 400, response.text
    assert (workdir / "upload" / "victim.h5").exists()
    assert (workdir / "sqlite" / "test.sqlite").exists()


@pytest.mark.parametrize(
    "experiment_name", ["../../evil", "/etc/evil", "a/../../../evil"]
)
def test_create_filepath_rejects_traversal(client, filecontext, experiment_name):
    filecontext["experimentName"] = experiment_name
    response = client.post(
        f"{API}/biofiles/filepath", json={"experiment_data": filecontext}
    )
    assert response.status_code == 400, response.text


def test_move_with_relative_paths_as_sent_by_frontend(client, workdir, filecontext):
    (workdir / "upload" / "frontend_style.h5").write_bytes(b"x" * 10)
    response = client.post(
        f"{API}/filemanagement/move",
        json={
            "filename": "frontend_style.h5",
            "srcpath": "upload",
            "dstpath": "data/Human/Primary/exp_x/sID1",
            "filecontext": filecontext,
        },
    )
    assert response.status_code == 200, response.text
    moved = workdir / "data" / "Human" / "Primary" / "exp_x" / "sID1"
    assert (moved / "frontend_style.h5").exists()
    assert (moved / "frontend_style.h5.json").exists()
