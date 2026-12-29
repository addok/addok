import multiprocessing
import os
from concurrent.futures import ThreadPoolExecutor

import pytest

from addok.core import Result, search
from addok.db import DB
from addok.helpers import (
    check_geo_distance_scale,
    collectors,
    haversine_distance,
    scripts,
)


def test_should_match_name(street):
    assert not search("Conflans")
    street.update(name="Conflans")
    results = search("Conflans")
    assert results
    result = results[0]
    assert result.name == "Conflans"
    assert result.id == street["id"]


def test_should_match_name_case_insensitive(street):
    assert not search("conflans")
    street.update(name="Conflans")
    assert search("conflans")


def test_should_match_name_with_accent(street):
    assert not search("andrésy")
    street.update(name="Andrésy")
    assert search("andrésy")


def test_should_match_name_without_accent(street):
    assert not search("andresy")
    street.update(name="Andrésy")
    assert search("andresy")


def test_should_give_priority_to_best_match(street, city):
    street.update(name="rue d'Andrésy")
    city.update(name="Andrésy")
    results = search("andresy")
    assert results[0].id == city["id"]


def test_should_give_priority_to_best_match2(street, factory):
    street.update(name="rue d'Andrésy", city="Conflans")
    factory(name="rue de Conflans", city="Andrésy")
    results = search("rue andresy")
    assert len(results) == 2
    assert results[0].id == street["id"]


def test_should_give_priority_to_best_match3(street, factory):
    street.update(name="rue de Lille", city="Douai")
    other = factory(name="rue de Douai", city="Lille")
    results = search("rue de lille douai")
    assert len(results) == 2
    assert results[0].id == street["id"]
    results = search("rue de douai lille")
    assert len(results) == 2
    assert results[0].id == other["id"]


def test_should_be_fuzzy_of_1_by_default(city, config):
    config.FUZZY_KEY_MAP = None
    city.update(name="Andrésy")
    assert search("antresy")
    assert not search("antresu")


def test_fuzzy_should_work_with_inversion(city):
    city.update(name="Andrésy")
    assert search("andreys")


def test_fuzzy_should_match_with_removal(city):
    city.update(name="Andrésy")
    assert search("andressy")


def test_fuzzy_searches_can_run_in_threads(factory):
    # The fuzzy lookup goes through a Redis key shared by all the requests of
    # the process: concurrent ones used to mix their words and fail.
    factory(name="rue de la gare")
    factory(name="rue des lilas")
    queries = ["rue gaare", "rue lials"]
    expected = [[r.id for r in search(q)] for q in queries]
    with ThreadPoolExecutor(8) as pool:
        got = list(pool.map(lambda q: [r.id for r in search(q)], queries * 50))
    assert got == expected * 50


def test_should_give_priority_to_housenumber_if_match(housenumber):
    housenumber.update(name="rue des Berges")
    results = search("rue des berges")
    assert not results[0].housenumber
    results = search("11 rue des berges")
    assert results[0].housenumber == "11"
    assert results[0].type == "housenumber"


def test_return_housenumber_if_number_included_in_bigger_one(factory):
    factory(name="rue 1814", housenumbers={"8": {"lat": "48.3254", "lon": "2.256"}})
    results = search("rue 1814")
    assert not results[0].housenumber
    results = search("8 rue 1814")
    assert results[0].housenumber == "8"


def test_should_do_autocomplete_on_last_term(street):
    street.update(name="rue de Wambrechies", city="Bondues")
    assert search("avenue wambre", autocomplete=True)
    assert not search("wambre avenue", autocomplete=True)


def test_synonyms_should_be_replaced(street, config):
    config.SYNONYMS = {"bd": "boulevard"}
    config.MIN_SCORE = 0
    street.update(name="boulevard des Fleurs")
    assert search("bd")


def test_should_return_results_if_only_common_terms(factory, config):
    config.COMMON_THRESHOLD = 2
    config.INTERSECT_LIMIT = 2
    config.BUCKET_MAX = 3
    street1 = factory(name="rue de la monnaie", city="Vitry")
    street2 = factory(name="rue de la monnaie", city="Paris")
    street3 = factory(name="rue de la monnaie", city="Condom")
    street4 = factory(name="La monnaye", city="Saint-Loup-Cammas")
    results = search("rue de la monnaie")
    ids = [r.id for r in results]
    assert street1["id"] in ids
    assert street2["id"] in ids
    assert street3["id"] in ids
    assert street4["id"] not in ids


def test_should_brute_force_if_common_terms_above_limit(factory, config):
    config.COMMON_THRESHOLD = 2
    config.BUCKET_MAX = 3
    street1 = factory(name="rue de la monnaie", city="Vitry")
    street2 = factory(name="rue de la monnaie", city="Paris")
    street3 = factory(name="rue de la monnaie", city="Condom")
    street4 = factory(name="La monnaye", city="Saint-Loup-Cammas")
    results = search("rue de la monnaie")
    ids = [r.id for r in results]
    assert street1["id"] in ids
    assert street2["id"] in ids
    assert street3["id"] in ids
    assert street4["id"] not in ids


def test_should_use_filter_if_only_common_terms(factory, config):
    config.COMMON_THRESHOLD = 2
    config.INTERSECT_LIMIT = 2
    config.BUCKET_MAX = 3
    street1 = factory(name="rue de la monnaie", city="Vitry")
    street2 = factory(name="rue de la monnaie", city="Paris")
    street3 = factory(name="rue de la monnaie", city="Condom")
    city = factory(name="La monnaie", type="city")
    results = search("la monnaie", type="city")
    ids = [r.id for r in results]
    assert city["id"] in ids
    assert street1["id"] not in ids
    assert street2["id"] not in ids
    assert street3["id"] not in ids


def test_filter_is_used_with_large_sets(factory, config):
    config.COMMON_THRESHOLD = 2
    config.INTERSECT_LIMIT = 3
    street = factory(name="rue de la monnaie", city="Vitry", type="street")
    city = factory(name="La monnaie", type="city")
    factory(name="La monnaie", type="locality")
    factory(name="rue des lilas", type="street")
    factory(name="rue des roses", type="street")
    assert [r.id for r in search("la monnaie", type="street")] == [street["id"]]
    assert [r.id for r in search("la monnaie", type="city")] == [city["id"]]


def test_names_are_found_when_the_boost_is_computed(factory, config):
    config.COMMON_THRESHOLD = 2
    config.INTERSECT_LIMIT = 2
    config.FIELDS = [{"key": "name", "boost": lambda doc: 4}, {"key": "city"}]
    cities = ("Lille", "Caen", "Brest")
    streets = {factory(name="rue du centre", city=city)["id"] for city in cities}
    assert {r.id for r in search("rue du centre")} == streets


