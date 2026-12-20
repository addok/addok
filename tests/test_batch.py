import io
import json
from types import SimpleNamespace

from addok.batch import clear_filters_cache, process_documents, reset, run
from addok.core import search
from addok.db import DB


def test_process_should_index_by_default(factory):
    doc = factory(skip_index=True, name="Melicocq")
    assert not search("Mélicocq")
    process_documents(json.dumps(doc.copy()))
    assert search("Melicocq")


def test_process_should_deindex_if_action_is_given(factory):
    doc = factory(name="Mélicocq")
    assert search("Mélicoq")
    process_documents(json.dumps({"_action": "delete", "_id": doc["_id"]}))
    assert not search("Mélicoq")


def test_process_should_update_if_action_is_given(factory):
    doc = factory(name="rue de l'avoine")
    assert search("rue")
    doc["_action"] = "update"
    doc["name"] = "avenue de l'avoine"
    process_documents(json.dumps(doc.copy()))
    assert search("avenue")
    assert not search("rue")


def test_reset(factory, monkeypatch):
    class Args:
        force = False

    factory(name="rue de l'avoine")
    assert DB.keys()
    monkeypatch.setitem(__builtins__, "input", lambda *args, **kwargs: "no")
    reset(Args())
    assert DB.keys()
    monkeypatch.setitem(__builtins__, "input", lambda *args, **kwargs: "yes")
    reset(Args())
    assert not DB.keys()


def test_force_reset(factory):
    class Args:
        force = True

    factory(name="rue de l'avoine")
    assert DB.keys()
    reset(Args())
    assert not DB.keys()


def addok_batch(monkeypatch, *docs):
    lines = "\n".join(json.dumps(doc) for doc in docs)
    monkeypatch.setattr("sys.stdin", io.StringIO(lines))
    run(SimpleNamespace(filepath=[]))


def test_multi_value_filter_sees_a_document_added_by_batch(factory, monkeypatch):
    factory(name="rue de la gare", type="street")
    assert len(search("gare", type=["street", "locality"])) == 1
    doc = factory(skip_index=True, name="la gare", type="locality")
    addok_batch(monkeypatch, doc)
    assert len(search("gare", type=["street", "locality"])) == 2


def test_combined_filters_see_a_document_added_by_batch(factory, monkeypatch):
    factory(name="rue de la gare", type="street", postcode="11111")
    assert len(search("gare", type="street", postcode="11111")) == 1
    doc = factory(skip_index=True, name="avenue de la gare", postcode="11111")
    addok_batch(monkeypatch, doc)
    assert len(search("gare", type="street", postcode="11111")) == 2


def test_combined_filters_follow_a_document_updated_by_batch(factory, monkeypatch):
    doc = factory(name="rue de la gare", type="street", postcode="11111")
    factory(name="rue de la poste", type="street", postcode="11111")
    assert len(search("gare", type="street", postcode="11111")) == 1
    addok_batch(monkeypatch, dict(doc, postcode="22222", _action="update"))
    assert not search("gare", type="street", postcode="11111")
    assert len(search("gare", type="street", postcode="22222")) == 1


def test_clear_filters_cache_keeps_the_filters(factory):
    factory(name="rue de la gare", type="street", postcode="11111")
    factory(name="la gare", type="locality", postcode="11111")
    search("gare", type=["street", "locality"])
    search("gare", type="street", postcode="11111")
    assert DB.exists("f|type|locality|street")
    assert DB.keys("combined:*")
    clear_filters_cache()
    assert not DB.exists("f|type|locality|street")
    assert not DB.keys("combined:*")
    assert DB.exists("f|type|street", "f|type|locality", "f|postcode|11111") == 3
