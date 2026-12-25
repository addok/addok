"""Geohash cells around a point. The cell of a geohash holds the ones of all
the longer geohashes that start with it."""

import itertools
import math

import geohash

from addok.config import config

from . import EARTH_RADIUS, haversine_distance

BASE32 = "0123456789bcdefghjkmnpqrstuvwxyz"
# A cell holds 32 cells of the next precision: only one can be skipped (1,024).
MAX_STEP = 2
# Rings of finest cells to read around a point before the wider ones.
FINEST_RINGS = 3
# The nearer to the poles, the narrower the cells: more rings are needed there.
MAX_RINGS = 10
# In km: rounding must not make a cell farther than what it holds.
MARGIN = 1e-6


@config.on_load
def check_precisions():
    # An environment variable gives strings, and [""] when empty.
    coarse = {int(p) for p in config.GEOHASH_COARSE_PRECISIONS if p != ""}
    config.GEOHASH_COARSE_PRECISIONS = sorted(coarse, reverse=True)
    for finer, precision in itertools.pairwise(precisions()):
        if not 2 <= precision < finer:
            raise ValueError(
                f"GEOHASH_COARSE_PRECISIONS: {precision} is not between 2 and "
                f"GEOHASH_PRECISION ({config.GEOHASH_PRECISION}) excluded"
            )
        if finer - precision > MAX_STEP:
            raise ValueError(
                f"GEOHASH_COARSE_PRECISIONS: too many precisions skipped between "
                f"{finer} and {precision}, add {finer - MAX_STEP}"
            )


@config.on_load
def check_reverse_max_distance():
    widest = int(reach() * 1000)
    if not 1 <= config.REVERSE_MAX_DISTANCE <= widest:
        raise ValueError(
            f"REVERSE_MAX_DISTANCE: {config.REVERSE_MAX_DISTANCE} is not between 1 "
            f"and {widest}, as far as the widest of GEOHASH_COARSE_PRECISIONS allows"
        )


def precisions():
    """Indexed precisions, finest first."""
    return [config.GEOHASH_PRECISION, *config.GEOHASH_COARSE_PRECISIONS]


def reach():
    """Distance in km up to which around() leaves nothing unread."""
    rings = 1 if config.GEOHASH_COARSE_PRECISIONS else FINEST_RINGS
    height = 180 / 2 ** (5 * precisions()[-1] // 2)
    return EARTH_RADIUS * math.radians(height * rings)


def around(lat, lon):
    """Yield the cells to read around a point, wider and wider, as (cells,
    edge): once they are read, nothing unread is nearer than edge (in km)."""
    for precision in precisions():
        unread = set()
        wanted = FINEST_RINGS if precision == config.GEOHASH_PRECISION else 1
        if precision == precisions()[-1]:
            wanted = MAX_RINGS  # Nothing wider: up to the caller to stop.
        for index, ring in enumerate(rings(geohash.encode(lat, lon, precision))):
            if index > 1:  # The cell and its neighbors go together.
                yield unread, min(distance(lat, lon, cell) for cell in ring)
                unread = set()
            if index > wanted:
                break
            unread |= ring


def neighborhood(lat, lon):
    """Yield the cell of a point and its neighbors for each precision, finest
    first. The two finest go together: they hold few documents."""
    around = [geohash.expand(geohash.encode(lat, lon, p)) for p in precisions()]
    yield [cell for cells in around[:2] for cell in cells]
    yield from around[2:]


def rings(cell):
    """Yield the cell, then its neighbors, then theirs, and so on."""
    ring, previous = {cell}, set()
    while ring:
        yield ring
        neighbors = {other for cell in ring for other in geohash.neighbors(cell)}
        ring, previous = neighbors - ring - previous, ring


def split(cell, precision):
    letters = itertools.product(BASE32, repeat=precision - len(cell))
    return [cell + "".join(end) for end in letters]


def distance(lat, lon, cell):
    """Distance in km to the nearest point of the cell, 0 inside."""
    box = geohash.bbox(cell)
    away = 0
    if not box["w"] <= lon <= box["e"]:
        # Eastward or westward, whichever is shorter.
        away = min((box["w"] - lon) % 360, (lon - box["e"]) % 360)
    # Where the meridian of the nearest side comes closest to the point: not at
    # the same latitude, but a bit nearer to the pole.
    y = math.sin(math.radians(lat))
    x = math.cos(math.radians(lat)) * math.cos(math.radians(away))
    nearest = min(max(math.degrees(math.atan2(y, x)), box["s"]), box["n"])
    return max(haversine_distance((lat, lon), (nearest, lon + away)) - MARGIN, 0)