def test_word_typed_twice_does_not_hide_the_street(factory, config):
    config.COMMON_THRESHOLD = 2
    config.INTERSECT_LIMIT = 2
    street = factory(name="rue du val")
    factory(name="rue du valais inferieur du haut")
    factory(name="rue du dunois")
    assert search("rue du du val", autocomplete=False)[0].id == street["id"]


def test_frequent_word_is_also_completed(factory, config):
    config.COMMON_THRESHOLD = 10
    config.BUCKET_MAX = 10
    for i in range(15):
        factory(name=f"rue de la gare de saint ville{i}", importance=1)
    expected = factory(name="rue de saintes")
    results = search("rue de saint", limit=5, autocomplete=True)
    assert results[0].id == expected["id"]


def test_word_of_a_region_is_found_in_a_name(factory, config):
    # Many documents have "loire", but because of their region.
    config.COMMON_THRESHOLD = 5
    config.INTERSECT_LIMIT = 10
    config.MIN_SCORE = 0
    for i in range(20):
        factory(name="rue de la flore", city=f"Ville{i}", context="Loire", importance=1)
    expected = factory(name="rue de la loire", city="Angouleme", importance=1)
    for query in ("rue de la loire", "rue de la loire brizjzzj"):
        assert search(query, autocomplete=False)[0].id == expected["id"]


def test_not_found_term_is_autocompleted(factory, config):
    config.COMMON_THRESHOLD = 3
    config.BUCKET_MAX = 3
    factory(name="rue de la monnaie", city="Vitry")
    assert search("rue de la mon")


def test_found_term_is_autocompleted_if_missing_results(factory, config):
    config.COMMON_THRESHOLD = 3
    config.BUCKET_MAX = 3
    factory(name="rue de la montagne", city="Vitry")
    factory(name="rue du mont", city="Vitry")
    assert len(search("rue mont", autocomplete=True)) == 2


def test_found_term_is_not_autocompleted_if_enough_results(factory, config):
    config.COMMON_THRESHOLD = 3
    config.BUCKET_MAX = 3
    montagne = factory(name="rue de la montagne", city="Vitry")
    factory(name="rue du mont", city="Vitry")
    factory(name="rue du mont", city="Paris")
    factory(name="rue du mont", city="Lille")
    results = search("rue mont", limit=2, autocomplete=True)
    ids = [r.id for r in results]
    assert len(ids) == 2
    assert montagne["id"] not in ids


def test_should_autocomplete_if_only_commons_but_geohash(factory, config):
    config.COMMON_THRESHOLD = 3
    config.BUCKET_MAX = 3
    factory(name="rue des tilleuls")
    factory(name="rue des chênes")
    factory(name="rue des hètres")
    factory(name="rue des aulnes")
    factory(name="rue descartes", lon=2.2, lat=48.1)
    results = search("rue des", autocomplete=True, lon=2.2, lat=48.1)
    assert results[0].name == "rue descartes"


def test_should_autocomplete_if_only_housenumbers_but_geohash(factory, config):
    config.COMMON_THRESHOLD = 3
    config.BUCKET_MAX = 3
    config.MIN_SCORE = 0.05
    factory(name="rue des tilleuls", lon=2.256, lat=48.3254)
    factory(name="rue des chênes", lon=2.256, lat=48.3254)
    factory(name="rue des hètres", lon=2.256, lat=48.3254)
    factory(name="rue des aulnes", lon=2.256, lat=48.3254)
    factory(
        name="rue descartes",
        lon=2.256,
        lat=48.3254,
        housenumbers={"11": {"lat": "48.3254", "lon": "2.256"}},
    )
    results = search("11", autocomplete=True, lon=2.256, lat=48.3254)
    assert results[0].name == "rue descartes"


def test_closer_result_should_be_first_for_same_score(factory):
    expected = factory(name="rue de paris", city="Cergy", lat=48.1, lon=2.2)
    factory(name="rue de paris", city="Perpète", lat=-48.1, lon=-2.2)
    factory(name="rue de paris", city="Loin", lat=8.1, lon=42.2)
    results = search("rue de la monnaie", lat=48.1, lon=2.2)
    assert len(results) == 3
    assert results[0].id == expected["id"]


def test_nearby_should_be_included_even_in_overflow(factory, config):
    config.BUCKET_MAX = 3
    config.BUCKET_MIN = 2
    expected = factory(name="Le Bourg", lat=48.1, lon=2.2, importance=0.09)
    factory(name="Le Bourg", lat=-48.1, lon=-2.2, importance=0.1)
    factory(name="Le Bourg", lat=8.1, lon=42.2, importance=0.1)
    factory(name="Le Bourg", lat=10, lon=20, importance=0.1)
    results = search("bourg", lat=48.1, lon=2.2, limit=3, verbose=True)
    assert len(results) == 3
    ids = [r.id for r in results]
    assert expected["id"] in ids


@pytest.mark.parametrize("lat,lon", [(48.1, 0), (0, 2.2)])
def test_nearby_should_be_included_with_a_zero_coordinate(factory, config, lat, lon):
    config.BUCKET_MAX = 3
    config.BUCKET_MIN = 2
    expected = factory(name="Le Bourg", lat=lat, lon=lon, importance=0.09)
    factory(name="Le Bourg", lat=-48.1, lon=-2.2, importance=0.1)
    factory(name="Le Bourg", lat=8.1, lon=42.2, importance=0.1)
    factory(name="Le Bourg", lat=10, lon=20, importance=0.1)
    results = search("bourg", lat=lat, lon=lon, limit=3)
    assert expected["id"] in [r.id for r in results]


def test_autocomplete_should_give_priority_to_nearby(factory, config):
    config.BUCKET_MAX = 3
    config.BUCKET_MIN = 2
    expected = factory(name="Le Bourg", lat=48.1, lon=2.2, importance=0.09)
    factory(name="Le Bourg", lat=-48.1, lon=-2.2, importance=0.1)
    factory(name="Le Bourg", lat=8.1, lon=42.2, importance=0.1)
    factory(name="Le Bourg", lat=10, lon=20, importance=0.1)
    results = search("bou", lat=48.1, lon=2.2, limit=3, autocomplete=True)
    assert len(results) == 3
    ids = [r.id for r in results]
    assert expected["id"] in ids


def test_document_without_name_should_not_be_indexed(factory):
    doc = factory(skip_index=True, city="Montceau-les-Mines")
    del doc["name"]
    doc.index()
    assert not search("Montceau-les-Mines")


def test_score_is_not_greater_than_one(factory):
    factory(name="rue de paris", importance=1)
    results = search("rue de paris")
    assert len(results) == 1
    assert results[0].score == 1


def test_search_can_be_filtered(factory):
    street = factory(name="rue de Paris", type="street")
    city = factory(name="Paris", type="city")
    results = search("paris", type="street")
    ids = [r.id for r in results]
    assert street["id"] in ids
    assert city["id"] not in ids


