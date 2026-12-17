"""Tests for POST /biofiles/filepath, which derives the storage folder of an
upload from its metadata:

    species/origin/organType/cellType/experimentName/influences/sampleID/age/labDevice

Ported from an earlier test of a frontend copy of this logic; the frontend
now calls this endpoint.
"""

import pytest

API = "/v1"
EXPERIMENT = "exp_2024-04-23_ADau-AHes_mea-lsd-neuron"


def _filepath(client, filecontext, key_order=None):
    body = {"experiment_data": filecontext}
    if key_order is not None:
        body["key_order"] = key_order
    return client.post(f"{API}/biofiles/filepath", json=body)


def _path(client, filecontext, key_order=None) -> str:
    response = _filepath(client, filecontext, key_order)
    assert response.status_code == 200, response.text
    return response.json()["data"]["experiment_path"]


def test_full_path_from_template(client, filecontext):
    assert _path(client, filecontext) == (
        f"Human/Primary/Cardio/Cardiospheres/{EXPERIMENT}"
        "/Control_Bicuculline/sID1/DAP3/MEA_1-MultiWell"
    )


@pytest.mark.parametrize("species", ["Human", "Rat", "Mouse", "Fish", "Chicken"])
@pytest.mark.parametrize("origin", ["Primary", "iPSC"])
@pytest.mark.parametrize("organType", ["Cardio", "Neuro"])
def test_subject_specification(client, filecontext, species, origin, organType):
    filecontext.update(species=species, origin=origin, organType=organType)
    assert _path(client, filecontext).startswith(
        f"{species}/{origin}/{organType}/Cardiospheres/{EXPERIMENT}/"
    )


def test_partial_key_order_as_used_by_upload_page(client, filecontext):
    key_order = ["species", "origin", "organType", "cellType"]
    assert _path(client, filecontext, key_order) == "Human/Primary/Cardio/Cardiospheres"


@pytest.mark.parametrize(
    "influence_groups, expected",
    [
        ({}, ""),
        ({"influenceGroup1": {"control": {"name": "Control"}}}, "Control"),
        (
            {
                "influenceGroup1": {
                    "control": {"name": "Control"},
                    "pharmacology": {"name": "Bicuculline"},
                }
            },
            "Control_Bicuculline",
        ),
        (
            {
                "influenceGroup1": {"control": {"name": "Control"}},
                "influenceGroup2": {"pharmacology": {"name": "Bicuculline"}},
            },
            "Control_Bicuculline",
        ),
        (
            {
                "influenceGroup1": {
                    "control": {"name": "Control"},
                    "radiation": {"name": "X-Ray"},
                },
                "influenceGroup2": {
                    "pharmacology": {"name": "Bicuculline"},
                    "control": {"name": "Control"},
                },
            },
            "Control_X-Ray_Bicuculline",
        ),
    ],
    ids=["none", "one", "two-in-one-group", "two-groups", "deduplicated"],
)
def test_influence_groups(client, filecontext, influence_groups, expected):
    filecontext["influenceGroups"] = influence_groups
    middle = f"/{expected}/" if expected else "/"
    assert f"{EXPERIMENT}{middle}sID1/" in _path(client, filecontext)


@pytest.mark.parametrize(
    "div, dap, expected",
    [(None, 3, "DAP3"), (4, None, "DIV4"), (4, 3, "DAP3"), (None, None, "ageNone")],
)
def test_age_folder(client, filecontext, div, dap, expected):
    filecontext.update(ageDIV=div, ageDAP=dap)
    assert f"/sID1/{expected}/MEA_1-MultiWell" in _path(client, filecontext)


def test_unrelated_fields_do_not_affect_path(client, filecontext):
    original = _path(client, filecontext)
    filecontext.update(notes="changed", keywords=["other"], cellID="123", smiley=1)
    assert _path(client, filecontext) == original


@pytest.mark.parametrize(
    "key",
    [
        "species",
        "origin",
        "organType",
        "cellType",
        "experimentName",
        "influenceGroups",
        "sampleID",
        "labDevice",
    ],
)
def test_missing_path_field_is_rejected(client, filecontext, key):
    del filecontext[key]
    response = _filepath(client, filecontext)
    assert response.status_code == 400, response.text
