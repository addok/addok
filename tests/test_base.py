from pathlib import Path

import pytest

from addok import db, ds


def test_connection_port_is_not_default_one():
    assert db.DB.connection_pool.connection_kwargs["db"] == 14
    assert ds._DB.connection_pool.connection_kwargs["db"] == 15


def test_config_on_load_is_called_on_config_load():
    from addok.config import Config

    config = Config()

    @config.on_load
    def on_load():
        on_load.called = True

    config.load()
    assert on_load.called

    on_load.called = False

    # config should not reload if already loaded.
    config.load()
    assert not on_load.called


def test_local_config_has_been_loaded(config):
    # See addok/config/test.py
    assert config.COMMON_THRESHOLD == 1000


def test_config_does_not_fail_if_local_path_does_not_exist(capsys, monkeypatch):
    monkeypatch.setenv("ADDOK_CONFIG_MODULE", "dummy/path.py")
    from addok.config import Config

    config = Config()
    config.load()
    out, err = capsys.readouterr()
    assert "No local config file found" in out


def test_config_load_exit_if_local_file_is_invalid(capsys, monkeypatch):
    path = str(Path(__file__).parent / "invalid_config.py")
    monkeypatch.setenv("ADDOK_CONFIG_MODULE", path)
    from addok.config import Config

    config = Config()
    with pytest.raises(SystemExit):
        config.load()
    out, err = capsys.readouterr()
    assert "Unable to import" in out


def test_attribution_and_licence_can_be_set_by_env_vars(monkeypatch):
    from addok.config import Config

    monkeypatch.setenv("ADDOK_ATTRIBUTION", "My data")
    monkeypatch.setenv("ADDOK_LICENCE", "My licence")
    config = Config()
    config.load()
    assert config.ATTRIBUTION == "My data"
    assert config.LICENCE == "My licence"


def test_config_on_load_consume_env_vars(monkeypatch):
    from addok.config import Config

    monkeypatch.setenv("ADDOK_BATCH_WORKERS", "13")
    config = Config()

    config.load()
    assert config.BATCH_WORKERS == 13


@pytest.mark.parametrize("cpus,expected", [(None, 1), (1, 1), (8, 7)])
def test_batch_workers_default_follows_the_cpu_count(monkeypatch, cpus, expected):
    import importlib
    import os

    from addok.config import default

    monkeypatch.setattr(os, "cpu_count", lambda: cpus)
    try:
        assert importlib.reload(default).BATCH_WORKERS == expected
    finally:
        monkeypatch.undo()
        importlib.reload(default)


@pytest.mark.parametrize(
    "value,expected",
    [
        ("False", False),
        ("false", False),
        ("no", False),
        ("off", False),
        ("", False),
        ("0", 0),
        ("True", True),
        ("yes", True),
        ("ON", True),
        ("1", 1),
    ],
)
def test_config_reads_booleans_from_env_vars(monkeypatch, value, expected):
    from addok.config import Config

    monkeypatch.setenv("ADDOK_LOG_QUERIES", value)
    config = Config()
    config.load_from_env()
    assert config.LOG_QUERIES == expected
    assert bool(config.LOG_QUERIES) is bool(expected)


def test_config_reads_a_number_for_a_setting_that_defaults_to_false(monkeypatch):
    from addok.config import Config

    monkeypatch.setenv("ADDOK_SLOW_QUERIES", "500")
    config = Config()
    config.load_from_env()
    assert config.SLOW_QUERIES == 500


def test_config_refuses_an_env_var_that_is_neither_boolean_nor_number(monkeypatch):
    from addok.config import Config

    monkeypatch.setenv("ADDOK_LOG_QUERIES", "maybe")
    config = Config()
    with pytest.raises(ValueError, match="'maybe' is not a boolean"):
        config.load_from_env()


def test_registering_a_blocked_plugin_names_it(capsys, monkeypatch):
    from addok import hooks

    monkeypatch.setattr(hooks, "blocked_plugins", set())
    monkeypatch.setattr(hooks, "plugins", {})
    hooks.block("some_plugin")
    hooks.register(object(), name="some_plugin")
    assert "plugin some_plugin but this plugin is blocked" in capsys.readouterr().out
    assert hooks.plugins == {}


def test_hook_skips_a_plugin_without_it(monkeypatch):
    from types import SimpleNamespace

    from addok import hooks

    calls = []
    monkeypatch.setattr(hooks, "plugins", {})
    hooks.register(SimpleNamespace(), name="without")
    hooks.register(SimpleNamespace(configure=calls.append), name="with")
    hooks.configure("config")
    assert calls == ["config"]


def test_hook_lets_an_attribute_error_of_the_plugin_through(monkeypatch):
    from types import SimpleNamespace

    from addok import hooks

    def configure(config):
        config.SETTING = config.missing

    monkeypatch.setattr(hooks, "plugins", {})
    hooks.register(SimpleNamespace(configure=configure), name="broken")
    with pytest.raises(AttributeError):
        hooks.configure(SimpleNamespace())