def test_search_supports_multi_value_filter(factory):
    street = factory(name="rue de Paris", type="street")
    city = factory(name="Paris", type="city")
    locality = factory(name="Grenelle", type="locality") # Unwanted result
    results = search("paris", type=["street", "city"])
    ids = {r.id for r in results}
    assert street["id"] in ids
    assert city["id"] in ids
    assert locality["id"] not in ids


def test_search_multi_filter_combination_with_other_filters(factory):
    street_75000 = factory(name="rue de Paris", type="street", postcode="75000")
    street_77000 = factory(name="avenue de Paris", type="street", postcode="77000")
    city = factory(name="Paris", type="city", postcode="75000")
    results = search("paris", type=["street", "city"], postcode="75000")
    ids = {r.id for r in results}
    assert street_75000["id"] in ids
    assert city["id"] in ids
    assert street_77000["id"] not in ids


def test_multifilter_with_duplicate_values(factory):
    """Test that duplicate values in multi-filter are deduplicated"""
    street = factory(name="rue de Paris", type="street")
    city = factory(name="Paris", type="city")
    # Duplicate "street" should be deduplicated
    results = search("paris", type=["street", "street", "city"])
    ids = {r.id for r in results}
    assert street["id"] in ids
    assert city["id"] in ids


def test_multifilter_respects_max_values(factory):
    """Test that multi-filter is limited to MAX_FILTER_VALUES (default: 10)"""
    # Create various types
    street = factory(name="rue de Paris", type="street")
    city = factory(name="Paris", type="city")
    locality = factory(name="Paris Locality", type="locality")
    municipality = factory(name="Paris Municipality", type="municipality")
    beyond_limit = factory(name="Paris Extra", type="extra1")

    # Try to use 12 values (default limit is 10), only first 10 should be used
    filter_value = [
        "street", "city", "locality", "municipality",
        "zone", "district", "sector", "area",
        "region", "country", "extra1", "extra2"
    ]
    results = search("paris", type=filter_value)
    # Should match at least the first few types created
    ids = {r.id for r in results}
    assert street["id"] in ids
    assert city["id"] in ids
    assert locality["id"] in ids
    assert municipality["id"] in ids
    # "extra1" is the 11th value: dropped by the limit
    assert beyond_limit["id"] not in ids

def test_multifilter_case_sensitivity(factory):
    """Test that multi-filter values maintain case"""
    street = factory(name="rue de Paris", type="Street")
    city = factory(name="Paris", type="City")
    locality = factory(name="Paris Locality", type="locality")
    # Filter values should be case-sensitive - "street" won't match "Street"
    results = search("paris", type=["Street", "City"])
    ids = {r.id for r in results}
    assert street["id"] in ids
    assert city["id"] in ids
    # locality should not be in results since it doesn't match the filter
    assert locality["id"] not in ids


def test_housenumber_type_should_enforce_housenumber_match(factory):
    without_housenumber = factory(name="avenue de Paris", type="street")
    with_wrong_housenumber = factory(
        name="boulevard de Paris",
        type="street",
        housenumbers={"12": {"lat": "48.3254", "lon": "2.256"}},
    )
    with_housenumber = factory(
        name="rue de Paris",
        type="street",
        housenumbers={"11": {"lat": "48.3254", "lon": "2.256"}},
    )
    results = search("11 paris", type="housenumber")
    ids = [r.id for r in results]
    assert with_housenumber["id"] in ids
    assert without_housenumber["id"] not in ids
    assert with_wrong_housenumber["id"] not in ids


def test_housenumber_type_without_housenumber_in_query_does_not_search(
    factory, monkeypatch
):
    factory(name="rue de Paris", housenumbers={"11": {"lat": "48.32", "lon": "2.25"}})
    assert search("11 paris", type="housenumber")[0].housenumber == "11"

    def do_not_call_me(*args, **kwargs):
        raise AssertionError("should not search the index")

    monkeypatch.setattr("addok.core.Search.intersect", do_not_call_me)
    assert search("rue de paris", type="housenumber") == []
    assert search("rue de paris", type=["housenumber"]) == []


def test_filter_indexes_multiple_values(factory):
    city = factory(name="Paris", type=["city", "municipality"])
    results = search("paris", type="city")
    ids = [r.id for r in results]
    assert city["id"] in ids
    results = search("paris", type="municipality")
    ids = [r.id for r in results]
    assert city["id"] in ids


def test_housenumber_are_not_computed_if_another_type_is_asked(factory):
    factory(
        name="rue de Bamako",
        type="street",
        housenumbers={"11": {"lat": "48.3254", "lon": "2.256"}},
    )

    results = search("11 rue de bamako")
    assert len(results) == 1
    assert results[0].type == "housenumber"

    results = search("11 rue de bamako", type="housenumber")
    assert len(results) == 1
    assert results[0].type == "housenumber"

    results = search("11 rue de bamako", type="street")
    assert len(results) == 1
    assert results[0].type == "street"


def test_housenumber_with_multivalue_type_filter_including_housenumber(factory):
    """Test that housenumber is computed when type filter includes 'housenumber' in a list"""
    factory(
        name="rue de Bamako",
        type="street",
        housenumbers={"11": {"lat": "48.3254", "lon": "2.256"}},
    )

    # When type filter is a list containing "housenumber", it should compute and return housenumber
    results = search("11 rue de bamako", type=["housenumber", "street"])
    assert len(results) >= 1
    assert results[0].type == "housenumber"
    assert results[0].housenumber == "11"


def test_housenumber_excluded_with_multivalue_type_filter(factory):
    """Test that housenumber is NOT computed when type filter doesn't include 'housenumber'"""
    factory(
        name="rue de Bamako",
        type="street",
        housenumbers={"11": {"lat": "48.3254", "lon": "2.256"}},
    )

    # When type filter is a list NOT containing "housenumber", it should NOT compute housenumber
    results = search("11 rue de bamako", type=["street", "locality"])
    assert len(results) == 1
    assert results[0].type == "street"
    # Should not have housenumber attribute set
    assert not results[0].housenumber


def test_only_housenumber_mode_with_multivalue_type_filter(factory):
    """Test that only_housenumber mode behavior with multi-value type filters"""
    without_housenumber = factory(name="avenue de Paris", type="street")
    with_housenumber = factory(
        name="rue de Paris",
        type="street",
        housenumbers={"11": {"lat": "48.3254", "lon": "2.256"}},
    )

    # When type is ["housenumber"] (a list with a single value),
    # it should behave the same as type="housenumber" (a string),
    # i.e., only_housenumber mode should be enforced.
    results = search("11 paris", type=["housenumber"])
    ids = [r.id for r in results]
    assert with_housenumber["id"] in ids
    assert without_housenumber["id"] not in ids

    # With type="housenumber" (string), should also enforce only_housenumber mode
    results = search("11 paris", type="housenumber")
    ids = [r.id for r in results]
    assert with_housenumber["id"] in ids
    assert without_housenumber["id"] not in ids

    # When multiple types are specified, should not restrict results to only housenumbers.
    results = search("11 paris", type=["housenumber", "street"])
    assert len(results) >= 1
    # Should find the housenumber result
    assert any(r.id == with_housenumber["id"] and r.type == "housenumber" for r in results)


