import json

import pytest

from addok import ds
from addok.autocomplete import create_edge_ngrams, index_edge_ngrams
from addok.batch import process_documents
from addok.db import DB


def index_document(doc):
    process_documents(json.dumps(doc))


def deindex_document(_id):
    process_documents(json.dumps({"_id": _id, "_action": "delete"}))


def count_keys():
    """Helper method to return the number of keys in the test database."""
    try:
        return DB.info()["db14"]["keys"]
    except KeyError:
        return 0


def test_index_edge_ngrams():
    before = count_keys()
    index_edge_ngrams(DB, "street")
    after = count_keys()
    assert after - before == 3
    assert DB.smembers("n|str") == set([b"street"])
    assert DB.smembers("n|stre") == set([b"street"])
    assert DB.smembers("n|stree") == set([b"street"])


DOC = {
    "id": "xxxx",
    "_id": "yyyy",
    "type": "street",
    "name": "rue des Lilas",
    "city": "Andrésy",
    "lat": "48.32545",
    "lon": "2.2565",
    "housenumbers": {"1": {"lat": "48.325451", "lon": "2.25651"}},
}


def test_index_document():
    index_document(DOC.copy())
    assert ds._DB.exists("d|yyyy")
    assert ds._DB.type("d|yyyy") == b"string"
    assert DB.exists("w|rue")
    assert b"d|yyyy" in DB.zrange("w|rue", 0, -1)
    assert DB.exists("w|des")
    assert DB.exists("w|lilas")
    assert DB.exists("w|andresy")
    assert DB.exists("p|rue")
    assert DB.exists("p|des")
    assert DB.exists("p|lilas")
    assert DB.exists("p|andresy")
    assert b"lilas" in DB.smembers("p|andresy")
    assert b"andresy" in DB.smembers("p|lilas")
    assert DB.exists("g|u09dgm7")
    assert b"d|yyyy" in DB.smembers("g|u09dgm7")
    assert b"d|yyyy" in DB.smembers("g|u09dgm")
    assert b"d|yyyy" in DB.smembers("g|u09dg")
    assert b"d|yyyy" in DB.smembers("g|u09d")
    assert DB.exists("n|lil")
    assert DB.exists("n|lila")
    assert DB.exists("n|and")
    assert b"andresy" in DB.smembers("n|and")
    assert DB.exists("n|andr")
    assert b"andresy" in DB.smembers("n|andr")
    assert DB.exists("n|andre")
    assert b"andresy" in DB.smembers("n|andre")
    assert DB.exists("n|andres")
    assert b"andresy" in DB.smembers("n|andres")
    assert b"lilas" in DB.smembers("n|lil")
    assert DB.exists("f|type|street")
    assert b"d|yyyy" in DB.smembers("f|type|street")
    assert DB.exists("f|type|housenumber")
    assert b"d|yyyy" in DB.smembers("f|type|housenumber")
    assert len(DB.keys()) == 20
    assert len(ds._DB.keys()) == 1


def test_index_document_without_explicit_id():
    doc = DOC.copy()
    del doc["_id"]
    index_document(doc)
    assert ds._DB.exists("d|jR")
    assert ds._DB.type("d|jR") == b"string"
    assert DB.exists("w|rue")


def test_deindex_document_should_deindex():
    index_document(DOC.copy())
    deindex_document(DOC["_id"])
    assert not ds._DB.exists("d|xxxx")
    assert not ds._DB.exists("d|yyyy")
    assert not DB.exists("w|de")
    assert not DB.exists("w|lilas")
    assert not DB.exists("w|1")  # Housenumber.
    assert not DB.exists("p|rue")
    assert not DB.exists("p|des")
    assert not DB.exists("p|lilas")
    assert not DB.exists("p|1")
    assert not DB.exists("g|u09dgm7")
    assert not DB.exists("n|lil")
    assert not DB.exists("n|and")
    assert not DB.exists("n|andr")
    assert not DB.exists("n|andre")
    assert not DB.exists("n|andres")
    assert not DB.exists("f|type|street")
    assert len(DB.keys()) == 0
    assert len(ds._DB.keys()) == 0


