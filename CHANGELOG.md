## Unreleased

### Breaking changes

- Python 3.9 is no longer supported (end of life since October 2025).
- `LOG_DIR` now defaults to the current directory instead of the directory of the addok package (`site-packages`). addok stops at startup if it cannot write there while `LOG_QUERIES`, `LOG_NOT_FOUND` or `SLOW_QUERIES` is on.
- The experimental text score, `addok.helpers.results.score_by_str_distance`, is removed: addok does not start with a `SEARCH_RESULT_PROCESSORS_PYPATHS` that still lists it. Use the default one, `addok.helpers.results.score_by_ngram_distance`; the scores change.
- addok stops at startup with a `GEOHASH_PRECISION` other than 7 or 8, unless `GEOHASH_COARSE_PRECISIONS` is set to match it.
- `/reverse` orders its results by distance only: a score added by a custom function of `REVERSE_RESULT_PROCESSORS_PYPATHS` no longer changes their order.
- `addok.helpers.results.adjust_scores` is removed: addok does not start with a `SEARCH_RESULT_PROCESSORS_PYPATHS` that still lists it. `IMPORTANCE_WEIGHT_WITH_CENTER` replaces it.
- The answers of the API no longer have `version`, nor `attribution` and `licence` when they are not set: `ATTRIBUTION` and `LICENCE` have no default value any more.

### Changes

