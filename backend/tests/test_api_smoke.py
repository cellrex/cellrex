"""Smoke tests for the CellRex REST API.

These are deliberately coarse: they exercise each endpoint once against a
temporary SQLite database so that dependency upgrades (FastAPI, Pydantic,
SQLAlchemy, Starlette, ...) that break request handling are caught in CI.
"""

import json
import uuid

API = "/v1"


def _new_path():
    return f"Human/Primary/Cardio/smoke/{uuid.uuid4().hex}.h5"


def test_root_redirects_to_v1(client):
    response = client.get("/", follow_redirects=False)
    assert response.status_code in (302, 307)
    assert response.headers["location"].endswith("/v1")


def test_v1_root(client):
    response = client.get(f"{API}/")
    assert response.status_code == 200
    assert "CellRex" in response.json()["message"]


def test_openapi_schema_builds(client):
    response = client.get(f"{API}/openapi.json")
    assert response.status_code == 200
    assert "/biofiles/all" in response.json()["paths"]


def test_database_check(client):
    response = client.get(f"{API}/biofiles/check/database")
    assert response.status_code == 200
    assert response.json()["data"]["status"] is True


def test_static_labdata_is_served(client):
    response = client.get("/static/labdata_dummy.yml")
    assert response.status_code == 200


def test_biofile_crud_roundtrip(client, make_biofile):
    filepath = _new_path()
    biofile = make_biofile(filepath, filehash="hash-crud")

    created = client.post(f"{API}/biofiles/", json=biofile)
    assert created.status_code == 201, created.text
    biofile_id = created.json()["data"]["id"]

    fetched = client.get(f"{API}/biofiles/id/{biofile_id}")
    assert fetched.status_code == 200, fetched.text
    assert fetched.json()["filepath"] == filepath
    assert fetched.json()["filecontext"]["species"] == "Human"

    by_path = client.get(f"{API}/biofiles/path/{filepath}")
    assert by_path.status_code == 200, by_path.text

    by_hash = client.get(f"{API}/biofiles/hash/hash-crud")
    assert by_hash.status_code == 200, by_hash.text

    biofile["filesize"] = 999
    updated = client.put(f"{API}/biofiles/id/{biofile_id}", json=biofile)
    assert updated.status_code == 202, updated.text

    deleted = client.delete(f"{API}/biofiles/id/{biofile_id}")
    assert deleted.status_code == 200, deleted.text

    missing = client.get(f"{API}/biofiles/id/{biofile_id}")
    assert missing.status_code == 404


def test_list_and_search(client, make_biofile):
    for _ in range(3):
        response = client.post(f"{API}/biofiles/", json=make_biofile(_new_path()))
        assert response.status_code == 201, response.text

    listed = client.get(f"{API}/biofiles/all", params={"offset": 0, "limit": 2})
    assert listed.status_code == 200, listed.text
    body = listed.json()
    assert body["total"] >= 3
    assert len(body["items"]) == 2

    found = client.post(f"{API}/biofiles/search", json={"species": ["Human"]})
    assert found.status_code == 200, found.text
    assert found.json()["total"] >= 3

    not_found = client.post(f"{API}/biofiles/search", json={"species": ["Unicorn"]})
    assert not_found.status_code == 404


def test_invalid_biofile_is_rejected(client):
    response = client.post(f"{API}/biofiles/", json={"unexpected": "field"})
    assert response.status_code == 422


def test_create_filepath(client, filecontext):
    response = client.post(
        f"{API}/biofiles/filepath", json={"experiment_data": filecontext}
    )
    assert response.status_code == 200, response.text
    assert "Human" in str(response.json())


def test_filemanagement_upload_folder(client, upload_file):
    listing = client.get(f"{API}/filemanagement/filelist/upload")
    assert listing.status_code == 200, listing.text
    assert upload_file.name in str(listing.json())

    exists = client.get(f"{API}/filemanagement/exists/upload/{upload_file.name}")
    assert exists.status_code == 200, exists.text

    size = client.get(f"{API}/filemanagement/filesize/upload/{upload_file.name}")
    assert size.status_code == 200, size.text


def test_unknown_ids_and_keys_return_404(client):
    for path in (
        "/biofiles/id/does-not-exist",
        "/biofiles/id/999999999",
        "/biofiles/path/does/not/exist.h5",
        "/biofiles/hash/does-not-exist",
    ):
        response = client.get(f"{API}{path}")
        assert response.status_code == 404, (path, response.text)
        assert response.json()["detail"]["code"] == 404

    response = client.delete(f"{API}/biofiles/id/does-not-exist")
    assert response.status_code == 404


def test_invalid_pagination_is_rejected(client):
    response = client.get(f"{API}/biofiles/all", params={"limit": 0})
    assert response.status_code == 422


def test_offset_beyond_total_is_bad_request(client, make_biofile):
    client.post(f"{API}/biofiles/", json=make_biofile(_new_path()))
    response = client.get(f"{API}/biofiles/all", params={"offset": 10_000_000})
    assert response.status_code == 400


def test_upsert_on_same_filepath(client, make_biofile):
    filepath = _new_path()
    first = client.post(f"{API}/biofiles/", json=make_biofile(filepath, "h1"))
    second = client.post(f"{API}/biofiles/", json=make_biofile(filepath, "h2"))
    assert first.status_code == second.status_code == 201

    matches = client.get(f"{API}/biofiles/path/{filepath}").json()
    assert len(matches) == 1
    assert matches[0]["filehash"] == "h2"


def test_move_file_with_metadata(client, workdir, filecontext):
    src = workdir / "upload"
    (src / "to_move.h5").write_bytes(b"\0" * 1024)
    dst = workdir / "data" / "Human" / "moved"

    response = client.post(
        f"{API}/filemanagement/move",
        json={
            "filename": "to_move.h5",
            "srcpath": str(src),
            "dstpath": str(dst),
            "filecontext": filecontext,
        },
    )

    assert response.status_code == 200, response.text
    assert not (src / "to_move.h5").exists()
    assert (dst / "to_move.h5").stat().st_size == 1024
    metadata = json.loads((dst / "to_move.h5.json").read_text())
    assert metadata["species"] == "Human"


def test_move_missing_file_returns_500(client, workdir, filecontext):
    response = client.post(
        f"{API}/filemanagement/move",
        json={
            "filename": "does_not_exist.h5",
            "srcpath": str(workdir / "upload"),
            "dstpath": str(workdir / "data" / "nowhere"),
            "filecontext": filecontext,
        },
    )
    assert response.status_code == 500
