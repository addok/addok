import uuid

import redis

from addok.config import config
from addok.db import DB
from addok.helpers import keys as dbkeys
from addok.helpers import magenta, parallelize, white, scripts
from addok.helpers.index import token_key_frequency
from addok.helpers.nearby import add_nearby
from addok.helpers.search import preprocess_query
from addok.helpers.text import compute_edge_ngrams
from addok.pairs import pair_key


def edge_ngram_key(s):
    return "n|{}".format(s)


def index_edge_ngrams(pipe, token):
    for ngram in compute_edge_ngrams(token):
        pipe.sadd(edge_ngram_key(ngram), token)


def deindex_edge_ngrams(token):
    for ngram in compute_edge_ngrams(token):
        DB.srem(edge_ngram_key(ngram), token)


class EdgeNgramIndexer:
    @staticmethod
    def index(pipe, key, doc, tokens, **kwargs):
        if config.INDEX_EDGE_NGRAMS:  # Allow to disable for mass indexing.
            for token in tokens.keys():
                index_edge_ngrams(pipe, token)

    @staticmethod
    def deindex(db, key, doc, tokens, **kwargs):
        if config.INDEX_EDGE_NGRAMS:
            for token in tokens:
                tkey = dbkeys.token_key(token)
                if not DB.exists(tkey):
                    deindex_edge_ngrams(token)


def only_commons_but_geohash_try_autocomplete_collector(helper):
    if helper.has_center and helper.only_commons:
        autocomplete_nearby(helper, helper.tokens)


def only_commons_try_autocomplete_collector(helper):
    if helper.only_commons:
        autocomplete(helper, helper.tokens, skip_commons=True)
        if not helper.bucket_empty:
            helper.debug("Only common terms. Return.")
            return True


def no_meaningful_but_common_try_autocomplete_collector(helper):
    if not helper.meaningful and helper.common:
        # Only commons terms, try to reduce with autocomplete.
        helper.debug("Only commons, trying autocomplete")
        if helper.has_center and not helper.only_commons:
            autocomplete_nearby(helper, helper.common)
        autocomplete(helper, helper.common)
        helper.meaningful = helper.common[:1]
        if not helper.pass_should_match_threshold:
            return False
        if helper.bucket_full or helper.bucket_overflow or helper.has_cream():
            return True


def autocomplete_meaningful_collector(helper):
    if not helper.autocomplete:
        helper.debug("Autocomplete not active. Abort.")
        return
    if helper.has_center:
        # Even when the bucket overflows: "mai" is a word, that can fill it, and
        # the beginning of "mairie", that must be found near the center.
        autocomplete_nearby(helper, helper.meaningful)
    if not helper.bucket_overflow:
        autocomplete(helper, helper.meaningful)


def get_completions(helper, tokens):
    """Keys of the words the last one can be the beginning of, among those
    seen in the index along with each of the others."""
    pair_keys = [pair_key(t) for t in tokens if not t.is_last]
    completions = DB.sinter(pair_keys + [edge_ngram_key(helper.last_token)])
    return [dbkeys.token_key(t.decode()) for t in completions]


def order_completions(helper, tokens, completions):
    if len(tokens) == 1:
        helper.debug("Ordering candidates by max score")
        completions = scripts.order_by_max_score(keys=completions)
    else:
        helper.debug("Ordering candidates by frequency")
        completions = scripts.order_by_frequency(keys=completions)
    return [key.decode() for key in completions]


def gather(helper, tokens):
    """Store together the documents that have one of the completions, and all
    the other tokens. Return the key they are stored in, how many they are, and
    the completions that are too frequent for that, the best ones first."""
    keys = [t.db_key for t in tokens if not t.is_last]
    name = frozenset(keys)
    if name not in helper.gathered:  # Collectors may ask for them again.
        gathered, count, frequent = None, 0, []
        if completions := get_completions(helper, tokens):
            # Read by several calls: helper.pid is the same in forked processes.
            gathered = f"gathered|{uuid.uuid4()}"
            keys += helper.filters
            count, frequent = scripts.gather(
                keys=keys + sorted(completions),
                args=[gathered, len(keys), config.COMMON_THRESHOLD],
            )
            if frequent:
                frequent = order_completions(helper, tokens, frequent)
            helper.debug("%s ids gathered, except %s", count, frequent[:10])
        helper.gathered[name] = gathered if count else None, count, frequent
    return helper.gathered[name]


