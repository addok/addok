import random

import pytest

from addok.core import reverse
from addok.db import DB
from addok.ds import DS
from addok.helpers import haversine_distance, nearest
from addok.helpers.results import score_by_importance


def test_reverse_return_closer_point(factory):
    factory(lat=78.23, lon=-15.23)
    good = factory(lat=48.234545, lon=5.235445)
    assert reverse(lat=48.234545, lon=5.235445)[0].id == good["id"]


def test_reverse_skips_a_missing_document(factory):
    missing = factory(lat=48.234545, lon=5.235445)
    good = factory(lat=48.234546, lon=5.235446)
    DS.remove("d|{}".format(missing["_id"]))
    results = reverse(lat=48.234545, lon=5.235445, limit=2)
    assert [r.id for r in results] == [good["id"]]


def test_reverse_can_be_verbose(factory):
    good = factory(lat=48.234545, lon=5.235445)
    assert reverse(lat=48.234545, lon=5.235445, verbose=True)[0].id == good["id"]


def test_reverse_return_housenumber(factory):
    factory(housenumbers={"24": {"lat": 48.234545, "lon": 5.235445, "key": "value"}})
    results = reverse(lat=48.234545, lon=5.235445)
    assert results[0].housenumber == "24"
    assert results[0].type == "housenumber"
    assert results[0].key == "value"
    assert not results[0].raw


def test_reverse_can_be_limited(factory):
    factory(lat=48.234545, lon=5.235445)
    factory(lat=48.234546, lon=5.235446)
    results = reverse(lat=48.234545, lon=5.235445)
    assert len(results) == 1
    results = reverse(lat=48.234545, lon=5.235445, limit=2)
    assert len(results) == 2


def test_reverse_can_be_filtered(factory):
    factory(lat=48.234545, lon=5.235445, type="street")
    factory(lat=48.234546, lon=5.235446, type="city")
    results = reverse(lat=48.234545, lon=5.235445, type="city")
    assert len(results) == 1
    assert results[0].type == "city"


def test_reverse_supports_multi_value_filter(factory):
    """Test that reverse geocoding supports multi-value filters with OR logic"""
    street = factory(lat=48.234545, lon=5.235445, type="street")
    city = factory(lat=48.234546, lon=5.235446, type="city")
    locality = factory(lat=48.234547, lon=5.235447, type="locality")
    results = reverse(lat=48.234545, lon=5.235445, type=["street", "city"], limit=10)
    assert len(results) == 2
    ids = {r.id for r in results}
    assert street["id"] in ids
    assert city["id"] in ids
    assert locality["id"] not in ids


def test_reverse_multi_filter_combination(factory):
    """Test that reverse geocoding combines multiple filters with AND logic"""
    match1 = factory(lat=48.234545, lon=5.235445, type="street", postcode="75001")
    match2 = factory(lat=48.234546, lon=5.235446, type="city", postcode="75001")
    no_match = factory(lat=48.234547, lon=5.235447, type="street", postcode="75002")
    results = reverse(
        lat=48.234545, lon=5.235445, type=["street", "city"], postcode="75001", limit=10
    )
    assert len(results) == 2
    ids = {r.id for r in results}
    assert match1["id"] in ids
    assert match2["id"] in ids
    assert no_match["id"] not in ids


def test_reverse_should_not_return_housenumber_if_filtered(factory):
    factory(
        lat=48.234544,
        lon=5.235444,
        housenumbers={"24": {"lat": 48.234545, "lon": 5.235445}},
    )
    results = reverse(lat=48.234545, lon=5.235445, type="street")
    assert results[0].type == "street"
    results = reverse(lat=48.234545, lon=5.235445)
    assert results[0].type == "housenumber"
    results = reverse(lat=48.234545, lon=5.235445, type="housenumber")
    assert results[0].type == "housenumber"


def test_reverse_should_enforce_housenumber_if_filtered(factory):
    factory(
        lat=48.234544,
        lon=5.235444,
        housenumbers={"24": {"lat": 48.234545, "lon": 5.235445}},
    )
    results = reverse(lat=48.234544, lon=5.235444, type="housenumber")
    assert results[0].type == "housenumber"


def test_reverse_housenumber_with_multivalue_filter_including_housenumber(factory):
    """Test that housenumber is returned when type filter includes 'housenumber' in a list"""
    factory(
        lat=48.234544,
        lon=5.235444,
        housenumbers={"24": {"lat": 48.234545, "lon": 5.235445}},
    )
    # When type filter is a list containing "housenumber", it should return housenumber
    results = reverse(lat=48.234545, lon=5.235445, type=["housenumber", "street"])
    assert results[0].type == "housenumber"
    assert results[0].housenumber == "24"


def test_reverse_housenumber_excluded_with_multivalue_filter(factory):
    """Test that housenumber is NOT returned when type filter doesn't include 'housenumber'"""
    factory(
        lat=48.234544,
        lon=5.235444,
        housenumbers={"24": {"lat": 48.234545, "lon": 5.235445}},
    )
    # When type filter is a list NOT containing "housenumber", it should return street
    results = reverse(lat=48.234545, lon=5.235445, type=["street", "locality"])
    assert results[0].type == "street"


