import redis
from hashids import Hashids

from addok.config import config


hashids = Hashids()


class RedisProxy:
    instance = None
    Error = redis.RedisError

    def connect(self, *args, **kwargs):
        self.instance = redis.Redis(*args, **kwargs)

    def __getattr__(self, name):
        return getattr(self.instance, name)

    def next_id(self):
        next_id = self.incr("_id_sequence")
        return hashids.encode(next_id)


DB = RedisProxy()


# The keys of REDIS that redis-py receives. The others are ignored: some of them,
# such as decode_responses, would break addok.
CONNECTION_KEYS = (
    "host",
    "port",
    "db",
    "username",
    "password",
    "unix_socket_path",
    "ssl",
    "ssl_ca_certs",
    "ssl_certfile",
    "ssl_keyfile",
)


def _redis_params(database):
    params = {**config.REDIS, **config.REDIS.get(database, {})}
    return {key: params[key] for key in CONNECTION_KEYS if key in params}


def get_redis_params():
    """Parameters of the Redis connections, as redis.Redis takes them. They are
    also given to the worker processes."""
    from addok import ds

    return {
        "indexes": _redis_params("indexes"),
        "documents": _redis_params("documents"),
        "use_redis_documents": config.DOCUMENT_STORE == ds.RedisStore,
    }


@config.on_load
def connect():
    params = get_redis_params()
    DB.connect(**params['indexes'])
