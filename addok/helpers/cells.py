"""Geohash cells, at each of the indexed precisions."""

import itertools

from addok.config import config

# A cell holds 32 cells of the next precision: only one can be skipped (1,024).
MAX_STEP = 2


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


def precisions():
    """Indexed precisions, finest first."""
    return [config.GEOHASH_PRECISION, *config.GEOHASH_COARSE_PRECISIONS]