def test_housenumbers_payload_fields_are_exported(config, factory):
    factory(
        name="rue de Paris",
        type="street",
        id="123",
        housenumbers={"1": {"lat": "48.32", "lon": "2.25", "key": "abc"}},
    )
    results = search("rue de paris")
    assert results[0].key == ""
    results = search("1 rue de paris")
    assert results[0].key == "abc"


def test_id_is_overwritten_when_given_in_housenumber_payload(config, factory):
    factory(
        name="rue de Paris",
        type="street",
        id="123",
        housenumbers={"1": {"lat": "48.325", "lon": "2.256", "id": "abc"}},
    )
    results = search("rue de paris")
    assert results[0].id == "123"
    results = search("1 rue de paris")
    assert results[0].id == "abc"


def test_postcode_is_overwritten_when_in_housenumber_payload(config, factory):
    factory(
        name="rue de Paris",
        type="street",
        id="123",
        postcode="12345",
        housenumbers={"1": {"lat": "48.325", "lon": "2.256", "postcode": "54321"}},
    )
    results = search("rue de paris")
    assert results[0].postcode == "12345"
    results = search("1 rue de paris")
    assert results[0].postcode == "54321"


def test_from_id(factory):
    doc = factory(name="avenue de Paris", type="street", id="123")
    result = Result.from_id(doc["_id"])
    assert result.id == "123"


def test_should_compare_with_multiple_values(city, factory):
    city.update(name=["Vernou-la-Celle-sur-Seine", "Vernou"])
    factory(name="Vernou", type="city")
    results = search("vernou")
    assert len(results) == 2
    assert results[0].score == results[1].score


def test_allow_to_set_result_values(factory):
    factory(name="porte des lilas", type="street", id="456")
    results = search("porte des lilas")
    result = results[0]
    result.name = "blah"
    result.score = 22
    # Plugins may need that.
    assert result.name == "blah"
    assert result.score == 22


def test_should_keep_unchanged_name_as_default_label(factory):
    factory(name="Porte des Lilas")
    results = search("porte des lilas")
    assert str(results[0]) == "Porte des Lilas"


def test_does_not_fail_without_usable_tokens(street):
    assert not search("./.$*")


def test_word_order_priority(factory):
    factory(name="avenue de paris", city="saint-mandé", importance=0.0185)
    factory(name="avenue de saint-mandé", city="paris", importance=0.0463)
    results = search("avenue de paris saint-mandé")
    assert results[0].name == "avenue de paris"

    # Does not work with compare_ngram.
    # Both document have same score:
    # Comparing "avenue de paris saint-mandé france"
    # - with "avenue de saint-mandé paris" => 0.7878787878787878
    # - with "avenue de paris saint-mandé" => 0.7878787878787878
    # results = search("avenue de paris saint-mandé france")
    # assert results[0].name == "avenue de paris"

    results = search("avenue de saint-mandé paris")
    assert results[0].name == "avenue de saint-mandé"


def test_bucket_respects_limit(config, factory):
    # issue #422
    config.BUCKET_MAX = 100
    limit = config.BUCKET_MAX * 2
    fields = {
        "name": "allée des acacias",
        "type": "street",
        "housenumbers": {"1": {"lat": "48.325", "lon": "2.256"}},
    }
    for city in range(0, limit):
        factory(id=str(city), postcode=str(10000 + city), **fields)
    results = search("allée des acacias", limit=limit, autocomplete=True)
    assert len(results) == limit
    results = search("allée des acacias", limit=limit, autocomplete=False)
    assert len(results) == limit


def test_geo_priority(config, factory):
    factory(
        name="Villa Eugène",
        city="Colombes",
        importance=0.0147,
        housenumbers={"13": {"lat": "48.915805", "lon": "2.260938"}},
    )
    factory(
        name="Villa Eugène",
        city="Fontenay",
        importance=0.0191,
        housenumbers={"13": {"lat": "48.879839", "lon": "2.393369"}},
    )
    results = search("13 vla eugène", lat=48.9158, lon=2.2609, autocomplete=True)
    assert results[0].city == "Colombes"
    results = search("13 vla eugène", lat=48.9158, lon=2.2609, autocomplete=False)
    assert results[0].city == "Colombes"


def test_geo_importance_weight(config, factory):
    initial_weight = config.GEO_DISTANCE_WEIGHT
    factory(name="rue descartes", lon=2.2, lat=48.1)
    results = search("rue descartes", lat=48.9158, lon=2.2609)
    initial_geo_score = results[0]._scores["geo_distance"]
    config.GEO_DISTANCE_WEIGHT = 2.0
    results = search("rue descartes", lat=48.9158, lon=2.2609)
    assert (
        results[0]._scores["geo_distance"][0]
        == initial_geo_score[0] * config.GEO_DISTANCE_WEIGHT / initial_weight
    )
    assert results[0]._scores["geo_distance"][1] == config.GEO_DISTANCE_WEIGHT


def test_importance_should_be_minored_if_geohash(factory, config):
    factory(name="rue descartes", lon=2.2, lat=48.1, importance=1)
    results = search("rue descartes")
    assert results[0]._scores["importance"][0] == 0.1
    results = search("rue descartes", lon=2.2, lat=48.1)
    assert results[0]._scores["importance"][0] == 0.03


def test_importance_has_its_own_weight_with_a_center(factory, config):
    factory(name="rue descartes", lon=2.2, lat=48.1, importance=0.5)
    results = search("rue descartes")
    assert results[0]._scores["importance"] == (0.05, 0.1)
    results = search("rue descartes", lon=2.2, lat=48.1)
    assert results[0]._scores["importance"] == (0.015, 0.03)
    config.IMPORTANCE_WEIGHT_WITH_CENTER = 0.2
    results = search("rue descartes", lon=2.2, lat=48.1)
    assert results[0]._scores["importance"] == (0.1, 0.2)


@pytest.mark.parametrize(
    "village_km, city_km, first",
    [
        (1, 3, "village"),
        (2, 14, "village"),
        (5, 10, "village"),
        (10, 20, "village"),
        (3, 4, "city"),
        (10, 15, "city"),
        (20, 30, "city"),
    ],
)
@pytest.mark.parametrize("times", [1, 10])
@pytest.mark.parametrize("autocomplete", [True, False])
def test_distance_should_win_over_importance_near_the_center(
    factory, config, village_km, city_km, first, times, autocomplete
):
    # With sparser data, a higher scale gives the same order farther away.
    config.GEO_DISTANCE_SCALE *= times

    def street(km, importance):
        lat = 40 + km * times / 111.2
        return factory(name="rue descartes", lat=lat, lon=2.2, importance=importance)

    ids = {
        "village": street(village_km, 0.35)["id"],
        "city": street(city_km, 0.75)["id"],
    }
    results = search("rue descartes", lat=40, lon=2.2, autocomplete=autocomplete)
    assert len(results) == 2
    assert results[0].id == ids[first]
    assert results[0].score > results[1].score


