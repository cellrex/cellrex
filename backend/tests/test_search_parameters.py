"""Search values must be treated as data, not as SQL.

Before values were bound as parameters, a name containing an apostrophe
crashed the search (HTTP 500), and crafted values changed the query.
"""

import pytest

API = "/v1"


@pytest.fixture
def seeded(client, filecontext):
    # the database is shared by the whole session: add the records only once
    if client.get(f"{API}/biofiles/path/search/obrien.h5").status_code == 200:
        return

    def add(name, **changes):
        response = client.post(
            f"{API}/biofiles/",
            json={
                "filecontext": {**filecontext, **changes},
                "filepath": f"search/{name}.h5",
                "filesize": 1,
                "filehash": f"hash-{name}",
                "filetype": "h5",
            },
        )
        assert response.status_code == 201, response.text

    add("obrien", experimenter=["O'Brien"], experimentName="exp_O'Brien's test")
    add("plain", experimenter=["Plain"], experimentName="exp_plain")


def _search(client, body):
    return client.post(f"{API}/biofiles/search", json=body)


@pytest.mark.usefixtures("seeded")
@pytest.mark.parametrize(
    "body",
    [
        {"experimenter": ["O'Brien"]},
        {"experimentName": "O'Brien's"},
        {"experimenter": ["O'Brien"], "date_from": "2000-01-01"},
    ],
    ids=["list-value", "like-value", "combined"],
)
def test_values_with_quotes_are_found(client, body):
    response = _search(client, body)
    assert response.status_code == 200, response.text
    assert [item["filepath"] for item in response.json()["items"]] == [
        "search/obrien.h5"
    ]


@pytest.mark.usefixtures("seeded")
@pytest.mark.parametrize(
    "body",
    [
        {"experimenter": ["nobody') OR 1=1 OR json_each.value IN ('x"]},
        {"experimentName": "zzz%' OR '1'='1"},
        {"date_from": "2999-01-01' OR '1'='1"},
        {"experimenter": ["x'); DROP TABLE biofiles; --"]},
    ],
    ids=["tautology", "like-tautology", "date-tautology", "stacked"],
)
def test_injected_sql_is_only_a_value(client, body):
    response = _search(client, body)
    assert response.status_code == 404, response.text
    assert client.get(f"{API}/biofiles/all").json()["total"] >= 2


def test_search_by_protocol(client, filecontext):
    for name, protocols in [
        ("proto_a", ["Protocol A"]),
        ("proto_ab", ["Protocol A", "B"]),
    ]:
        client.post(
            f"{API}/biofiles/",
            json={
                "filecontext": {**filecontext, "protocolNames": protocols},
                "filepath": f"search/{name}.h5",
                "filesize": 1,
                "filehash": f"hash-{name}",
                "filetype": "h5",
            },
        )
    response = _search(client, {"protocolNames": ["B"]})
    assert response.status_code == 200, response.text
    assert [item["filepath"] for item in response.json()["items"]] == [
        "search/proto_ab.h5"
    ]