def test_reverse_only_housenumber_not_enforced_with_multivalue_filter(factory):
    """Test that only_housenumber mode is NOT active with multi-value filters"""
    factory(
        lat=48.234544,
        lon=5.235444,
        housenumbers={"24": {"lat": 48.234545, "lon": 5.235445}},
    )
    # When type filter contains housenumber AND other types, should not enforce housenumber-only
    # (i.e., should return street if it's closer to the exact point)
    results = reverse(lat=48.234544, lon=5.235444, type=["housenumber", "street"])
    # Should return street since it's at the exact coordinates
    assert results[0].type == "street"


def test_reverse_is_ordered_by_distance_whatever_the_scores(factory, config):
    factory(name="near", lat=48.2341, lon=5.235, importance=0)
    factory(name="important", lat=48.2342, lon=5.235, importance=1)
    config.REVERSE_RESULT_PROCESSORS = [
        *config.REVERSE_RESULT_PROCESSORS,
        score_by_importance,
    ]
    results = reverse(lat=48.234, lon=5.235, limit=2)
    assert results[1].score > results[0].score
    assert [r.name for r in results] == ["near", "important"]


def test_same_distances_are_ordered_by_id(factory):
    for _id in ("c", "a", "b"):
        factory(_id=_id, lat=48.234545, lon=5.235445)
    results = reverse(lat=48.234545, lon=5.235445, limit=3)
    assert [r._id for r in results] == ["a", "b", "c"]


def names(results):
    return [(r.name, r.housenumber) for r in results]


def test_reverse_gives_each_housenumber_nearest_first(factory):
    # See #545.
    factory(
        name="rue A",
        lat=48.2300,
        lon=5.235,
        housenumbers={
            "1": {"lat": 48.2341, "lon": 5.235},
            "3": {"lat": 48.2343, "lon": 5.235},
        },
    )
    factory(
        name="rue B",
        lat=48.2390,
        lon=5.235,
        housenumbers={"12": {"lat": 48.2342, "lon": 5.235}},
    )
    results = reverse(lat=48.234, lon=5.235, limit=5)
    assert names(results) == [("rue A", "1"), ("rue B", "12"), ("rue A", "3")]
    assert [round(r.distance) for r in results] == [11, 22, 33]


def test_reverse_gives_the_street_too_when_nearer_than_its_housenumbers(factory):
    housenumbers = {
        "1": {"lat": 48.2342, "lon": 5.235},
        "3": {"lat": 48.2343, "lon": 5.235},
    }
    factory(name="rue A", lat=48.2341, lon=5.235, housenumbers=housenumbers)
    results = reverse(lat=48.234, lon=5.235, limit=5)
    assert names(results) == [("rue A", None), ("rue A", "1"), ("rue A", "3")]
    assert [r.type for r in results] == ["street", "housenumber", "housenumber"]


def test_reverse_looks_for_the_nearest_farther_and_farther(factory):
    factory(name="far", lat=48.29, lon=5.235)  # 5.6 km away.
    assert names(reverse(lat=48.24, lon=5.235)) == [("far", None)]
    factory(name="near", lat=48.25, lon=5.235)  # 1.1 km away.
    assert names(reverse(lat=48.24, lon=5.235)) == [("near", None)]


def test_reverse_returns_nothing_beyond_the_maximum_distance(factory, config):
    factory(name="far", lat=48.29, lon=5.235)  # 5.6 km away.
    assert not reverse(lat=48.24, lon=5.235, max_distance=5000)
    assert reverse(lat=48.24, lon=5.235, max_distance=6000)
    config.REVERSE_MAX_DISTANCE = 5000
    assert not reverse(lat=48.24, lon=5.235)
    assert reverse(lat=48.24, lon=5.235, max_distance=6000)


def test_reverse_does_not_load_a_whole_town_to_find_its_nearest_street(
    factory, monkeypatch
):
    for i in range(100):
        factory(name=f"rue {i}", lat=48.2 + i / 1000, lon=5.2 + i % 10 / 1000)
    loaded = []

    def get_documents(*keys):
        loaded.extend(keys)
        return DOCUMENTS(*keys)

    DOCUMENTS = nearest.get_documents
    monkeypatch.setattr(nearest, "get_documents", get_documents)
    # 5.6 km south of the nearest one.
    assert names(reverse(lat=48.15, lon=5.2)) == [("rue 0", None)]
    assert 1 <= len(loaded) <= 16


def test_reverse_finds_a_rare_type_among_many_documents(factory):
    for i in range(100):
        factory(name=f"rue {i}", lat=48.2 + i / 10000, lon=5.2)
    factory(name="lieu-dit", type="locality", lat=48.25, lon=5.2)
    results = reverse(lat=48.2, lon=5.2, type="locality", limit=5)
    assert names(results) == [("lieu-dit", None)]