def test_geo_distance_scale(factory, config):
    factory(name="rue descartes", lat=40.1, lon=2.2)
    km = haversine_distance((40, 2.2), (40.1, 2.2))
    config.GEO_DISTANCE_SCALE = km * 1000
    results = search("rue descartes", lat=40, lon=2.2)
    assert results[0]._scores["geo_distance"] == (pytest.approx(0.05), 0.1)


@pytest.mark.parametrize("value", [0, -1])
def test_wrong_geo_distance_scale_is_refused(config, value):
    config.GEO_DISTANCE_SCALE = value
    with pytest.raises(ValueError, match="GEO_DISTANCE_SCALE"):
        check_geo_distance_scale()


def test_center_does_not_change_the_text_score(factory):
    factory(name="rue descartes", lon=2.2, lat=48.1)
    results = search("rue descartes", lon=2.2, lat=48.1)
    assert results[0]._scores["str_distance"] == (1.0, 1.0)


def test_extend_results_reducing_tokens_should_remove_two_tokens(factory, config):
    # Keep the basic bucket_with_meaningful to fill in the various helper
    # properties.
    config.RESULTS_COLLECTORS = [
        collectors.bucket_with_meaningful,
        collectors.extend_results_reducing_tokens,
    ]
    factory(name="quai jules verne", city="saint cyprien")
    factory(name="allee des cyprie", city="larmor plage")
    factory(name="rue jules verne", city="chatelaillon plage")
    factory(name="quai saint truc", city="la plage")
    # "plage" is the bad guy here: it has been seen with every other terms of
    # the search string, but it's not in the searched document.
    results = search("quai jules verne saint cyprie plage")
    assert results[0].name == "quai jules verne"


def test_equal_scores_are_ordered_by_id(factory):
    # The bucket is a set: without a rule, equal scores came in any order.
    for _id in ("c", "a", "b"):
        factory(_id=_id, name="rue des lilas", city="Paris")
    assert [r._id for r in search("rue des lilas paris", limit=3)] == ["a", "b", "c"]


def test_dropped_meaningful_word_leaves_common_words_with_filters(factory, config):
    # When the only meaningful word ("mairie") is dropped, the filter alone
    # used to fill the bucket with documents unrelated to the query.
    config.COMMON_THRESHOLD = 2
    for name in ("place de la mairie", "place de la gare", "place de la paix"):
        factory(name=name, postcode="22222")
    square = factory(name="place de la fontaine", postcode="11111")
    unrelated = factory(name="allee de la prairie", postcode="11111")
    ids = [r.id for r in search("place de la mairie", postcode="11111")]
    assert square["id"] in ids
    assert unrelated["id"] not in ids


def test_dropped_meaningful_word_still_finds_a_name_of_common_words(factory, config):
    # A street named only with common words, with an extra word that exists
    # elsewhere: once that word is dropped, the common words and the filter
    # must still find it.
    config.COMMON_THRESHOLD = 2
    for postcode in ("22222", "33333", "44444"):
        factory(name="route du moulin", postcode=postcode)
    factory(name="chemin de bellevue", postcode="22222")
    street = factory(name="route du moulin", postcode="11111")
    ids = [r.id for r in search("route du moulin bellevue", postcode="11111")]
    assert street["id"] in ids


def test_dropped_meaningful_word_falls_back_to_filters(factory, config):
    # Every word is common, the extra one ("moulin") too: it is promoted to
    # meaningful then dropped, and no document holds all the common words, so
    # the filter alone is still used to find the street.
    config.COMMON_THRESHOLD = 2
    for postcode in ("22222", "33333", "44444"):
        factory(name="impasse du bois", postcode=postcode)
        factory(name="route du moulin", postcode=postcode)
    factory(name="impasse du bois", postcode="55555")
    street = factory(name="impasse du bois", postcode="11111")
    ids = [r.id for r in search("impasse du bois moulin", postcode="11111")]
    assert street["id"] in ids


def north(km, lat=40):
    """Latitude of a place some km north of another one."""
    return lat + km / 111.2


@pytest.fixture
def far(factory, config):
    """Create more documents than searches read, far away and important."""
    config.BUCKET_MAX = 5
    config.BUCKET_MIN = 2

    def _(name, **kwargs):
        for _ in range(10):
            factory(name=name, lat=10, lon=20, importance=0.5, **kwargs)

    return _


@pytest.mark.parametrize("km", [0, 0.5, 2, 5, 15])
@pytest.mark.parametrize("common_threshold", [3, 100])
def test_nearby_street_should_be_found(factory, config, far, km, common_threshold):
    config.COMMON_THRESHOLD = common_threshold
    far("rue de la mairie")
    expected = factory(name="rue de la mairie", lat=north(km), lon=2, importance=0.4)
    results = search("rue de la mairie", lat=40, lon=2, limit=5)
    assert results[0].id == expected["id"]
    assert len(results) == 5


@pytest.mark.parametrize("query", ["mair", "rue de la mai", "rue de la mairi"])
@pytest.mark.parametrize("common_threshold", [3, 100])
def test_nearby_street_should_be_found_while_typing(
    factory, config, far, query, common_threshold
):
    config.COMMON_THRESHOLD = common_threshold
    far("rue de la mairie")
    far("rue de la mai")  # "mai" is also a word.
    expected = factory(name="rue de la mairie", lat=north(5), lon=2, importance=0.4)
    results = search(query, lat=40, lon=2, autocomplete=True)
    assert results[0].id == expected["id"]


def test_nearby_street_should_be_found_with_a_short_last_word(factory, far):
    far("rue de vigny")
    expected = factory(name="rue de vigny", lat=north(5), lon=2)
    results = search("rue de vi", lat=40, lon=2, autocomplete=True)
    assert results[0].id == expected["id"]


@pytest.mark.parametrize("km", [0.3, 3, 15])
@pytest.mark.parametrize("query", ["la borie", "la bor"])
def test_nearby_locality_should_be_found(factory, config, far, km, query):
    far("la borie", type="locality")
    config.BUCKET_MIN = 10
    for i in range(5):  # Nearer, with the same words.
        factory(name="chemin de la borie", lat=north(i / 100), lon=2)
    expected = factory(name="la borie", type="locality", lat=north(km), lon=2)
    results = search(query, lat=40, lon=2, autocomplete=query != "la borie")
    assert expected["id"] in [r.id for r in results]


@pytest.mark.parametrize("autocomplete", [True, False])
def test_nearby_street_should_match_the_filters(factory, far, autocomplete):
    far("rue de la mairie")
    factory(name="rue de la mairie", lat=40, lon=2, type="locality")
    expected = factory(name="rue de la mairie", lat=north(5), lon=2)
    results = search(
        "rue de la mairie", lat=40, lon=2, autocomplete=autocomplete, type="street"
    )
    assert results[0].id == expected["id"]
    assert {r.type for r in results} == {"street"}


