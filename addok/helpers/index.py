import geohash
import redis

from addok.config import config
from addok.db import DB
from addok.ds import DS, get_document

from . import cells, is_latitude, is_longitude, iter_pipe, keys, yielder

VALUE_SEPARATOR = "|~|"


def preprocess(s):
    if s not in _CACHE:
        _CACHE[s] = list(iter_pipe(s, config.PROCESSORS))
    return _CACHE[s]


_CACHE = {}


def token_key_frequency(key):
    return DB.zcard(key)


def token_frequency(token):
    return token_key_frequency(keys.token_key(token))


def extract_tokens(tokens, string, boost):
    els = list(preprocess(string))
    if not els:
        return
    boost = config.DEFAULT_BOOST / len(els) * boost
    for token in els:
        if tokens.get(token, 0) < boost:
            tokens[token] = boost


def name_scores(words, longest):
    """Lowest score of a word in a name of `words` - 1 words, then of one more word each
    time, up to `longest` (see extract_tokens): 4, 2 and 1.33 for 2 and 3, with a boost
    of 4. Used by zinter.lua."""
    name = next(f for f in config.FIELDS if f["key"] == config.NAME_FIELD)
    boost = name.get("boost", config.DEFAULT_BOOST)
    if words < 2 or callable(boost):  # Not the same for all the documents.
        return []
    counts = range(words - 1, max(words, longest) + 1)
    return [config.DEFAULT_BOOST / count * boost for count in counts]


def index_tokens(pipe, tokens, key, **kwargs):
    for token, boost in tokens.items():
        pipe.zadd(keys.token_key(token), mapping={key: boost})


def deindex_field(key, string):
    els = list(preprocess(string))
    for s in els:
        deindex_token(key, s)
    return els


def deindex_token(key, token):
    tkey = keys.token_key(token)
    DB.zrem(tkey, key)


def index_documents(docs):
    pipe = DB.pipeline(transaction=False)
    accepted = {}  # Last accepted version in this batch, None if deleted.
    refused = {}  # Version to keep if there is none in the batch.
    for doc in docs:
        if not doc:
            continue
        key = keys.document_key(doc[config.ID_FIELD])
        action = doc.get("_action")
        to_index = action in ["index", "update", None]
        if to_index and not index_document(pipe, doc):
            refused.setdefault(key, get_document(key.encode()))
        elif to_index or action == "delete":
            if action in ["delete", "update"]:
                known_doc = get_document(key.encode())
                if known_doc:
                    deindex_document(known_doc)
            accepted[key] = doc if to_index else None
        yield doc
    # The store has been given the refused versions too: put back the right one.
    for key, previous in refused.items():
        kept = accepted.get(key, previous)
        if kept:
            DS.upsert((key, config.DOCUMENT_SERIALIZER.dumps(kept)))
        else:
            DS.remove(key)
    try:
        pipe.execute()
    except redis.RedisError as e:
        msg = "Error while importing document:\n{}\n{}".format(doc, str(e))
        raise ValueError(msg)


def index_document(pipe, doc, **kwargs):
    """Return False, and add nothing to the pipe, if an indexer refuses the
    document."""
    key = keys.document_key(doc[config.ID_FIELD])
    tokens = {}
    already_queued = len(pipe)
    for indexer in config.INDEXERS:
        try:
            indexer.index(pipe, key, doc, tokens, **kwargs)
        except ValueError as e:
            print(e)
            del pipe.command_stack[already_queued:]
            return False
    return True


def deindex_document(doc, **kwargs):
    key = keys.document_key(doc[config.ID_FIELD])
    tokens = []
    for indexer in config.INDEXERS:
        indexer.deindex(DB, key, doc, tokens, **kwargs)


def geohash_keys(points):
    """Keys of the cells holding these points, each one once: the points of a
    document often share their cells, above all the coarse ones."""
    found = set()
    for point in points:
        lat, lon = float(point["lat"]), float(point["lon"])
        geoh = geohash.encode(lat, lon, config.GEOHASH_PRECISION)
        # A shorter geohash is the cell around.
        found.update(keys.geohash_key(geoh[:p]) for p in cells.precisions())
    return found


