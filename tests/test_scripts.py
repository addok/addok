import random

import pytest

from addok.db import DB
from addok.helpers import cells, scripts
from addok.helpers.index import name_scores


def test_zinter(factory):
    docs = (
        factory(name="rue de la monnaie", city="Vitry"),
        factory(name="La monnaye", city="Saint-Loup-Cammas"),
        factory(name="rue de la monnaie", city="Paris", importance=1),
        factory(name="rue de la monnaie", city="Condom", importance=0.9),
    )
    results = scripts.zinter(keys=["w|monnaie", "w|rue", "w|de"], args=["tmp", 2])
    assert results == [
        "d|{}".format(docs[2]["_id"]).encode(),
        "d|{}".format(docs[3]["_id"]).encode(),
    ]
    results = scripts.zinter(keys=["w|monnaie", "w|rue", "w|de"], args=["tmp", 3])
    assert results == [
        "d|{}".format(docs[2]["_id"]).encode(),
        "d|{}".format(docs[3]["_id"]).encode(),
        "d|{}".format(docs[0]["_id"]).encode(),
    ]


def test_order_by_frequency(factory):
    factory(name="rue de la monnaie", city="Vitry")
    factory(name="rue des lilas", city="Vitry")
    factory(name="rue des figues", city="Vitry")
    factory(name="rue des lilas", city="Pantin")
    assert scripts.order_by_frequency(
        keys=["w|monnaie", "w|lilas", "w|vitry", "w|rue"]
    ) == [b"w|rue", b"w|vitry", b"w|lilas", b"w|monnaie"]


def test_order_by_max_score(factory):
    factory(name="rue de la monnaie", city="Vitry")
    factory(name="rue des lilas", city="Vitry")
    factory(name="rue des figues", city="Vitry")
    factory(name="rue des lilas", city="Pantin")
    factory(name="Vitry", importance=0.5)
    keys = ["w|monnaie", "w|lilas", "w|vitry", "w|rue"]
    assert scripts.order_by_max_score(keys=keys)[0] == b"w|vitry"



def test_order_by_frequency_breaks_ties_by_name(factory):
    # Keys come from a set, in any order: equal frequencies must not depend on it.
    factory(name="rue des lilas")
    factory(name="rue des figues")
    keys = ["w|lilas", "w|figues"]
    assert scripts.order_by_frequency(keys=keys) == [b"w|figues", b"w|lilas"]
    assert scripts.order_by_frequency(keys=keys[::-1]) == [b"w|figues", b"w|lilas"]


def test_order_by_max_score_breaks_ties_by_name(factory):
    factory(name="rue des lilas")
    factory(name="rue des figues")
    keys = ["w|lilas", "w|figues"]
    assert scripts.order_by_max_score(keys=keys) == [b"w|figues", b"w|lilas"]
    assert scripts.order_by_max_score(keys=keys[::-1]) == [b"w|figues", b"w|lilas"]


def test_order_by_frequency_breaks_ties_byte_by_byte():
    # Lua compares strings with the locale of the Redis server, where "a" may
    # come before "B". Absent keys all have a frequency of 0.
    keys = ["w|a", "w|f", "w|é", "w|B"]
    expected = [b"w|B", b"w|a", b"w|f", "w|é".encode()]
    assert scripts.order_by_frequency(keys=keys) == expected


def test_order_by_max_score_breaks_ties_byte_by_byte():
    keys = ["w|a", "w|f", "w|é", "w|B"]
    expected = [b"w|B", b"w|a", b"w|f", "w|é".encode()]
    assert scripts.order_by_max_score(keys=keys) == expected


# zinter_top.lua must return what zinter.lua returns. Its arguments 3 to 5
# (SMALL, BUDGET, CHUNK) let it walk small sets: SMALL 0 takes the walk
# whenever it may, a small CHUNK crosses many chunk boundaries, a small BUDGET
# makes it give up and fall back to ZINTERSTORE.
WALK = ["0", "1000000", "2"]