@pytest.mark.parametrize("query", ["par", "pari", "paris"])
def test_nearby_streets_should_not_hide_a_large_city(factory, far, query):
    far("par hasard")  # "par" is also a word.
    city = factory(name="paris", type="municipality", lat=45, lon=4, importance=0.7)
    for i in range(10):
        factory(name=f"rue de paris {i}", lat=north(i / 10), lon=2)
    results = search(query, lat=40, lon=2, autocomplete=True)
    assert city["id"] in [r.id for r in results]


def test_address_of_another_city_should_be_found(factory):
    for i in range(10):
        factory(name="rue de paris", city="Lyon", lat=north(i / 10), lon=2)
    expected = factory(name="rue de paris", city="Lille", lat=45, lon=4)
    for query in ("rue de paris lil", "rue de paris lille"):
        results = search(query, lat=40, lon=2, autocomplete=True)
        assert results[0].id == expected["id"]


def test_sparse_data_can_be_looked_for_farther(factory, config, far):
    config.GEOHASH_COARSE_PRECISIONS = [6, 5, 4, 3]
    far("rue de la mairie")
    expected = factory(name="rue de la mairie", lat=north(120), lon=2, importance=0.4)
    results = search("rue de la mairie", lat=40, lon=2)
    assert results[0].id == expected["id"]


@pytest.mark.parametrize(
    "beginning_km, whole_km, first",
    [
        (2, 300, "beginning"),
        (5, 300, "beginning"),
        (2, 20, "beginning"),
        (2, 5, "whole"),
        (10, 300, "whole"),
    ],
)
@pytest.mark.parametrize("times", [1, 10])
def test_nearby_name_being_typed_or_whole_name_farther(
    factory, config, beginning_km, whole_km, first, times
):
    config.GEO_DISTANCE_SCALE *= times

    def street(name, km):
        return factory(name=name, lat=north(km * times), lon=2, importance=0.5)["id"]

    ids = {
        "beginning": street("rue du château", beginning_km),
        "whole": street("rue du chat", whole_km),
    }
    results = search("rue du chat", lat=40, lon=2, autocomplete=True)
    assert len(results) == 2
    assert results[0].id == ids[first]


@pytest.mark.parametrize("value, first", [(0.9, "whole"), (0.96, "beginning")])
def test_autocomplete_score_with_center(factory, config, value, first):
    config.AUTOCOMPLETE_SCORE_WITH_CENTER = value
    ids = {
        "beginning": factory(name="rue du château", lat=north(2), lon=2)["id"],
        "whole": factory(name="rue du chat", lat=north(300), lon=2)["id"],
    }
    results = search("rue du chat", lat=40, lon=2, autocomplete=True)
    assert results[0].id == ids[first]
    scores = {r.id: r._scores["str_distance"][0] for r in results}
    assert scores == {ids["beginning"]: value, ids["whole"]: 1}
    # Without a center, it does not change.
    results = search("rue du chat", autocomplete=True)
    scores = {r.id: r._scores["str_distance"][0] for r in results}
    assert scores == {ids["beginning"]: 0.9, ids["whole"]: 1}


def test_nearby_streets_should_not_hide_a_misspelled_city(factory, config):
    config.BUCKET_MIN = 2
    config.BUCKET_MAX = 20
    for i in range(10):
        factory(name="rue de paris", city="Lyon", lat=north(5 + i), lon=2)
        factory(name="rue de paris", city="Nantes", lat=10, lon=20, importance=1)
    expected = factory(name="rue de paris", city="Marseille", lat=45, lon=4)
    # "marsielle" is unknown: only the label tells the right street.
    results = search("rue de paris marsielle", lat=40, lon=2)
    assert results[0].id == expected["id"]


@pytest.mark.parametrize("common_threshold", [3, 100])
def test_words_of_the_city_are_not_enough(factory, config, far, common_threshold):
    config.COMMON_THRESHOLD = common_threshold
    far("rue de lyon", city="Paris")
    # They have all the words, thanks to their city.
    for i in range(30):
        factory(name=f"rue de mirabeau {i}", city="Lyon", lat=north(i / 100), lon=2)
    expected = factory(name="rue de lyon", city="Lyon", lat=north(3), lon=2)
    results = search("rue de lyon", lat=40, lon=2, limit=5)
    assert results[0].id == expected["id"]


@pytest.mark.parametrize("query", ["saint etie", "saint etienne", "montreu"])
def test_nearby_streets_should_not_hide_the_city_being_typed(factory, far, query):
    names = ["saint etienne", "montreuil"]
    cities = {}
    far("saint")
    for name in names:
        cities[name] = factory(
            name=name, type="municipality", lat=north(50), lon=2, importance=0.6
        )["id"]
        for i in range(30):
            factory(name=f"rue de {name} {i}", lat=north(i / 100), lon=2)
    results = search(query, lat=40, lon=2, autocomplete=True, limit=5)
    expected = next(cities[name] for name in names if name.startswith(query))
    assert expected in [r.id for r in results]


def test_nearby_streets_should_not_hide_the_one_with_the_city_being_typed(
    factory, config
):
    config.BUCKET_MIN = 2
    config.BUCKET_MAX = 5
    for i in range(30):
        factory(name="rue blaise pascal", city="Lyon", lat=north(i / 100), lon=2)
        factory(name="rue blaise pascal", city="Ferney", lat=10, lon=20, importance=1)
    expected = factory(name="rue blaise pascal", city="Feyzin", lat=north(10), lon=2)
    results = search("rue blaise pascal fe", lat=40, lon=2, autocomplete=True)
    assert results[0].id == expected["id"]


def test_nearby_documents_should_not_stop_the_scan(factory, config):
    config.COMMON_THRESHOLD = 3
    config.INTERSECT_LIMIT = 5
    config.BUCKET_MIN = 2
    for i in range(10):
        factory(name=f"impasse du chemin {i}", lat=north(i / 10), lon=2)
    expected = factory(name="impasse chemin", lat=45, lon=4, importance=1)
    results = search("impasse chemin", lat=40, lon=2, autocomplete=True)
    assert results[0].id == expected["id"]


def test_nearby_words_should_not_be_completed_without_autocomplete(
    factory, config, far
):
    config.COMMON_THRESHOLD = 3
    far("rue de la mairie")
    far("rue de la mai")
    near = factory(name="rue de la mairie", lat=north(3), lon=2)
    results = search("rue de la mai", lat=40, lon=2, autocomplete=True)
    assert near["id"] in [r.id for r in results]
    results = search("rue de la mai", lat=40, lon=2, autocomplete=False)
    assert near["id"] not in [r.id for r in results]