def check_coordinates(point):
    lat, lon = point.get("lat"), point.get("lon")
    try:
        valid = is_latitude(float(lat)) and is_longitude(float(lon))
    except (TypeError, ValueError):
        valid = False
    if not valid:
        raise ValueError(f"Invalid coordinates: lat={lat!r}, lon={lon!r}")


def index_geohash(pipe, key, points):
    for point in points:
        check_coordinates(point)
    for geok in geohash_keys(points):
        pipe.sadd(geok, key)


def deindex_geohash(key, points):
    for geok in geohash_keys(points):
        DB.srem(geok, key)


def check_type_and_transform_to_array(name, values):
    # Transform to array
    if isinstance(values, (float, int, str)):
        values = [values]
    # Check type
    if not all(isinstance(item, (float, int, str)) for item in values):
        raise ValueError("{} must be of type float, integer or string (or an array of these types)".format(name))
    return values


class FieldsIndexer:
    @staticmethod
    def index(pipe, key, doc, tokens, **kwargs):
        importance = float(doc.get("importance", 0.0)) * config.IMPORTANCE_WEIGHT
        for field in config.FIELDS:
            name = field["key"]
            values = doc.get(name)
            if not values:
                if not field.get("null", True):
                    # A mandatory field is null.
                    raise ValueError("{} must not be null".format(name))
                continue
            if name != config.HOUSENUMBERS_FIELD:
                boost = field.get("boost", config.DEFAULT_BOOST)
                if callable(boost):
                    boost = boost(doc)
                boost = boost + importance
                values = check_type_and_transform_to_array(name, values)
                for value in values:
                    extract_tokens(tokens, str(value), boost=boost)
        index_tokens(pipe, tokens, key, **kwargs)

    @staticmethod
    def deindex(db, key, doc, tokens, **kwargs):
        for field in config.FIELDS:
            name = field["key"]
            if name == config.HOUSENUMBERS_FIELD:
                continue
            values = doc.get(name)
            if values:
                values = check_type_and_transform_to_array(name, values)
                for value in values:
                    tokens.extend(deindex_field(key, value))


class GeohashIndexer:
    @staticmethod
    def index(pipe, key, doc, tokens, **kwargs):
        index_geohash(pipe, key, [doc])

    @staticmethod
    def deindex(db, key, doc, tokens, **kwargs):
        deindex_geohash(key, [doc])


class HousenumbersIndexer:
    @staticmethod
    def index(pipe, key, doc, tokens, **kwargs):
        housenumbers = doc.get("housenumbers", {})
        index_geohash(pipe, key, housenumbers.values())

    @staticmethod
    def deindex(db, key, doc, tokens, **kwargs):
        housenumbers = doc.get("housenumbers", {})
        deindex_geohash(key, housenumbers.values())


class FiltersIndexer:
    @staticmethod
    def index(pipe, key, doc, tokens, **kwargs):
        for name in config.FILTERS:
            values = doc.get(name)
            if values:
                values = check_type_and_transform_to_array(name, values)
                for value in values:
                    pipe.sadd(keys.filter_key(name, value), key)
        # Special case for housenumber type, because it's not a real type
        if (
            "type" in config.FILTERS
            and config.HOUSENUMBERS_FIELD
            and doc.get(config.HOUSENUMBERS_FIELD)
        ):
            pipe.sadd(keys.filter_key("type", "housenumber"), key)

    @staticmethod
    def deindex(db, key, doc, tokens, **kwargs):
        for name in config.FILTERS:
            values = doc.get(name)
            if values:
                values = check_type_and_transform_to_array(name, values)
                for value in values:
                    db.srem(keys.filter_key(name, value), key)
        if "type" in config.FILTERS:
            db.srem(keys.filter_key("type", "housenumber"), key)


@yielder
def prepare_housenumbers(doc):
    # We need to have the housenumbers tokenized in the document, to match
    # from user query (see results.match_housenumber).
    if not doc:
        return
    housenumbers = doc.get(config.HOUSENUMBERS_FIELD)
    if housenumbers:
        doc["housenumbers"] = {}
        for number, data in housenumbers.items():
            if not number.strip():
                doc_id = doc.get(config.ID_FIELD) or doc.get("id")
                print(f"Empty housenumber ignored in document {doc_id}")
                continue
            # Housenumber may have multiple tokens (eg.: "dix huit").
            token = "".join(list(preprocess(number)))
            data["raw"] = number
            doc["housenumbers"][token] = data
    return doc