def test_deindex_document_should_not_affect_other_docs():
    DOC2 = {
        "id": "xxxx2",
        "_id": "yyyy2",
        "type": "street",
        "name": "rue des Lilas",
        "city": "Paris",
        "lat": "49.32545",
        "lon": "4.2565",
        "housenumbers": {
            "1": {"lat": "48.325451", "lon": "2.25651"}  # Same geohash as DOC.
        },
    }
    DOC1 = json.loads(json.dumps(DOC))  # deepcopy.
    # Add new housenumber so we can check it's deindexed.
    DOC1["housenumbers"]["2"] = {"lat": "48.325459", "lon": "2.25659"}
    index_document(DOC1)
    index_document(DOC2)
    deindex_document(DOC1["_id"])
    assert not ds._DB.exists("d|yyyy")
    assert b"d|yyyy" not in DB.zrange("w|rue", 0, -1)
    assert b"d|yyyy" not in DB.zrange("w|des", 0, -1)
    assert b"d|yyyy" not in DB.zrange("w|lilas", 0, -1)
    assert DB.exists("g|u09dgm7")
    assert b"d|yyyy" not in DB.smembers("g|u09dgm7")
    assert DB.exists("w|des")
    assert DB.exists("w|lilas")
    assert DB.exists("p|rue")
    assert b"d|yyyy2" in DB.zrange("w|rue", 0, -1)
    assert b"d|yyyy2" in DB.zrange("w|des", 0, -1)
    assert b"d|yyyy2" in DB.zrange("w|lilas", 0, -1)
    assert b"d|yyyy2" in DB.smembers("g|u09dgm7")
    assert b"d|yyyy2" in DB.smembers("g|u0g08g7")
    assert DB.exists("p|des")
    assert DB.exists("p|lilas")
    assert not DB.exists("n|and")
    assert not DB.exists("n|andr")
    assert not DB.exists("n|andre")
    assert not DB.exists("n|andres")
    assert DB.exists("n|par")
    assert DB.exists("n|pari")
    assert DB.exists("n|lil")
    assert DB.exists("n|lila")
    assert b"lilas" in DB.smembers("n|lil")
    assert b"lilas" in DB.smembers("n|lila")
    assert DB.exists("f|type|street")
    assert b"d|yyyy2" in DB.smembers("f|type|street")
    assert DB.exists("f|type|housenumber")
    assert b"d|yyyy2" in DB.smembers("f|type|housenumber")
    assert len(DB.keys()) == 22
    assert len(ds._DB.keys()) == 1


@pytest.mark.parametrize("wrong", [{"lat": ""}, {"name": None}, {"city": [["Paris"]]}], ids=str)
def test_refused_document_leaves_nothing(wrong):
    # Refused by the last indexer (lat) or one in the middle.
    refused = {**json.loads(json.dumps(DOC)), "_id": "refused", **wrong}
    process_documents(json.dumps(refused))
    assert DB.keys() == []
    assert ds._DB.keys() == []


def test_refused_document_does_not_prevent_from_indexing_the_others():
    index_document(DOC.copy())
    expected = {key: DB.type(key) for key in DB.keys()}
    DB.flushdb()
    ds._DB.flushdb()
    refused = {**json.loads(json.dumps(DOC)), "_id": "refused", "lat": ""}
    other = json.dumps({**DOC, "_id": "zzzz"})
    process_documents(json.dumps(DOC), json.dumps(refused), other)
    assert {key: DB.type(key) for key in DB.keys()} == expected
    assert DB.smembers("g|u09dgm7") == {b"d|yyyy", b"d|zzzz"}
    assert set(ds._DB.keys()) == {b"d|yyyy", b"d|zzzz"}