def zinter_both(keys, limit, *overrides):
    expected = scripts.zinter(keys=keys, args=["tmp", limit])
    return expected, scripts.zinter_top(keys=keys, args=["tmp", limit, *overrides])


def test_zinter_top_gives_the_zinter_result_on_random_sets():
    rng = random.Random(927)
    letters = ["a", "B", "b", "é", "0", "z"]
    for trial in range(400):
        DB.flushdb()
        size = rng.randint(1, 60)
        names = {
            "d|" + "".join(rng.choices(letters, k=rng.randint(1, 3)))
            for _ in range(size)
        }
        kind = rng.choice(["ties", "floats", "signed", "tenths"])
        scores = {
            "ties": lambda: float(rng.randint(0, 3)),
            "floats": lambda: rng.random(),
            "signed": lambda: rng.uniform(-2, 2) if rng.random() < 0.8 else 0.0,
            "tenths": lambda: rng.randint(0, 9) / 10,
        }[kind]
        DB.zadd("w|word", {name: scores() for name in names})
        filters = []
        for i in range(rng.randint(1, 3)):
            members = [n for n in names if rng.random() < rng.random()]
            members += ["x|{}".format(j) for j in range(rng.randint(0, 2 * size))]
            if members:
                DB.sadd("f|{}".format(i), *members)
            filters.append("f|{}".format(i))
        limit = rng.randint(1, len(names) + 3)
        budget = rng.choice(["1000000", str(rng.randint(1, 40))])
        chunk = str(rng.randint(1, 8))
        expected, got = zinter_both(["w|word"] + filters, limit, "0", budget, chunk)
        assert got == expected, (trial, kind, limit, budget, chunk)


def test_zinter_top_breaks_ties_byte_by_byte():
    names = ["d|a", "d|B", "d|é", "d|b", "d|A", "d|0"]
    DB.zadd("w|word", {name: 1.0 for name in names})
    DB.sadd("f|filter", *names, "x|1", "x|2")
    expected, got = zinter_both(["w|word", "f|filter"], 3, *WALK)
    highest = sorted(names, key=str.encode, reverse=True)[:3]
    assert got == expected == [n.encode() for n in highest]


# Two scores one step apart, for which the order of the additions matters:
# (1 + z) + 1 ties where 2 + z does not (A), or the other way round (B).
A = (0.3376810485944316, 0.33768104859443177)
B = (0.08701568485084421, 0.08701568485084424)
SMALL = ["d|a", "d|b"]
LARGE = ["d|a", "d|b", "d|c", "x|1", "x|2"]


@pytest.mark.parametrize(
    "scores,filters,winner",
    [
        # Filters of 2 and 5 around the word (3): ZINTERSTORE adds 1, the
        # word, then 1.
        (A, {"f|small": SMALL, "f|large": LARGE}, b"d|b"),  # Tie, by name.
        (B, {"f|small": SMALL, "f|large": LARGE}, b"d|a"),
        # Two filters of 2, smaller than the word: 1, 1, then the word.
        (A, {"f|one": SMALL, "f|two": SMALL}, b"d|a"),
        (B, {"f|one": SMALL, "f|two": SMALL}, b"d|b"),  # Tie, by name.
    ],
)
def test_zinter_top_adds_scores_in_the_order_of_zinterstore(scores, filters, winner):
    low, high = scores
    DB.zadd("w|word", {"d|b": low, "d|a": high, "d|c": 0})
    for key, members in filters.items():
        DB.sadd(key, *members)
    keys = ["w|word"] + list(filters)
    for chunk in ("1", "2", "3"):
        # Chunks of 1: "d|a" is read alone first, and a tie with "d|b" must
        # not stop the walk.
        expected, got = zinter_both(keys, 1, "0", "1000000", chunk)
        assert got == expected == [winner], chunk


def test_zinter_top_with_a_missing_key():
    DB.zadd("w|word", {"d|a": 1, "d|b": 2})
    DB.sadd("f|filter", "d|a", "d|b", "x|1")
    for keys in (["w|word", "f|missing"], ["w|missing", "f|filter"]):
        expected, got = zinter_both(keys, 10, *WALK)
        assert got == expected == []