- Python 3.15 is supported, and Redis 7.2 or later (was documented up to 8.0).
- Accepted versions: falcon 4.0.2 to 5 excluded, redis-py 7.4.1 to 8 excluded (was 6.4.0), hiredis 3.4.1 to 4 excluded in the `perf` extra.
- The ngram and editdistance libraries are no longer dependencies.
- addok can connect to Redis as a user, with TLS and with a client certificate: `REDIS` takes `username`, `ssl`, `ssl_ca_certs`, `ssl_certfile` and `ssl_keyfile`.
- The temporary `setuptools < 81` build pin is removed; building requires setuptools 77 or later.
- Searches use less CPU, in addok and in Redis, with the same results.
- A search with `type=housenumber` and no housenumber in the query returns at once.
- `/reverse` finds the nearest results up to 10 km away, instead of a few hundred meters (`REVERSE_MAX_DISTANCE`, or `max_distance` in the request), and is faster. Documents must be reindexed.
- With a center (`lat` and `lon`), `/search` ranks nearby results first; farther away, a street of a large city can still rank before one of a village a little nearer. `GEO_DISTANCE_SCALE` sets what is near, according to the density of the data, and `IMPORTANCE_WEIGHT_WITH_CENTER` how much the importance counts. Scores change with a center, and in `/reverse`, where they decrease faster with the distance.
- With a center, `/search` also looks for the documents around it, up to about 20 km away (`GEOHASH_COARSE_PRECISIONS`), including while typing: a "rue de la mairie" or a locality nearby is found even when many others have the same name. Documents must be reindexed.
- With a center and autocomplete, a nearby name that starts with the query can rank before the same words far away (`AUTOCOMPLETE_SCORE_WITH_CENTER`).
- A misspelled word is corrected when all the others are frequent: "Rue de Tinseua" finds "Rue de Tinseau" (#[437](https://github.com/addok/addok/issues/437)). If you set `RESULTS_COLLECTORS_PYPATHS`, add `addok.fuzzy.misspelled_among_commons_collector` before `bucket_with_meaningful`.
- Names made only of very frequent words, like "Rue de la Loire", are found much more often without their city, and most of the slowest searches, like "rue de la", are faster. When all the words are above `INTERSECT_LIMIT`, addok reads the most important documents and the names that are long enough to hold all the words, and only intersects the sets if this is not enough (#[437](https://github.com/addok/addok/issues/437)).
- A filter above `INTERSECT_LIMIT` is no longer searched alone when no document has the words of the query: with `type=street`, this could take seconds.
- With a `limit`, `/reverse` returns the nearest housenumbers, even of the same street, instead of one per street (#[545](https://github.com/addok/addok/issues/545)).
- Documents are also indexed in wider geohash cells (`GEOHASH_COARSE_PRECISIONS`), which takes about 4 % more memory in Redis for the whole of France.

### Removed

- msgpack and CSV file loaders, which did not work with the default import chain.

### Fixes

- Boolean settings set by environment variables take `true`/`false`, `yes`/`no` or `on`/`off` (`ADDOK_LOG_QUERIES=False` turned the logs on); other words stop addok at startup.
- `addok batch` clears the cache of multi-value and combined filters when done, so they see the imported documents.
- Fuzzy searches running at the same time in one process (threads, gevent) could fail.
- Every process returns results of equal score in the same order (#[927](https://github.com/addok/addok/issues/927)).
- Every process returns the same results when a search falls back on groups of related words of the query.
- A filtered search whose meaningful words find nothing tries its common words within the filters before the filters alone.
- A latitude or longitude of 0 is taken into account.
- `/health` answers 503, with the reason, when searches cannot work: Redis is unavailable or still loading its data, the index is empty, or the document store is unavailable or does not have the documents of the index. It answered 500 or 200.
- `/search` and `/reverse` answer 400 to a `limit` outside 1..100.
- `/search` and `/reverse` answer 400, instead of failing, to a latitude of 90 and to `nan` coordinates.
- A document refused at import (no name, empty coordinates) no longer stays partly indexed, which made `/reverse` fail around it. If a valid version was already indexed, it is kept.
- A document or a housenumber with a missing, null or out of range latitude or longitude makes the import refuse the document, instead of stopping or accepting it.
- An empty housenumber is ignored at import, with a message.
- Reverse no longer fails in verbose mode.
- `STRDISTANCE`, in the shell, shows the text score that searches use.
- `CENTER lat lon` works in the shell, instead of stopping it.
- Reverse skips a candidate whose document is missing, as search does, instead of failing.
- An `AttributeError` raised in a plugin's hook is no longer swallowed.
- The blocked plugin message names the plugin.
- `addok batch` exits instead of hanging when its input cannot be read.
- addok starts when the number of CPUs is unknown.
- pytest plugin: the `config` fixture removes the settings a test adds and supports `del`.

### Development

- Benchmark tool in `benchmarks/`.
- CI lints with ruff.

## 1.3.2 (2025-11-27)

### Changes

- **Multi-value filter support in shell** (#[922](https://github.com/addok/addok/pull/922)): All shell search commands (SEARCH, EXPLAIN, BUCKET, BENCH, REVERSE) now support multi-value filters using parameter repetition (`TYPE street TYPE city`) or pipe separator (`TYPE street|city`).
- **Housenumber filtering with multi-value filters** (#[921](https://github.com/addok/addok/pull/921)): Fixed housenumber type filtering logic to properly handle multi-value filters (e.g., `type=housenumber&type=street`) in both `search()` and `reverse()` functions.

## 1.3.1 (2025-11-16)

### Changes

- **Multi-value filters improvements** (#[914](https://github.com/addok/addok/pull/914), #[915](https://github.com/addok/addok/pull/915)): The multi-value filter separator is now configurable via `FILTERS_MULTI_VALUE_SEPARATOR` parameter (default: `' '`). Set to `None` to disable separator parsing (multiple parameters still work). Additionally, the Python API (`search()`, `reverse()`) now accepts lists directly for multi-value filters (e.g., `type=["street", "city"]`), while the HTTP layer handles string parsing. Single string values remain supported for backward compatibility. This improves code clarity and type safety while maintaining full HTTP API compatibility.
- **Temporary setuptools pin** (#[913](https://github.com/addok/addok/pull/913)): Added `setuptools < 81` constraint to avoid deprecation warnings from `pkg_resources`. This temporary fix will be removed in the next major version when migrating away from `pkg_resources`.

## 1.3.0 (2025-11-02)

### Breaking changes

- Update `redis` to 6.4.0 and `hiredis` to 3.3.0 for Redis 8 compatibility
- Minimum Redis version requirement increased from 5.0 to 7.2 (required by redis-py 6.x)
- `hiredis` is now an optional dependency for performance optimization. Install with `pip install addok[perf]` to enable it. Addok will work without it but with slightly reduced Redis performance.

### New features

- **Multi-value filters with OR logic**: Filters now support multiple values using the `+` separator (e.g., `?type=street+city`). This allows searching for documents matching any of the specified values. Multi-value filters work on both `/search/` and `/reverse/` endpoints.
- Add `MAX_FILTER_VALUES` configuration option to control the maximum number of values allowed in a multi-value filter (default: 10)

### Changes

- Add Python 3.14 support
- Modernize Python packaging to use `pyproject.toml` (PEP 621)
- Development dependencies moved to optional `[dev]` group: use `pip install -e .[dev]` for development setup
- **Enable multiprocessing on macOS**: Use `spawn` context instead of `fork` to ensure proper Redis connection handling and avoid fork-safety issues on macOS. This makes macOS behavior consistent with production Linux environments.
- **Improved filter strategy for common tokens**: When searching with only common tokens (high frequency) and filters, the system now intelligently compares filter size with token frequency to choose the most efficient strategy (Redis intersection vs manual scan). This can significantly improve performance when using filters that are more selective than the search tokens (e.g., searching `"la"` with `type=locality` or region-based filters).

## 1.2.1 (2025-08-26)

- Make results more deterministic (#[899](https://github.com/addok/addok/pull/899))

## 1.2.0 (2025-06-01)

- Add Python 3.12 and 3.13 support
- Update `falcon` to 4.0.2
- Update multiple small dependencies
- Some minor code improvements
- Drop Cython support
- Drop Python 3.7 and 3.8 support (end of life since 27 Jun 2023 and 7 Oct 2024)

## 1.1.2 (2024-01-26)

- Improve values handling in index and deindex methods (#798)

## 1.1.1

- Make `addok ngrams` work again on macOS
- Disable multiprocessing on macOS (affect only ngrams generation)
- Update `redis` to 4.5.4 and `hiredis` to `2.2.2`

## 1.1.0

- Drop Python 3.6 support (end of life since 23 Dec 2021)
- Added `/health` endpoint to monitor Addok (#[750](https://github.com/addok/addok/issues/750))

## 1.1.0-rc2

- Added `load_csv_file` batch loader
- Fixed `type=housenumber` also returning other results in some cases (#[478](https://github.com/addok/addok/issues/478))
- Fixed ordering of housenumbers with non alpha-num chars (#[656](https://github.com/addok/addok/issues/656))
- Added `ID_FIELD` to control which field is used as document `_id`
- `config.SYNONYMS_PATH` is now `config.SYNONYMS_PATHS` and is a list to allow
  multiple files
- Fixed non unique id across multiple docker sharing same Redis instance (#[607](https://github.com/addok/addok/issues/607))
- Added more variants for `lat` and `lon` params and better control their values (#[592](https://github.com/addok/addok/issues/592))
- Better ordering of candidates in case of autocomplete (#[494](https://github.com/addok/addok/issues/494))
- By default, use more common chars when building fuzzy variants
- Added python >= 3.8 compat
- Restore legacy scoring algorithm (#[746](https://github.com/addok/addok/issues/746)): the new experimental scoring must be
  activated manually, replacing `addok.helpers.results.score_by_ngram_distance` with
  `addok.helpers.results.score_by_str_distance` in `SEARCH_RESULT_PROCESSORS_PYPATHS`


## 1.1.0-rc1

- Faster new scoring algorithm (#[431](https://github.com/addok/addok/issues/431))
- Upgraded Falcon to 1.4.1
- `autocomplete` and `fuzzy` are not adding any more their collectors automagically,
  instead they are now hard coded in the default config; if you haven't changed
  `RESULTS_COLLECTORS_PYPATHS` in your local config this should not impact you,
  otherwise, see "Upgrading" below.
- Added a slow queries logger (see [config](config.md#slow_queries-integer) for usage)

### Upgrading to 1.1.0-rc1

If you have changed `RESULTS_COLLECTORS_PYPATHS` in your local config file, make
sure to add manually `fuzzy` and `autocomplete` ones. Check the
[config doc](config.md) for an example.

## 1.0.3

- make it work with python >= 3.8
- upgrade python deps

## 1.0.2

- allow to connect to Redis through unix socket
- fix reverse not honouring extra housenumber fields
- fix default BATCH_WORKERS values failing on systems with only one CPU

## 1.0.1

- Upgraded Falcon to 1.2.0
- Fix bug when search request is empty but lat and lon are given and valid
- Handle filters when doing a manual scan with Lua
- Allow to configure Redis password from config

## 1.0.0

The 1.0.0 has been a big rewrite, with main features:

- split in [plugins](http://addok.readthedocs.io/en/latest/plugins/)
- allow for external storage of documents (in SQLite, PostgreSQL, etc.)
- use LUA scripting for performances
- less RAM consumption
- replaced Flask by Falcon for performances
- housenumbers are not indexed anymore (to gain RAM), they are only matched in
  result postprocessing

It contains many breaking changes. Best option when possible is to restart
from scratch (see the [tutorial](http://addok.readthedocs.io/en/latest/tutorial/))
and reindex everything.

### Breaking changes

- `PROCESSORS`, `INDEXERS`, etc. have been renamed to `PROCESSORS_PYPATHS`,
  `INDEXERS_PYPATHS`, etc.
- `HOUSENUMBERS_PROCESSORS` have been removed
- config must now be loaded by `from addok.config import config`
- removed `DEINDEXERS`, now `INDEXERS` must point to python classes having both
  `index` and `deindex` methods
- endpoints API changed
- by default, documents are now stored in a separate Redis database
- the key "id" is not required anymore in the loaded data and as such has been
  removed from the geojson Feature root.

### Minor changes

- index multi values in filters
- add a "reset" command to reset all data (indexes and documents)
- added `quote` parameter for CSV endpoints (now in addok-csv plugin)
- addok now tries to read config from `/etc/addok/addok.conf` as fallback
- `SMALL_BUCKET_LIMIT` is now a setting

Also check the new [FAQ](http://addok.readthedocs.io/en/latest/faq/) section
in the documentation.


## 0.5.0
- Expose housenumber parent name in result geojson
- add support for housenumber payload ([#134](https://github.com/addok/addok/issues/134))
- Fix clean_query being too much greedy for "cs" ([#125](https://github.com/addok/addok/issues/125)
- also accept long for longitude
- replace "s/s" in French preprocessing
- fix autocomplete querystring casting to boolean
- Always add housenumber in label candidates if set ([#120](https://github.com/addok/addok/issues/120))
- make CSVView more hackable by plugins ([#116][https://github.com/addok/addok/issues/116))


## 0.4.0
- fix filters not taken into account in manual scan ([#105](https://github.com/addok/addok/issues/105))
- added experimental list support for document values
- Added MIN_EDGE_NGRAMS and MAX_EDGE_NGRAMS settings ([#102](https://github.com/addok/addok/issues/102))
- documented MAKE_LABELS setting
- Allow to pass functions as PROCESSORS, instead of path
- remove raw housenumbers returned in result properties
- do not consider filter if column is empty, in csv ([#109](https://github.com/addok/addok/issues/109))
- allow to pass lat and lon to define columns to be used for geo preference, in csv ([#110](https://github.com/addok/addok/issues/110))
- replace "s/" by "sur" in French preprocessing ([#107](https://github.com/addok/addok/issues/107))
- fix server failing when document was missing `importance` value
- refuse to load if `ADDOK_CONFIG_MODULE` is given but not found
- allow to set ADDOK_CONFIG_MODULE with command line parameter `--config`
- mention request parameters in geojson ([#113](https://github.com/addok/addok/issues/113))


## 0.3.1

- fix single character wrongly glued to housenumber ([#99](https://github.com/addok/addok/issues/99))

## 0.3.0

- use housenumber id as result id, when given ([#38](https://github.com/addok/addok/issues/38))
- shell: warn when requested id does not exist ([#75](https://github.com/addok/addok/issues/75))
- print filters in debug mode
- added filters to CSV endpoint ([#67](https://github.com/addok/addok/issues/67))
- also accept `lng` as parameter ([#88](https://github.com/addok/addok/issues/88))
- add `/get/` endpoint ([#87](https://github.com/addok/addok/issues/87))
- display distance in meters (not kilometers)
- add distance in single `/reverse/` call
- workaround python badly sniffing csv file with only one column ([#90](https://github.com/addok/addok/issues/90))
- add housenumber in csv results ([#91](https://github.com/addok/addok/issues/91))
- CSV: renamed "result_address" to "result_label" ([#92](https://github.com/addok/addok/issues/92))
- no BOM by default in UTF-8