@pytest.mark.parametrize(
    "wrong",
    [{"lat": None}, {"lat": "abc"}, {"lat": 200}, {"lon": 500}, {"lon": "nan"}],
    ids=str,
)
@pytest.mark.parametrize("on_housenumber", [False, True])
def test_document_with_invalid_coordinates_is_refused(wrong, on_housenumber, capsys):
    refused = {**json.loads(json.dumps(DOC)), "_id": "refused"}
    (refused["housenumbers"]["1"] if on_housenumber else refused).update(wrong)
    process_documents(json.dumps(refused), json.dumps(DOC))
    assert capsys.readouterr().out
    assert set(ds._DB.keys()) == {b"d|yyyy"}
    assert DB.smembers("f|type|street") == {b"d|yyyy"}


def test_document_without_coordinates_is_refused():
    refused = json.loads(json.dumps(DOC))
    del refused["lat"]
    process_documents(json.dumps(refused))
    assert DB.keys() == []
    assert ds._DB.keys() == []


def snapshot():
    """Everything in the index and in the store."""
    read = {b"set": DB.smembers, b"zset": lambda key: DB.zrange(key, 0, -1, True)}
    index = {key: read[DB.type(key)](key) for key in DB.keys()}
    documents = {key: ds.get_document(key) for key in ds._DB.keys()}
    return index, documents


OLD = {**DOC, "name": "rue des Roses"}
NEW = {**DOC, "name": "rue des Tulipes"}
REFUSED = {**DOC, "name": "rue des Orties", "lat": ""}
UPDATE = {"_action": "update"}
DELETE = {"_id": DOC["_id"], "_action": "delete"}


@pytest.mark.parametrize(
    "batches, same_as",
    [
        ([[REFUSED]], []),
        ([[REFUSED, NEW]], [[NEW]]),
        ([[NEW, REFUSED]], [[NEW]]),
        ([[OLD], [REFUSED]], [[OLD]]),
        ([[OLD], [{**REFUSED, **UPDATE}]], [[OLD]]),
        ([[OLD], [{**NEW, **UPDATE}, REFUSED]], [[OLD], [{**NEW, **UPDATE}]]),
        ([[OLD], [REFUSED, {**NEW, **UPDATE}]], [[OLD], [{**NEW, **UPDATE}]]),
        ([[OLD], [DELETE, REFUSED]], []),
        ([[OLD], [REFUSED, DELETE]], []),
    ],
)
def test_refused_version_leaves_the_index_as_it_was(batches, same_as):
    def import_(batches):
        for batch in batches:
            process_documents(*[json.dumps(doc) for doc in batch])
        return snapshot()

    result = import_(batches)
    DB.flushdb()
    ds._DB.flushdb()
    assert result == import_(same_as)


@pytest.mark.parametrize("empty", ["", " "])
def test_empty_housenumber_is_ignored(empty, capsys):
    doc = json.loads(json.dumps(DOC))
    doc["housenumbers"][empty] = {"lat": "49.32545", "lon": "4.2565"}
    index_document(doc)
    assert "Empty housenumber ignored in document yyyy" in capsys.readouterr().out
    assert list(ds.get_document("d|yyyy")["housenumbers"]) == ["1"]
    assert not DB.exists("g|u0g08g7")


def test_document_with_only_an_empty_housenumber_has_no_housenumber():
    index_document({**DOC, "housenumbers": {"": {"lat": "48.3", "lon": "2.2"}}})
    assert not DB.exists("f|type|housenumber")
    assert DB.exists("f|type|street")


def test_allow_list_values():
    doc = {
        "id": "xxxx",
        "_id": "yyyy",
        "type": "street",
        "name": ["Vernou-la-Celle-sur-Seine", "Vernou"],
        "city": "Paris",
        "lat": "49.32545",
        "lon": "4.2565",
    }
    index_document(doc)
    assert DB.zscore("w|vernou", "d|yyyy") == 4
    assert DB.zscore("w|celle", "d|yyyy") == 4 / 5


def test_deindex_document_should_deindex_list_values():
    doc = {
        "id": "xxxx",
        "_id": "yyyy",
        "type": "street",
        "name": ["Vernou-la-Celle-sur-Seine", "Vernou"],
        "city": "Paris",
        "lat": "49.32545",
        "lon": "4.2565",
    }
    index_document(doc)
    deindex_document(doc["_id"])
    assert not ds._DB.exists("d|yyyy")
    assert not DB.exists("w|vernou")
    assert not DB.exists("w|celle")
    assert len(DB.keys()) == 0


