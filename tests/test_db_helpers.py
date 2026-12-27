"""Tests for Redis database helpers."""
import redis

from addok.db import get_redis_params


def test_get_redis_params_returns_structured_dict():
    """Test that get_redis_params returns properly structured dict."""
    result = get_redis_params()

    # Should have the three main keys
    assert "indexes" in result
    assert "documents" in result
    assert "use_redis_documents" in result

    # Each should be a dict with connection params
    assert isinstance(result["indexes"], dict)
    assert isinstance(result["documents"], dict)
    assert isinstance(result["use_redis_documents"], bool)

    # Should have standard Redis connection keys
    for key in ["host", "port", "db", "unix_socket_path"]:
        assert key in result["indexes"]
        assert key in result["documents"]


def test_get_redis_params_uses_config_values(config):
    """Test that get_redis_params uses values from config."""
    # Test config should have specific database numbers
    result = get_redis_params()

    # In test environment, databases should be 14 and 15
    assert result["indexes"]["db"] == 14
    assert result["documents"]["db"] == 15


def test_get_redis_params_detects_redis_document_store(config):
    """Test detection of Redis as document store."""
    from addok import ds
    from addok.config import config as addok_config

    result = get_redis_params()

    # Should correctly identify if using Redis for documents
    expected = addok_config.DOCUMENT_STORE == ds.RedisStore
    assert result["use_redis_documents"] == expected


def test_get_redis_params_takes_a_user_and_tls(config):
    config.REDIS = {
        "host": "redis.example.com",
        "username": "user",
        "ssl": True,
        "ssl_ca_certs": "/path/to/ca.crt",
        "indexes": {"db": 5},
        "documents": {"db": 6, "username": "other"},
    }
    result = get_redis_params()
    assert result["indexes"] == {
        "host": "redis.example.com",
        "username": "user",
        "ssl": True,
        "ssl_ca_certs": "/path/to/ca.crt",
        "db": 5,
    }
    assert result["documents"] == {**result["indexes"], "db": 6, "username": "other"}
    # Creating a client does not connect.
    pool = redis.Redis(**result["indexes"]).connection_pool
    assert pool.connection_class is redis.SSLConnection


def test_get_redis_params_ignores_other_keys(config):
    config.REDIS = {"host": "redis.example.com", "db": 5, "decode_responses": True}
    assert get_redis_params()["indexes"] == {"host": "redis.example.com", "db": 5}
