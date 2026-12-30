# Upgrading to 1.4

What to check when you come from any 1.x version. With French addresses, most of the changes
are in the plugins: also read
[what is new for them](france.md#upgrade-an-existing-instance).

## Requirements

- Python 3.10 or later, and Redis 7.2 or later.
- The index must be built again: run `addok reset`, and [import your data](import.md) again.
- If you use addok-csv, update it too: with its older versions, filtering by a column fails.

## Configuration

There is nothing to do for the settings you did not change.

- `SEARCH_RESULT_PROCESSORS_PYPATHS`: remove `adjust_scores`, and replace
  `score_by_str_distance` with `score_by_ngram_distance`. addok does not start with the old ones.
- `RESULTS_COLLECTORS_PYPATHS`: start again from the [default list](config.md), which has new
  steps, and put your changes back. Without these steps, some searches find less.
- `LOG_QUERIES`, `LOG_NOT_FOUND` or `SLOW_QUERIES`: also set `LOG_DIR`. The logs now go to the
  directory where addok is started, and addok does not start if it cannot write there.
- `GEOHASH_PRECISION`: with another value than 7 or 8, also set `GEOHASH_COARSE_PRECISIONS`.
- `BATCH_FILE_LOADER_PYPATH`: `load_msgpack_file` and `load_csv_file` no longer exist.
- `DOCUMENT_STORE_PYPATH`: with addok-sqlite-store, set it to
  `'addok_sqlite_store.SQLiteStore'`. The plugin used to do it itself: without it, the documents
  go to Redis, and nothing tells you.

## Answers

From any version:

- **The scores change** when a search has a center, and in reverse geocoding. From 1.0, they
  change for all the searches. If an application only keeps the results above some score,
  check this value.
- **Reverse geocoding looks farther**: up to 10 km, instead of a few hundred meters. Where
  there was no result, there can now be one that is far away. Check its `distance`, or set the
  limit you want with `max_distance` in the request, or `REVERSE_MAX_DISTANCE` in the
  configuration.
- **Reverse geocoding can return several housenumbers of the same street**, when you ask for
  several results. It used to return only one for each street.
- **A `limit` outside 1..100 is refused** with a 400 error, in reverse geocoding too.
- **The health check can answer 503**, with the reason, when searches cannot work.
- **`attribution` and `licence` are only returned if you set them**: `ATTRIBUTION` and `LICENCE`
  no longer have a default value. They were "BANO" and "ODbL", whatever the data.
- **`version` is no longer returned.** It was always "draft".

From a version older than 1.3.1:

- **A filter value that has a space is now read as several values**: `city=Le+Bourget` looks for
  "Le" or "Bourget", and finds nothing. If your filters have such values, set
  [`FILTERS_MULTI_VALUE_SEPARATOR`](config.md) to another character, or to `None`.
- **The `filters` of the answer are lists**: `{"type": ["street"]}` instead of
  `{"type": "street"}`.