def test_deindex_document_should_not_fail_if_id_do_not_exist():
    deindex_document("xxxxx")


def test_should_be_possible_to_define_fields_from_config(config):
    config.FIELDS = [
        {"key": "custom"},
        {"key": "special"},
    ]
    doc = {
        "id": "xxxx",
        "_id": "yyyy",
        "lat": "49.32545",
        "lon": "4.2565",
        "custom": "rue",
        "special": "Lilas",
        "thisone": "is not indexed",
    }
    index_document(doc)
    assert ds._DB.exists("d|yyyy")
    assert DB.exists("w|lilas")
    assert DB.exists("w|rue")
    assert not DB.exists("w|indexed")


def test_should_be_possible_to_override_boost_from_config(config):
    config.FIELDS = [
        {"key": "name", "boost": 5},
        {"key": "city"},
    ]
    doc = {
        "id": "xxxx",
        "_id": "yyyy",
        "lat": "49.32545",
        "lon": "4.2565",
        "name": "Lilas",
        "city": "Cergy",
    }
    index_document(doc)
    assert ds._DB.exists("d|yyyy")
    assert DB.zscore("w|lilas", "d|yyyy") == 5
    assert DB.zscore("w|cergy", "d|yyyy") == 1


def test_should_be_possible_to_override_boost_with_callable(config):
    config.FIELDS = [
        {"key": "name", "boost": lambda doc: 5},
        {"key": "city"},
    ]
    doc = {
        "id": "xxxx",
        "_id": "yyyy",
        "lat": "49.32545",
        "lon": "4.2565",
        "name": "Lilas",
        "city": "Cergy",
    }
    index_document(doc)
    assert ds._DB.exists("d|yyyy")
    assert DB.zscore("w|lilas", "d|yyyy") == 5
    assert DB.zscore("w|cergy", "d|yyyy") == 1


def test_doc_with_null_value_should_not_be_index_if_not_allowed(config):
    config.FIELDS = [
        {"key": "name", "null": False},
        {"key": "city"},
    ]
    doc = {
        "id": "xxxx",
        "_id": "yyyy",
        "lat": "49.32545",
        "lon": "4.2565",
        "name": "",
        "city": "Cergy",
    }
    index_document(doc)
    assert not DB.exists("w|cergy")


def test_doc_with_array_of_array_value_should_not_be_index_if_not_allowed(config):
    config.FIELDS = [
        {"key": "name", "null": False},
        {"key": "city"},
    ]
    doc = {
        "id": "xxxx",
        "_id": "yyyy",
        "lat": "49.32545",
        "lon": "4.2565",
        "name": [["Lilas"]],
        "city": "Cergy",
    }
    index_document(doc)
    assert not DB.exists("w|cergy")


def test_create_edge_ngrams(config):
    config.MIN_EDGE_NGRAMS = 2
    config.INDEX_EDGE_NGRAMS = False
    doc = {
        "id": "xxxx",
        "_id": "yyyy",
        "lat": "49.32545",
        "lon": "4.2565",
        "name": "28 Lilas",  # 28 should not appear in ngrams
        "city": "Paris",
    }
    index_document(doc)
    assert not DB.exists("n|li")
    assert not DB.exists("n|lil")
    assert not DB.exists("n|lila")
    assert not DB.exists("n|pa")
    assert not DB.exists("n|par")
    assert not DB.exists("n|pari")
    create_edge_ngrams()
    assert DB.exists("n|li")
    assert DB.exists("n|lil")
    assert DB.exists("n|pa")
    assert DB.exists("n|par")
    assert not DB.exists("n|28")
    assert len(DB.keys()) == 16
    assert len(ds._DB.keys()) == 1


def test_index_document_with_custom_id(config):
    config.ID_FIELD = "custom"
    doc = DOC.copy()
    doc["custom"] = "custom_id"
    index_document(doc)
    assert ds._DB.exists("d|custom_id")