def test_zinter_top_falls_back_on_a_filter_that_is_not_a_set():
    DB.zadd("w|word", {"d|a": 1, "d|b": 2, "d|c": 3})
    DB.zadd("w|other", {"d|a": 5, "d|b": 1})
    expected, got = zinter_both(["w|word", "w|other"], 10, *WALK)
    assert got == expected == [b"d|a", b"d|b"]


def test_zinter_top_with_a_filter_of_the_size_of_the_word():
    DB.zadd("w|word", {"d|a": 1, "d|b": 2, "d|c": 3})
    DB.sadd("f|filter", "d|a", "d|c", "x|1")
    expected, got = zinter_both(["w|word", "f|filter"], 10, *WALK)
    assert got == expected == [b"d|c", b"d|a"]


def test_zinter_top_with_a_filter_of_the_size_of_the_word_among_others():
    # With two filters, the order of the additions matters: d|a or d|b comes
    # first depending on it, and zinterstore does not define it when the word
    # and a filter have the same size.
    DB.zadd("w|word", {"d|b": 0.3376810485944316, "d|a": 0.33768104859443177})
    DB.zadd("w|word", {"d|z": -5})
    DB.sadd("f|same", "d|a", "d|b", "x|1")
    DB.sadd("f|other", "d|a", "d|b")
    keys = ["w|word", "f|same", "f|other"]
    expected, got = zinter_both(keys, 1, *WALK)
    assert got == expected


def test_zinter_top_with_infinite_scores():
    inf = float("inf")
    DB.zadd("w|word", {"d|a": inf, "d|b": inf, "d|c": -inf, "d|d": 0})
    DB.sadd("f|filter", "d|a", "d|b", "d|c", "d|d", "x|1")
    for limit in (1, 2, 3, 10):
        expected, got = zinter_both(["w|word", "f|filter"], limit, *WALK)
        assert got == expected


def test_nearby(factory):
    def add(name, lat, **kwargs):
        doc = factory(name=name, lat=lat, lon=2, **kwargs)
        return "d|{}".format(doc["_id"]).encode()

    # Around (40, 2): within the cells of precision 7 and 6.
    near = add("rue de la mairie", 40)
    important = add("rue de la mairie", 40, importance=1)
    farther = add("rue de la mairie", 40.006, importance=1)
    house = add("rue de la maison", 40.006)
    add("place de la gare", 40)
    add("rue de la mairie", 48)
    around = [f"g|{cell}" for cell in next(cells.neighborhood(40, 2))]

    def nearby(words, limit, completions=()):
        return scripts.nearby(
            keys=[*words, *around, *completions],
            args=["tmp", len(words), len(around), limit],
        )

    words = ["w|rue", "w|mairie"]
    # The nearest cells first, then the best scores. The limit is for each
    # precision, whose cells also hold what the finer ones gave.
    assert nearby(words, 10) == [important, near, farther]
    assert nearby(words, 1) == [important, farther]
    assert nearby(["w|rue"], 10) == [important, near, farther, house]
    completions = ["w|maison", "w|mairie"]
    assert nearby(["w|rue"], 10, completions) == [important, near, farther, house]
    assert nearby(["w|rue"], 10, ["w|maison"]) == [house]
    assert nearby([], 10, ["w|mairie"]) == [important, near, farther]
    assert not DB.keys("tmp*")


def test_gather(factory):
    def add(name, **kwargs):
        return "d|{}".format(factory(name=name, **kwargs)["_id"]).encode()

    town_hall, house = add("rue mairie"), add("rue maison", importance=1)
    both = add("rue mairie maison")
    other = add("place mairie")

    def gather(words, completions, limit=100):
        count, left = scripts.gather(
            keys=words + completions, args=["dest", len(words), limit]
        )
        ids = DB.zrevrange("dest", 0, -1)
        assert count == len(ids)
        return ids, left

    completions = ["w|mairie", "w|maison"]
    assert gather(["w|rue"], completions) == ([house, town_hall, both], [])
    ids, left = gather([], completions)
    assert set(ids) == {town_hall, house, both, other}
    # Rarest completions first: "mairie" has 3 documents, "maison" has 2.
    assert gather(["w|rue"], completions, 4) == ([house, both], [b"w|mairie"])
    assert 0 < DB.ttl("dest") <= 10
    assert DB.keys("dest*") == [b"dest"]
    assert scripts.gather(keys=["w|rue", "w|mairie"], args=["empty", 1, 1]) == [
        0,
        [b"w|mairie"],
    ]
    assert not DB.exists("empty")


