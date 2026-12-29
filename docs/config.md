# Configuring Addok

Addok works without any configuration, but certainly you want to define **which fields are
indexed**, **which filters are available**, or the **attribution** and the **licence** of your
data, for example.

For addresses in France, there is [a configuration ready to use](france.md).

*See also [Tuning Redis](redis.md).*

## Registering your custom config file

An Addok config file is simply a Python file that defines some keys. The default
location is `/etc/addok/addok.conf`. But it can be anywhere else in your system,
and you need to define an environment variable that points to it if you want
a special location:

    export ADDOK_CONFIG_MODULE=path/to/local.py

You can also use the `--config` argument when running the `addok` command line.

The default config file is in `addok/config/default.py`.

If searches return nothing, or very weird results, the data may have been imported with
another configuration than the one used to search: run `addok reset`, and import it again.

## Using environment variables

Most settings can also be set with an environment variable: take the name of the setting, and add
`ADDOK_` before it. This also works for the settings of the plugins.

    ADDOK_BATCH_WORKERS=12 addok batch

**An environment variable wins over the configuration file**, which wins over the default values.

How to write the value depends on the type of the setting:

| Type | How to write it | Example |
|---|---|---|
| Number | as it is | `ADDOK_MIN_SCORE=0.3` |
| Text | as it is | `ADDOK_ATTRIBUTION="OpenStreetMap Contributors"` |
| List | separated by commas, without spaces | `ADDOK_FILTERS=type,postcode,citycode` |
| `True` or `False` | `true` or `false`, `yes` or `no`, `on` or `off` | `ADDOK_LOG_QUERIES=true` |

A list replaces the whole list of the configuration file, it does not add to it. `SLOW_QUERIES`
takes `false` or a number: `ADDOK_SLOW_QUERIES=500`.

Addok does not start if it cannot read a value, such as `ADDOK_MIN_SCORE=low`.

**`FIELDS`, `EXTRA_FIELDS` and `FUZZY_KEY_MAP` can only be set in the configuration file**, as they
are made of dicts.

### Variables for Redis

`REDIS` is a dict, so `ADDOK_REDIS` does not work either. Use these variables instead, **without
`ADDOK_`**:

| Variable | Default |
|---|---|
| `REDIS_HOST` | `localhost` |
| `REDIS_PORT` | `6379` |
| `REDIS_SOCKET`, the path of a Unix socket, used instead of the host and the port | none |
| `REDIS_DB_INDEXES`, the number of the database for the index | `0` |
| `REDIS_DB_DOCUMENTS`, the number of the database for the documents | `1` |

For example:

    REDIS_HOST=myhost REDIS_PORT=6380 addok serve

