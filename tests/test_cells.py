import pytest

from addok.helpers import cells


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