def autocomplete_here(helper, keys, completions):
    """Autocomplete with documents of the finest cells only."""
    if completions and helper.geohash_key:
        ids = scripts.nearby(
            keys=[*keys, helper.geohash_key, *completions],
            args=[helper.pid, len(keys), 1, config.NEARBY_MAX],
        )
        helper.nearby.update(ids)


def autocomplete_nearby(helper, tokens):
    """Autocomplete with documents around the center."""
    helper.debug("Autocompleting %s near the center", helper.last_token)
    keys = [t.db_key for t in tokens if not t.is_last]
    around = keys + helper.filters
    if not helper.autocomplete and helper.last_token not in helper.not_found:
        autocomplete_here(helper, around, get_completions(helper, tokens))
        return
    if len(helper.last_token) < config.MIN_EDGE_NGRAMS:
        if keys:
            # Too short to be completed: look for the others near the center.
            add_nearby(helper, (around, ()))
        return
    gathered, count, frequent = gather(helper, tokens)
    frequent, left = frequent[: config.BUCKET_MIN], frequent[config.BUCKET_MIN :]
    lookups = []
    if frequent:
        lookups.append((around, frequent))
    best = count  # When they are few, take them all.
    if count > config.NEARBY_MAX:
        lookups.append(([gathered], ()))
        best = helper.enough
    if lookups:
        add_nearby(helper, *lookups)
    autocomplete_here(helper, around, left)  # Too many to look farther.
    # Also take the best ones, wherever they are: "par" is a word, that can fill
    # the bucket, and the beginning of "paris".
    if count:
        helper.completed.update(DB.zrevrange(gathered, 0, best - 1))
    if frequent and not around:
        pipe = DB.pipeline(transaction=False)
        for key in frequent:
            pipe.zrevrange(key, 0, 0)
        helper.completed.update(*pipe.execute())


def autocomplete(helper, tokens, skip_commons=False):
    helper.debug("Autocompleting %s", helper.last_token)
    keys = [t.db_key for t in tokens if not t.is_last]
    gathered = limit = None
    if helper.has_center:
        gathered, _, completions = gather(helper, tokens)
        if helper.nearby_full:
            # Enough results near the center: only the best others are useful.
            limit = helper.enough
            completions = completions[: config.BUCKET_MIN]
    elif completions := get_completions(helper, tokens):
        completions = order_completions(helper, tokens, completions)
    if not completions and not gathered:
        helper.debug("No candidates. Aborting.")
        return
    helper.debug("Found tokens to autocomplete %s", completions[:10])
    unknown = helper.last_token in helper.not_found
    for key in completions:
        if skip_commons and token_key_frequency(key) > config.COMMON_THRESHOLD:
            helper.debug("Skip common token to autocomplete %s", key)
            continue
        if not helper.bucket_overflow or unknown:
            helper.debug("Trying to extend bucket. Autocomplete %s", key)
            helper.add_to_bucket(keys + [key], limit)
    if gathered and (not helper.bucket_overflow or unknown):
        limit = max(helper.wanted, config.BUCKET_MAX)
        if not unknown:
            limit -= len(helper.bucket)
        helper.bucket.update(DB.zrevrange(gathered, 0, limit - 1))
        helper.matched_keys.update(keys + [gathered])
        helper.debug("%s ids in bucket so far", len(helper.bucket))


def index_ngram_keys(*keys):
    pipe = DB.pipeline(transaction=False)
    for key in keys:
        key = key.decode()
        _, token = key.split("|")
        if token.isdigit():
            continue
        index_edge_ngrams(pipe, token)
    try:
        pipe.execute()
    except redis.RedisError as e:
        msg = "Error while generating ngrams:\n{}".format(str(e))
        raise ValueError(msg)
    return keys


def create_edge_ngrams(*args):
    pattern = "{}*".format(dbkeys.TOKEN_PREFIX)
    parallelize(
        index_ngram_keys, DB.scan_iter(match=pattern), chunk_size=10000, throttle=1000
    )


def register_command(subparsers):
    parser = subparsers.add_parser("ngrams", help="Create edge ngrams.")
    parser.set_defaults(func=create_edge_ngrams)


def do_AUTOCOMPLETE(cmd, s):
    """Shows autocomplete results for a given token."""
    s = list(preprocess_query(s))[0]
    keys = [k.decode() for k in DB.smembers(edge_ngram_key(s))]
    print(white(keys))
    print(magenta("({} elements)".format(len(keys))))


def register_shell_command(cmd):
    cmd.register_command(do_AUTOCOMPLETE)