def test_gather_many_completions():
    # More than Lua can unpack at once.
    pipe = DB.pipeline()
    for i in range(9000):
        pipe.zadd(f"w|word{i}", {f"d|{i}": i, "d|shared": i})
    pipe.execute()
    count, left = scripts.gather(
        keys=[f"w|word{i}" for i in range(9000)], args=["dest", 0, 100000]
    )
    assert (count, left) == (9001, [])
    assert DB.zscore("dest", "d|shared") == 8999


def test_zinter_reads_names_when_all_the_sets_are_large():
    # The best ones of "loire" have a name of one word, too short to have both.
    DB.zadd("w|loire", {**{f"d{i}": 4.1 for i in range(4000)}, "street": 2})
    DB.zadd("w|rue", {**{f"r{i}": 2 for i in range(4000)}, "street": 2})
    args = ["tmp", 10, 100, 1, *name_scores(2, 2)]
    results = scripts.zinter(keys=["w|loire", "w|rue"], args=args)
    assert results == [b"street"]


def test_zinter_reads_names_with_filter(factory):
    street = factory(name="rue de paris", type="street", city="Cergy")
    factory(name="rue de paris", type="locality", city="Lille")
    for name in ("rue haute", "rue basse"):
        factory(name=name, type="street")
    keys = ["w|rue", "w|de", "f|type|street"]
    results = scripts.zinter(keys=keys, args=["tmp", 10, 2, 1, *name_scores(2, 2)])
    assert results == [f"d|{street['_id']}".encode()]


@pytest.mark.parametrize("wanted,expected", [(1, ["other"]), (2, ["street", "other"])])
def test_zinter_intersects_large_sets_when_too_few_names_are_read(wanted, expected):
    # Too many names of two words to read them all, and "street" is among the last.
    names = [f"n{i:05}" for i in range(10001)]
    DB.zadd("w|rue", {**{f"r{n}": 2.04 for n in names}, "street": 2, "other": 2.05})
    DB.zadd("w|haute", {**{f"h{n}": 2.04 for n in names}, "street": 2, "other": 1.5})
    args = ["tmp", 10, 100, wanted, *name_scores(2, 2)]
    results = scripts.zinter(keys=["w|rue", "w|haute"], args=args)
    assert [r.decode() for r in results] == expected


def test_zinter_does_not_read_large_filters_alone(factory):
    for name in ("rue haute", "rue basse", "rue neuve"):
        factory(name=name, type="street")
    for limit, count in ((3, 0), (4, 3)):
        results = scripts.zinter(keys=["f|type|street"], args=["tmp", 10, limit, 1])
        assert len(results) == count


@pytest.mark.parametrize(
    "enough,scores,expected",
    [
        # One is found where the words matter most, but its name does not have both.
        (2, name_scores(2, 2), [b"region", b"street"]),
        (0, name_scores(2, 2), [b"region"]),
        # The length of the names is unknown.
        (1, [], [b"region", b"street"]),
    ],
)
def test_zinter_intersects_when_no_name_has_all_the_words(enough, scores, expected):
    longer = {f"n{i:04}": 1.34 for i in range(4000)}
    DB.zadd("w|rue", {**longer, "region": 2, "street": 1.33})
    DB.zadd("w|haute", {f"h{i:04}": 1.34 for i in range(4000)})
    DB.zadd("w|haute", {"region": 1.5, "street": 1.33})
    args = ["tmp", 10, 100, enough, *scores]
    assert scripts.zinter(keys=["w|rue", "w|haute"], args=args) == expected