**They are ignored if your configuration file defines [`REDIS`](#redis-dict).** For a user, a
password or TLS, there is no variable: define `REDIS` in the configuration file.

## System settings

Some settings are used to define how addok will deal with the system it's
installed on.

### REDIS (dict)
Defines the Redis database settings. There are also [variables for it](#variables-for-redis).

    REDIS = {
        'host': 'localhost',
        'port': 6379,
        'db': 0
    }

By default, when using the `RedisStore` for documents, indexes and documents
will be stored in two different Redis databases.
You can control those details by using `indexes` and/or `documents`
subdictionaries, for example:

    REDIS = {
        'host': 'myhost',
        'port': 6379,
        'indexes': {
            'db': 11,
        },
        'documents': {
            'db': 12,
        }
    }

If your hosts are different, you can define them like this:

    REDIS = {
        'port': 6379,
        'indexes': {
            'host': 'myhost1',
            'db': 11,
        },
        'documents': {
            'db': 12,
            'host': 'myhost2',
        }
    }

And of course, same for the port.

To use Redis through a Unix socket, use `unix_socket_path` key.

To connect as a Redis user, use `username` key. To use TLS, use `ssl` and
`ssl_ca_certs` keys, plus `ssl_certfile` and `ssl_keyfile` if Redis requires a
client certificate. For example:

    import os

    REDIS = {
        'host': 'myhost',
        'username': 'myuser',
        'password': os.environ['REDIS_PASSWORD'],
        'ssl': True,
        'ssl_ca_certs': '/path/to/ca.crt',
        'indexes': {
            'db': 0,
        },
        'documents': {
            'db': 1,
        }
    }


### LOG_DIR (path)
Path to the directory Addok will write its log files to (see `LOG_QUERIES`,
`LOG_NOT_FOUND` and `SLOW_QUERIES`).

    LOG_DIR = 'path/to/dir'

This setting defaults to the current directory, where addok is started.


## Basic settings

A bunch of settings you may want to change to fit your custom instance.

Many settings end with `PYPATH` or `PYPATHS`: they expect the path of one or several Python
functions or classes. In a list, the order matters, as it is a chain.

### ATTRIBUTION (string or dict)

The attribution of the data that will be used in the API results. Can be a
simple string, or a dict. There is none by default, and the API does not return it.

    ATTRIBUTION = 'OpenStreetMap Contributors'
    # Or
    ATTRIBUTION = {'source': 'attribution', 'source2': 'attribution2'}

### BATCH_WORKERS (int)
Number of processes in use when parallelizing tasks such as batch imports or
ngrams computing.

    BATCH_WORKERS = os.cpu_count() - 1

### DOCUMENT_STORE_PYPATH (Python path)
Python path to a class that stores the documents in another database engine, to save memory.
Check out the dedicated documentation on the [plugins](plugins.md) page.

### EXTRA_FIELDS (list of dicts)

Sometimes you just want to extend [default fields](#fields-list-of-dicts).

    EXTRA_FIELDS = [
        {'key': 'myfield'},
    ]

### FIELDS (list of dicts)
The document fields *you want to index*. It's a list of dicts, each one defining
an indexed field. Available keys:

- **key** (*mandatory*): the key of the field in the document
- **boost**: optional boost of the field, defines how important the field is in the
  index: for example, one usually defines a greater boost for the *name* field than for
  the *city* field (default: 1)
- **null**: defines whether the field can be null (default: True)
- **type**: optional type, can be `name` or `id`, to define NAME_FIELD or ID_FIELD

```
FIELDS = [
    {'key': 'name', 'boost': 4, 'null': False},
    {'key': 'street'},
    {'key': 'postcode',
     'boost': lambda doc: 1.2 if doc.get('type') == 'municipality' else 1},
    {'key': 'city'},
    {'key': 'housenumbers'},
    {'key': 'context'}
]
```

You can access any fields from your original data source here. For example, `doc.get('type')` refers to the `type` property of the imported document.

Warning: Indexes are computed during the import. If you already imported data, you need to reset and reimport it after you modified this configuration file.

If you want to control the `id` of the document, for example in order to override documents at reindex, either add a field `_id` in the document,
or define one of the indexed fields with `type: "id"`.

### FILTERS (list)
A list of fields to be indexed as available filters. Keep in mind that every
filter means a bigger index.

    FILTERS = ["type", "postcode"]

### LICENCE (string or dict)
The licence of the data returned by the API. Can be a simple string, or a dict.
There is none by default, and the API does not return it.

    LICENCE = "ODbL"
    # Or
    LICENCE = {'source': 'licence', 'source2': 'licence2'}

### LOG_QUERIES (boolean)
Turn this to `True` to log every query received, and its first result if any. *Note:
only the queries are logged, not any of the other received data.*

    LOG_QUERIES = False

### LOG_NOT_FOUND (boolean)
Turn this to `True` to log every query that finds nothing.

    LOG_NOT_FOUND = False

### QUERY_MAX_LENGTH (int)
Maximum length of a query, in characters. Prevents huge strings from being processed.

    QUERY_MAX_LENGTH = 200

### SLOW_QUERIES (integer)
Define the time (in ms) to log a slow query.

    SLOW_QUERIES = False  # Inactive
    SLOW_QUERIES = 500  # Will log every query longer than 500 ms

### SYNONYMS_PATHS (list of paths)
Paths to synonym files. Synonyms files are in the format `av, ave => avenue`.

    SYNONYMS_PATHS = ['/path/to/synonyms.txt']

## Advanced settings

Those are internal settings. Change them with caution.

### BATCH_CHUNK_SIZE (int)
Number of documents to be processed together by each worker during import.

    BATCH_CHUNK_SIZE = 1000

### BATCH_FILE_LOADER_PYPATH (Python path)
Python path to a function that loads the file at import, and returns an iterable.

    BATCH_FILE_LOADER_PYPATH = 'addok.helpers.load_file'

### BATCH_PROCESSORS_PYPATHS (iterable of Python paths)
All the functions called during the import.

    BATCH_PROCESSORS_PYPATHS = [
        'addok.batch.to_json',
        'addok.helpers.index.prepare_housenumbers',
        'addok.ds.store_documents',
        'addok.helpers.index.index_documents',
    ]

### BUCKET_MIN (int)
Up to this number of items, addok scores them during the search, to stop it sooner
when one of them matches the query (see `MATCH_THRESHOLD`). Note that **this is not
the number of returned results**.
This may impact performance a lot.

With a center, it is also how many results that match the query are enough
around it (or the `limit` of the request, if higher): below this number, addok
looks farther (see `GEOHASH_COARSE_PRECISIONS`).

    BUCKET_MIN = 10

### BUCKET_MAX (int)
The max number of items addok will try to fetch from Redis before scoring and
sorting them. Note that **this is not the number of returned results**.
This may impact performance a lot.

    BUCKET_MAX = 100

### NEARBY_MAX (int)
With a center, the max number of items each lookup will try to fetch around it,
for each geohash precision, in addition to `BUCKET_MAX`. The higher, the more
nearby results are found when many documents have the words of the query, and the
slower the search.

    NEARBY_MAX = 40

### COMMON_THRESHOLD (int)
Above this number of documents, a word is considered common, and is thus less important in the
search.

    COMMON_THRESHOLD = 10000

### DEFAULT_BOOST (float)
Default score for the relation token to document.

    DEFAULT_BOOST = 1.0

### DOCUMENT_SERIALIZER_PYPATH (Python path)
Path to the serializer to be used for storing documents. Must have `loads` and
`dumps` methods.

    DOCUMENT_SERIALIZER_PYPATH = 'addok.helpers.serializers.ZlibSerializer'

For a faster option (but using more RAM), use `marshal` instead.

    DOCUMENT_SERIALIZER_PYPATH = 'marshal'

### GEOHASH_PRECISION (int)
Length of the geohashes. The bigger the setting, the smaller the area of each one.
See [Geohash on Wikipedia](http://en.wikipedia.org/wiki/Geohash).

    GEOHASH_PRECISION = 7

### GEOHASH_COARSE_PRECISIONS (list of ints)
Wider geohashes, also indexed, that a reverse geocoding, and a search with a center,
use to look farther when there is not enough near the point. They must be lower
than `GEOHASH_PRECISION`, and at most one can be skipped between two precisions.
Changing them requires reindexing the documents.

The lowest one sets how far a search looks for documents around its center: about
20 km with 4, more than 100 km with 3. Farther documents are still found, but only
by their text and their importance. With sparse data, add 3.

    GEOHASH_COARSE_PRECISIONS = [6, 5, 4]

### IMPORTANCE_WEIGHT (float)
The max inherent score of a document in the final score.

    IMPORTANCE_WEIGHT = 0.1

### IMPORTANCE_WEIGHT_WITH_CENTER (float)
Replaces `IMPORTANCE_WEIGHT` in the final score when the search has a center
(`lat` and `lon`), so that the distance matters more than the importance.

    IMPORTANCE_WEIGHT_WITH_CENTER = 0.03

### AUTOCOMPLETE_SCORE_WITH_CENTER (float)
Text score of a name that starts with the query, with autocomplete and a center.
1 is the score of the whole name. The closer to 1, the farther a nearby name
being typed ranks before the same words elsewhere: by default, for `rue du chat`,
a "rue du château" 2 km away comes before a "rue du chat" 20 km away, but after
one 5 km away. Without a center, this score is 0.9.

    AUTOCOMPLETE_SCORE_WITH_CENTER = 0.96

### GEO_DISTANCE_WEIGHT (float)
The max inherent score of geographical distance to the provided center (if any) in the final score.

    GEO_DISTANCE_WEIGHT = 0.1

### GEO_DISTANCE_SCALE (int)
Distance in meters at which a result has half of the distance score. Around the
center, a result clearly nearer than another ranks first. Well beyond this
distance, a more important one can rank before it. Set it according to the
density of the data: with a value 10 times higher, results rank the same way at
distances 10 times longer. The scores of a reverse geocoding depend on it too, not their
order.

    GEO_DISTANCE_SCALE = 5000

### INDEXERS_PYPATHS (iterable of Python paths)
What writes each document in the [index](indexing.md#indexing).

    INDEXERS_PYPATHS = [
        'addok.helpers.index.HousenumbersIndexer',
        'addok.helpers.index.FieldsIndexer',
        'addok.pairs.PairsIndexer',
        'addok.autocomplete.EdgeNgramIndexer',
        'addok.helpers.index.FiltersIndexer',
        'addok.helpers.index.GeohashIndexer',
    ]

### INTERSECT_LIMIT (int)
Redis is slow to intersect large sets only. When all the words are in at least this
number of documents ("rue de la"), and no filter is smaller, addok only reads the most
important documents of the rarest word, and the names that are long enough to hold all
the words. It intersects the sets when this does not find enough documents, or when a
word is below this threshold. A filter above it is never searched alone.

    INTERSECT_LIMIT = 100000

### MAX_EDGE_NGRAMS (int)
Maximum length of computed edge ngrams.

    MAX_EDGE_NGRAMS = 20

### MIN_EDGE_NGRAMS (int)
Minimum length of computed edge ngrams.

    MIN_EDGE_NGRAMS = 3

### MIN_SCORE (float)
Results with a final score below this threshold are not kept. The score is between 0
and 1.

    MIN_SCORE = 0.1

### MATCH_THRESHOLD (float between 0 and 1)
Minimum text score of a result that is considered to *match* the query.

    MATCH_THRESHOLD = 0.9

### FILTERS_MULTI_VALUE_SEPARATOR (str)

Separator character used in HTTP query strings to split filter values into multiple values for OR logic.
Set to `None` to disable separator parsing (filter values are treated as literals, but multiple parameters still work).

    FILTERS_MULTI_VALUE_SEPARATOR = ' '

**Important**: This setting only affects the **HTTP API** query string parsing. When calling
`search()` or `reverse()` functions directly in Python, use lists for multi-value filters:

```python
# HTTP API (uses separator)
GET /search?q=Paris&type=street+city  # Parsed into ["street", "city"]

# Python API (use lists directly)
search("Paris", type=["street", "city"])  # Multi-value
search("Paris", type="street")            # Single value (backward compatible)
```

**HTTP syntaxes:**

When the separator is configured (e.g., space):

- Single parameter with separator: `?type=street+city` → `["street", "city"]`
- Multiple parameters: `?type=street&type=city` → `["street", "city"]`
- Combined: `?type=street&type=city+locality` → `["street", "city", "locality"]`

When it is `None`:

- Single parameter: `?type=street+city` → `["street city"]` (treated as literal with space)
- Multiple parameters: `?type=street&type=city` → `["street", "city"]` (still works!)

**Default (space)**: Works naturally with URL encoding where `+` represents spaces.
`?type=street+municipality` → split into `["street", "municipality"]`.

**For filter values containing spaces**, use a different separator:

```python
FILTERS_MULTI_VALUE_SEPARATOR = '|'   # ?type=street|municipality
FILTERS_MULTI_VALUE_SEPARATOR = ','   # ?type=street,municipality
FILTERS_MULTI_VALUE_SEPARATOR = None  # ?type=my+street treated as "my street"
```

Values are automatically deduplicated, sorted, and trimmed of whitespace.

### FUZZY_KEY_MAP (dict)
When addok corrects a typo, the letters that can replace each letter: by default, the ones that
are next to it on a French (AZERTY) keyboard. With `None`, any letter can replace any other:
addok corrects more typos, but it has more words to try.

    FUZZY_KEY_MAP = None

### MAX_FILTER_VALUES (int)

Maximum number of values in a multi-value filter (e.g., `type=street+city+locality`).
Prevents performance issues with OR filters.

    MAX_FILTER_VALUES = 10

Example: `?type=v1+v2+v3...+v15` only considers the first 10 unique values.

### PROCESSORS_PYPATHS (iterable of Python paths)
Define the various functions to preprocess the text, before indexing and
searching. It's an `iterable` of Python paths. Some functions are built in,
but you can point to any Python function that is on the pythonpath.

    PROCESSORS_PYPATHS = [
        'addok.helpers.text.tokenize',
        'addok.helpers.text.normalize',
        'addok.helpers.text.flag_housenumber',
        'addok.helpers.text.synonymize',
    ]

### QUERY_PROCESSORS_PYPATHS (iterable of Python paths)
Additional processors that are run only at query time. By default, only
`check_query_length` is active, it depends on `QUERY_MAX_LENGTH` to avoid DoS.

    QUERY_PROCESSORS_PYPATHS = (
        'addok.helpers.text.check_query_length',
    )

### REVERSE_MAX_DISTANCE (int)
Distance, in meters, beyond which a reverse geocoding returns nothing, unless the
request gives its own `max_distance`. The widest of `GEOHASH_COARSE_PRECISIONS`
sets the highest value allowed: 19533 with 4, 4883 with 5.

    REVERSE_MAX_DISTANCE = 10000

### REVERSE_RESULT_PROCESSORS_PYPATHS (iterable of Python paths)
Post processing of each result of a reverse geocoding.

    REVERSE_RESULT_PROCESSORS_PYPATHS = [
        'addok.helpers.results.load_closer',
        'addok.helpers.results.make_labels',
        'addok.helpers.results.score_by_geo_distance',
    ]

### RESULTS_COLLECTORS_PYPATHS (iterable of Python paths)
Addok will try each of those in the given order for searching matching results.

    RESULTS_COLLECTORS_PYPATHS = [
        'addok.helpers.collectors.housenumber_type_but_no_housenumber_abort',
        'addok.autocomplete.only_commons_but_geohash_try_autocomplete_collector',
        'addok.helpers.collectors.no_tokens_but_housenumbers_and_geohash',
        'addok.helpers.collectors.no_available_tokens_abort',
        'addok.helpers.collectors.only_commons',
        'addok.autocomplete.no_meaningful_but_common_try_autocomplete_collector',
        'addok.autocomplete.only_commons_try_autocomplete_collector',
        'addok.fuzzy.misspelled_among_commons_collector',
        'addok.helpers.collectors.bucket_with_meaningful',
        'addok.helpers.collectors.reduce_with_other_commons',
        'addok.helpers.collectors.ensure_geohash_results_are_included_if_center_is_given',  # noqa
        'addok.autocomplete.autocomplete_meaningful_collector',
        'addok.fuzzy.fuzzy_collector',
        'addok.helpers.collectors.extend_results_extrapoling_relations',
        'addok.helpers.collectors.extend_results_reducing_tokens',
    ]

### RESULTS_FORMATTERS_PYPATHS (iterable of Python paths)
What turns a result into its final format. The first function receives the result, and each of
the others receives what the previous one returned.

    RESULTS_FORMATTERS_PYPATHS = [
        'addok.helpers.formatters.geojson',
    ]

### SEARCH_PREPROCESSORS_PYPATHS (iterable of Python paths)
What cuts a search into words, and [sorts them](searching.md) before the results are collected.

    SEARCH_PREPROCESSORS_PYPATHS = [
        'addok.helpers.search.tokenize',
        'addok.helpers.search.search_tokens',
        'addok.helpers.search.select_tokens',
        'addok.helpers.search.set_should_match_threshold',
    ]

### SEARCH_RESULT_PROCESSORS_PYPATHS (iterable of Python paths)
Post processing of each result found during search.

    SEARCH_RESULT_PROCESSORS_PYPATHS = [
        'addok.helpers.results.match_housenumber',
        'addok.helpers.results.make_labels',
        'addok.helpers.results.score_by_importance',
        'addok.helpers.results.score_by_autocomplete_distance',
        'addok.helpers.results.score_by_ngram_distance',
        'addok.helpers.results.score_by_geo_distance',
    ]