@pytest.mark.parametrize("limit", [5, 30])
def test_nearby_documents_should_follow_the_limit(factory, config, far, limit):
    config.NEARBY_MAX = 5
    far("rue de la mairie")
    ids = {
        factory(name="rue de la mairie", lat=north(i / 10), lon=2)["id"]
        for i in range(40)
    }
    results = search("rue de la mairie", lat=40, lon=2, limit=limit)
    assert len(results) == limit
    assert {r.id for r in results} <= ids


def test_searches_with_a_center_should_not_leave_gathered_documents(factory, far):
    far("rue de la mairie")
    factory(name="rue de la mairie", lat=40, lon=2)
    assert search("rue de la mai", lat=40, lon=2, autocomplete=True)
    assert not DB.keys("gathered|*")


@pytest.mark.parametrize("far_count", [5, 20])
def test_nearby_name_being_typed_should_not_hide_the_whole_one(factory, far_count):
    for _ in range(far_count):
        factory(name="rue du chat", lat=43, lon=4, importance=0.5)
    for _ in range(30):
        factory(name="rue du chateau", lat=43, lon=4, importance=0.5)
    for i in range(12):
        factory(name="rue du chateau", lat=north(1 + i / 12), lon=2)
    expected = factory(name="rue du chat", lat=north(3), lon=2, importance=0.1)
    results = search("rue du chat", lat=40, lon=2, autocomplete=True)
    assert results[0].id == expected["id"]


def test_nearby_name_being_typed_should_not_hide_the_whole_address(factory):
    for i in range(12):
        factory(name="rue du chat", city="lyonnais", lat=north(i / 12), lon=2)
        factory(name=f"rue {i}", city="lyon", lat=43, lon=4, importance=0.5)
    for _ in range(30):
        factory(name="rue du chat", city="lyonnais", lat=43, lon=4, importance=0.5)
        factory(name="rue du chat", city="lyon", lat=43, lon=4, importance=0.5)
    expected = factory(name="rue du chat", city="lyon", lat=north(1.5), lon=2)
    results = search("rue du chat lyon", lat=40, lon=2, autocomplete=True)
    assert results[0].id == expected["id"]


@pytest.mark.parametrize("name", ["saint denis", "saint denis du val"])
@pytest.mark.parametrize("autocomplete", [True, False])
def test_nearby_common_names_should_not_hide_a_large_city(
    factory, config, name, autocomplete
):
    config.COMMON_THRESHOLD = 10
    for i in range(12):
        factory(name=name, type="locality", lat=north(12 + i / 12), lon=2)
    city = factory(
        name="saint denis", type="municipality", lat=45, lon=4, importance=1
    )
    results = search("saint denis", lat=40, lon=2, autocomplete=autocomplete)
    assert results[0].id == city["id"]


def test_frequent_words_being_typed_should_all_be_found_nearby(factory, config):
    config.COMMON_THRESHOLD = 12
    config.BUCKET_MAX = 20
    for _ in range(14):
        factory(name="rue mar", lat=10, lon=20, importance=0.5)
    ends = ["ie", "tin", "ne", "ais", "cel", "chal", "got", "iage", "seille", "ion"]
    for end in [*ends, "quis"]:
        for _ in range(14):
            factory(name=f"rue mar{end}", lat=10, lon=20, importance=0.5)
    for _ in range(12):
        factory(name="rue marguerite", lat=10, lon=20)
    expected = factory(name="rue marguerite", lat=north(0.1), lon=2)
    results = search("rue mar", lat=40, lon=2, autocomplete=True)
    assert results[0].id == expected["id"]


@pytest.mark.parametrize("filters", [{}, {"type": "municipality"}])
def test_large_city_being_typed_should_be_found_among_frequent_words(
    factory, config, filters
):
    config.COMMON_THRESHOLD = 12
    config.BUCKET_MAX = 20
    factory(name="mar", type="municipality", lat=10, lon=20)
    ends = ["ie", "tin", "ne", "ais", "cel", "chal", "got", "iage", "guerite", "ion"]
    for end in [*ends, "quis"]:
        for i in range(16):
            factory(name=f"saint mar{end} {i}", type="municipality", lat=10, lon=20)
    for i in range(13):
        factory(name=f"rue {i}", city="marseille", lat=43, lon=5)
    city = {"name": "marseille", "type": "municipality", "importance": 0.8}
    expected = factory(lat=43, lon=5, **city)
    results = search("mar", lat=40, lon=2, autocomplete=True, **filters)
    assert expected["id"] in [r.id for r in results]


@pytest.mark.parametrize("autocomplete", [True, False])
def test_nearby_document_without_the_name_should_not_stop_the_search(
    factory, config, autocomplete
):
    config.COMMON_THRESHOLD = 3
    config.INTERSECT_LIMIT = 5
    for _ in range(505):
        factory(name="eglise", lat=10, lon=20, importance=0.5)
        factory(name="place", lat=10, lon=20, importance=0.5)
    factory(name="place du puits", city="eglise neuve", lat=north(15), lon=2)
    expected = factory(name="place eglise", lat=45, lon=4)
    results = search("place eglise", lat=40, lon=2, autocomplete=autocomplete)
    assert results[0].id == expected["id"]


@pytest.mark.parametrize("autocomplete", [True, False])
def test_unknown_last_word_should_be_completed(factory, config, autocomplete):
    config.COMMON_THRESHOLD = 30
    config.BUCKET_MAX = 20
    for _ in range(35):
        factory(name="chemin des vignobles", lat=10, lon=20)
    expected = factory(name="chemin des vignes", lat=north(30), lon=2, importance=0.8)
    results = search("chemin des vign", lat=40, lon=2, autocomplete=autocomplete)
    assert results[0].id == expected["id"]


def _names(query):
    found = search(query, lat=40, lon=2, autocomplete=True)
    return [r.name for r in found]


@pytest.mark.skipif(not hasattr(os, "fork"), reason="No fork on this system")
def test_forked_processes_should_not_share_searches(factory):
    words = ["mairie", "chateau", "moulin", "gare"]
    for word in words:
        for i in range(60):
            factory(name=f"rue {word} {i}", lat=north(i / 100), lon=2)
    queries = [word[:4] for word in words]
    expected = [_names(query) for query in queries]
    with multiprocessing.get_context("fork").Pool(4) as pool:
        assert pool.map(_names, queries * 100, chunksize=1) == expected * 100


def test_whole_name_dropped_by_a_first_lookup_should_be_found(factory, config):
    config.COMMON_THRESHOLD = 150
    # "chat" and "rue" match many documents, "chat", "rue" and "du" a few ones.
    for _ in range(120):
        factory(name="rue vieux chat noir", lat=43, lon=4)
        factory(name="chemin du lac", lat=43, lon=4)
        factory(name="place du lac", lat=43, lon=4)
    for _ in range(20):
        factory(name="rue du chat", lat=43, lon=4, importance=0.5)
    for _ in range(30):
        factory(name="rue du chateau", lat=43, lon=4, importance=0.5)
    for i in range(12):
        factory(name="rue du chateau", lat=north(1 + i / 12), lon=2)
    expected = factory(name="rue du chat", lat=north(3), lon=2, importance=0.1)
    results = search("rue du chat", lat=40, lon=2, autocomplete=True)
    assert results[0].id == expected["id"]


