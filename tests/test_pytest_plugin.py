"""Tests for the pytest plugin that addok exposes to its plugins."""
import pytest

from addok.config import config as addok_config
from addok.pytest import MonkeyPatchWrapper


@pytest.fixture
def wrapper():
    # Same object as the `config` fixture returns, with an undo we control.
    mp = pytest.MonkeyPatch()
    yield MonkeyPatchWrapper(mp, addok_config), mp
    mp.undo()


def test_config_fixture_restores_existing_key(wrapper):
    config, mp = wrapper
    original = addok_config.MIN_SCORE
    config.MIN_SCORE = original + 1
    assert addok_config.MIN_SCORE == original + 1
    mp.undo()
    assert addok_config.MIN_SCORE == original


def test_config_fixture_removes_added_key(wrapper):
    config, mp = wrapper
    config.SOME_NEW_KEY = "value"
    assert addok_config.SOME_NEW_KEY == "value"
    mp.undo()
    assert "SOME_NEW_KEY" not in addok_config


def test_config_fixture_can_delete_key(wrapper):
    config, mp = wrapper
    original = addok_config.MIN_SCORE
    del config.MIN_SCORE
    assert "MIN_SCORE" not in addok_config
    mp.undo()
    assert addok_config.MIN_SCORE == original