def test_reverse_goes_on_when_a_processor_removes_a_result(factory, config):
    for i in range(30):
        factory(name=f"rue {i}", lat=48.2 + i / 1000, lon=5.2)

    def only_even(helper, result):
        return int(result.name.split()[1]) % 2 == 0

    config.REVERSE_RESULT_PROCESSORS = [only_even, *config.REVERSE_RESULT_PROCESSORS]
    results = reverse(lat=48.2, lon=5.2, limit=10)
    assert [r.name for r in results] == [f"rue {i}" for i in range(0, 20, 2)]


def test_reverse_results_of_a_same_street_do_not_mix(factory):
    factory(
        name="rue A",
        housenumbers={
            "1": {"lat": 48.2341, "lon": 5.235, "key": "one"},
            "3": {"lat": 48.2342, "lon": 5.235, "other": "three"},
        },
    )
    one, three = reverse(lat=48.234, lon=5.235, limit=2)
    assert (one.key, one.other, one.lat) == ("one", "", 48.2341)
    assert (three.key, three.other, three.lat) == ("", "three", 48.2342)


def test_reverse_processors_see_all_the_housenumbers(factory, config):
    factory(
        housenumbers={
            "1": {"lat": 48.2341, "lon": 5.235},
            "3": {"lat": 48.2342, "lon": 5.235},
        },
    )
    seen = []

    def spy(helper, result):
        seen.append([data["raw"] for data in result.housenumbers.values()])

    config.REVERSE_RESULT_PROCESSORS = [*config.REVERSE_RESULT_PROCESSORS, spy]
    results = reverse(lat=48.234, lon=5.235, limit=2)
    assert seen == [["1", "3"], ["1", "3"]]
    assert not results[0].raw


def test_reverse_works_across_the_180th_meridian(factory):
    factory(name="west", lat=-16.8, lon=179.98)
    factory(name="east", lat=-16.8, lon=-179.99)
    results = reverse(lat=-16.8, lon=179.999, limit=5)
    assert [r.name for r in results] == ["east", "west"]
    results = reverse(lat=-16.8, lon=180, limit=5)
    assert [r.name for r in results] == ["east", "west"]


def test_reverse_reads_more_cells_far_from_the_equator(factory):
    # 19 km east: five cells of precision 4 away, instead of one in France.
    factory(name="far", lat=84, lon=1.6346)
    assert names(reverse(lat=84, lon=0, max_distance=19500)) == [("far", None)]


def test_reverse_works_on_an_index_without_coarse_cells(factory):
    factory(name="near", lat=48.2401, lon=5.235)
    factory(name="far", lat=48.29, lon=5.235)
    for key in DB.keys("g|*"):
        if len(key) < len("g|") + 7:
            DB.delete(key)
    assert names(reverse(lat=48.24, lon=5.235, limit=5)) == [("near", None)]


def test_reverse_works_without_coarse_precisions(factory, config):
    config.GEOHASH_COARSE_PRECISIONS = []
    factory(name="near", lat=48.2403, lon=5.235)
    factory(name="far", lat=48.29, lon=5.235)
    assert names(reverse(lat=48.24, lon=5.235, limit=5)) == [("near", None)]


@pytest.mark.parametrize("coarse", [[6, 5, 4], [5, 4], [6, 4]], ids=str)
def test_reverse_is_the_same_as_reading_everything(factory, config, coarse):
    config.GEOHASH_COARSE_PRECISIONS = coarse
    rng = random.Random(3)

    def around(spread):
        return {
            "lat": round(48 + rng.gauss(0, spread), 6),
            "lon": round(5 + rng.gauss(0, spread), 6),
        }

    points = []
    for i in range(150):
        type_ = rng.choice(["street", "street", "street", "locality"])
        spread = rng.choice([0.002, 0.02, 0.2])
        numbers = {str(n): around(spread) for n in range(rng.choice([0, 0, 3, 8]))}
        doc = factory(name=str(i), type=type_, housenumbers=numbers, **around(spread))
        points.append((doc, type_, numbers))

    def expected(center, type_, limit, max_distance):
        def distance(point):
            return haversine_distance((point["lat"], point["lon"]), center)

        found = []
        for doc, doc_type, numbers in points:
            own = []
            if type_ in (None, "housenumber"):
                own = [(distance(p), doc["name"], n) for n, p in numbers.items()]
            if type_ in (None, doc_type):
                away = distance(doc)
                if not own or away < min(own)[0]:
                    own.append((away, doc["name"], None))
            found.extend(own)
        found = sorted(f for f in found if f[0] * 1000 <= max_distance)[:limit]
        return [(name, number) for _, name, number in found]

    for _ in range(60):
        lat, lon = around(rng.choice([0.002, 0.05, 0.3])).values()
        for type_ in (None, "housenumber", "street", "locality"):
            limit, max_distance = rng.choice([1, 5, 40]), rng.choice([300, 5000, 19000])
            filters = {"type": type_} if type_ else {}
            results = reverse(lat, lon, limit, max_distance=max_distance, **filters)
            assert names(results) == expected((lat, lon), type_, limit, max_distance)
