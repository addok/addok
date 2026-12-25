import itertools
import random

import geohash
import pytest

from addok.helpers import cells, haversine_distance

# The last one is next to the 180th meridian.
PLACES = [(48.85, 2.35), (0, 0), (-21.1, 55.5), (69.6, 18.9), (-16.8, 179.999)]


@pytest.fixture(params=PLACES, ids=str)
def place(request):
    return request.param


def test_precisions_are_ordered_from_the_finest(config):
    config.GEOHASH_COARSE_PRECISIONS = [4, 6, 5]
    cells.check_precisions()
    assert cells.precisions() == [7, 6, 5, 4]


@pytest.mark.parametrize("value, expected", [(["6", "5"], [6, 5]), ([""], [])])
def test_precisions_can_come_from_the_environment(config, value, expected):
    config.GEOHASH_COARSE_PRECISIONS = value
    cells.check_precisions()
    assert config.GEOHASH_COARSE_PRECISIONS == expected


@pytest.mark.parametrize("value", [[7], [8, 6], [6, 4, 2, 1], [4], [6, 3]])
def test_wrong_precisions_are_refused(config, value):
    config.GEOHASH_COARSE_PRECISIONS = value
    with pytest.raises(ValueError, match="GEOHASH_COARSE_PRECISIONS"):
        cells.check_precisions()


@pytest.mark.parametrize(
    "coarse, value", [([6, 5, 4], 19534), ([6, 5], 10000), ([6], 0)]
)
def test_reverse_max_distance_out_of_reach_is_refused(config, coarse, value):
    config.GEOHASH_COARSE_PRECISIONS = coarse
    config.REVERSE_MAX_DISTANCE = value
    with pytest.raises(ValueError, match="REVERSE_MAX_DISTANCE"):
        cells.check_reverse_max_distance()


@pytest.mark.parametrize(
    "coarse, expected", [([6, 5, 4], 19533), ([6, 5], 4883), ([], 457)]
)
def test_reach_depends_on_the_widest_cells(config, coarse, expected):
    config.GEOHASH_COARSE_PRECISIONS = coarse
    assert int(cells.reach() * 1000) == expected


def test_split_gives_the_smaller_cells():
    assert len(cells.split("u09tv", 6)) == 32
    children = cells.split("u09tv", 7)
    assert len(children) == len(set(children)) == 32 * 32
    west_south = geohash.encode(48.8233, 2.3292, 7)
    assert west_south.startswith("u09tv")
    assert west_south in children


def test_rings_are_one_around_the_other(place):
    seen = set()
    rings = cells.rings(geohash.encode(*place, 6))
    for size in (1, 8, 16, 24):
        ring = next(rings)
        assert len(ring) == size
        assert not ring & seen
        seen |= ring


def test_distance_is_the_one_to_the_nearest_side(place):
    def nearest_side(cell):
        box = geohash.bbox(cell)
        width, height = box["e"] - box["w"], box["n"] - box["s"]
        steps = [i / 1000 for i in range(1001)]
        sides = [(box["s"] + height * i, box[side]) for i in steps for side in "we"]
        sides += [(box[side], box["w"] + width * i) for i in steps for side in "sn"]
        return min(haversine_distance(place, point) for point in sides)

    inside, neighbors, farther = itertools.islice(
        cells.rings(geohash.encode(*place, 3)), 3
    )
    assert [cells.distance(*place, cell) for cell in inside] == [0]
    for cell in neighbors:
        assert cells.distance(*place, cell) <= nearest_side(cell)
    for cell in farther:
        # Within a meter, at more than 70 km.
        expected = nearest_side(cell)
        assert expected - 0.001 < cells.distance(*place, cell) <= expected


def test_nothing_unread_is_nearer_than_the_edge(place):
    rng = random.Random(2)
    read = set()
    edges = []
    for unread, edge in cells.around(*place):
        assert not unread & read
        read |= unread
        edges.append(edge)
        if edge > cells.reach():
            break
        for _ in range(500):
            lat = place[0] + rng.gauss(0, edge / 111)
            lon = (place[1] + rng.gauss(0, edge / 50) + 180) % 360 - 180
            cell = geohash.encode(lat, lon, 7)
            if not any(cell[:precision] in read for precision in cells.precisions()):
                assert haversine_distance(place, (lat, lon)) >= edge
    assert edges[-1] > cells.reach()


def test_neighborhood(place):
    found = list(cells.neighborhood(*place))
    assert [[len(cell) for cell in around] for around in found] == [
        [7] * 9 + [6] * 9,
        [5] * 9,
        [4] * 9,
    ]
    for around in found:
        for precision in {len(cell) for cell in around}:
            assert geohash.encode(*place, precision) in around


def test_neighborhood_without_coarse_precisions(place, config):
    config.GEOHASH_COARSE_PRECISIONS = []
    assert [len(around) for around in cells.neighborhood(*place)] == [9]