@pytest.mark.parametrize("km", [8, 17])
def test_nearby_names_that_start_with_the_query_are_not_enough(factory, km):
    for i in range(105):
        importance = 0.5 if i < 60 else 0.1
        factory(name="rue du chat", lat=43, lon=4, importance=importance)
    for i in range(12):
        factory(name=f"rue du chat noir {i}", lat=north(5 + i / 12), lon=2)
    expected = factory(name="rue du chat", lat=north(km), lon=2, importance=0.3)
    results = search("rue du chat", lat=40, lon=2, autocomplete=True)
    assert results[0].id == expected["id"]


@pytest.mark.parametrize("autocomplete", [True, False])
def test_nearby_street_with_an_unknown_last_word_should_be_found(
    factory, config, autocomplete
):
    config.COMMON_THRESHOLD = 100
    config.BUCKET_MAX = 20
    for _ in range(110):
        factory(name="rue de la mairie", lat=43, lon=4)
    for _ in range(50):
        factory(
            name="rue de la gare", city="vigneux", lat=43, lon=4, importance=0.5
        )
    near = factory(name="rue de la vigne", lat=north(3), lon=2, importance=0.1)
    results = search("rue de la vign", lat=40, lon=2, autocomplete=autocomplete)
    assert results[0].id == near["id"]


@pytest.mark.parametrize("unrelated", [False, True])
def test_far_name_missed_by_the_scan_should_be_found(factory, config, unrelated):
    config.COMMON_THRESHOLD = 10
    for _ in range(505):
        factory(name="denis", lat=43, lon=4)
    for _ in range(530):
        factory(name="saint", lat=43, lon=4)
        factory(name="rue", lat=43, lon=4)
    if unrelated:
        factory(name="denis", city="saint rue", lat=43, lon=4, importance=1)
    for i in range(12):
        factory(name=f"rue saint denis du val {i}", lat=north(12 + i / 12), lon=2)
    far = factory(name="rue saint denis", lat=45, lon=4, importance=1)
    results = search("rue saint denis", lat=40, lon=2, autocomplete=True)
    assert results[0].id == far["id"]


def test_many_nearby_names_that_start_with_the_query_are_not_enough(factory):
    for i in range(110):
        importance = 0.5 if i < 60 else 0.1
        factory(name="rue du chat", lat=43, lon=4, importance=importance)
    for i in range(45):
        factory(name=f"rue du chat {i}", lat=north(5), lon=2)
    expected = factory(name="rue du chat", lat=north(17), lon=2, importance=0.3)
    results = search("rue du chat", lat=40, lon=2, autocomplete=True)
    assert results[0].id == expected["id"]


@pytest.mark.parametrize("autocomplete", [True, False])
def test_two_unknown_words_should_not_stop_the_search(factory, config, autocomplete):
    config.COMMON_THRESHOLD = 10
    for _ in range(12):
        factory(name="place de la marti", lat=43, lon=5)
        factory(name="rue de la martin", lat=43, lon=5)
    near = factory(name="impasse de la marti", lat=north(4), lon=2)
    results = search("impass ede la marti", lat=40, lon=2, autocomplete=autocomplete)
    assert results[0].id == near["id"]


@pytest.fixture
def frequent_words(factory, config):
    """More streets with "rue" and "de" than a search can score."""
    config.COMMON_THRESHOLD = 10
    config.BUCKET_MAX = 10
    for i in range(15):
        factory(name=f"rue de ville{i}", lat=43, lon=5, importance=1)


def test_unknown_word_is_corrected_among_frequent_words(factory, frequent_words):
    expected = factory(name="rue de tinseau")
    results = search("rue de tinseua")
    assert results[0].id == expected["id"]


def test_first_letters_of_a_word_are_not_corrected(factory, config):
    config.COMMON_THRESHOLD = 10
    config.BUCKET_MAX = 10
    for i in range(12):
        factory(name="rue de sir john", city=f"Ville{i}")
    factory(name="rue de siam", importance=1)
    assert search("rue de si")[0].name == "rue de siam"


def test_all_the_corrected_streets_are_not_lost(factory, frequent_words):
    for i in range(12):
        factory(name="rue de tinseau", city=f"Ville{i}")
    results = search("rue de tinseua", limit=5)
    assert len(results) == 5
    assert {r.name for r in results} == {"rue de tinseau"}


def test_street_near_the_center_is_found_along_with_corrected_ones(
    factory, frequent_words
):
    for i in range(12):
        factory(name="rue de menhir", city=f"Ville{i}", lat=43, lon=5)
    near = factory(name="rue de manoir", lat=north(2), lon=2)
    # One letter away from "menhir", two from "manoir".
    results = search("rue de manhir", lat=40, lon=2, limit=5)
    assert results[0].id == near["id"]


@pytest.mark.parametrize("autocomplete", [True, False])
def test_misspelled_street_is_found_with_a_wrong_article(
    factory, config, frequent_words, autocomplete
):
    for i in range(10):
        factory(name=f"route de bourg{i}")
    for i in range(15):
        factory(name=f"chemin du bois{i}")
    factory(name="route du pupion", postcode="79100")
    expected = factory(name="route de puyraveau", postcode="79100")
    results = search(
        "route du pyuraveau", postcode="79100", autocomplete=autocomplete
    )
    assert results[0].id == expected["id"]


def test_unknown_word_does_not_matter_when_another_is_not_frequent(
    factory, frequent_words
):
    expected = factory(name="rue de tinseau", city="Peltre")
    results = search("rue de brizjzzj peltre")
    assert results[0].id == expected["id"]


def test_street_near_the_center_is_found_with_an_unknown_word(
    factory, config, monkeypatch
):
    config.COMMON_THRESHOLD = 2
    near = factory(name="rue des routes", lat=north(2), lon=2)
    for city in ("Lille", "Caen", "Brest"):
        far = factory(name="rue des routes", city=city, lat=43, lon=5)
    # As when only some of the documents are read: see zinter.lua.
    ids = [f"d|{far['_id']}".encode()]
    monkeypatch.setattr(scripts, "zinter", lambda keys, args: ids)
    results = search(
        "rue des routes brizjzzj", lat=40, lon=2, limit=1, autocomplete=False
    )
    assert results[0].id == near["id"]


def test_corrected_word_does_not_hide_the_street(factory, config):
    config.COMMON_THRESHOLD = 2
    for city in ("Lille", "Caen", "Brest"):
        factory(name="rue des frances", city=city)
    factory(name="ancien passage du menhir et de la rue haute des longues frances")
    results = search("rue des frances menhri", limit=1)
    assert [r.name for r in results] == ["rue des frances"]
