# Benchmarks

Measure addok's response times and results on a real dataset, to spot
regressions and slow queries when addok, its plugins or its configuration
change. A run is compared to another run, for example the last release against a
branch. When the data tells the right answer to a query, the report also says
how often each run finds it.

It runs locally, on demand: a whole country takes several GB of memory in Redis.

## Requirements

- `redis-server` and `redis-cli`: the bench starts its own Redis, on port 6390.
- One virtualenv per addok version to measure, with the plugins the dataset
  needs (listed in its `dataset.json`) and `addok-sqlite-store` to store
  documents in SQLite. The bench measures the addok of the Python it runs with.

## Usage

```sh
python benchmarks/bench.py ban fetch                       # download, check the sha256
python benchmarks/bench.py ban index ref                   # or --store sqlite
python benchmarks/bench.py ban run --name ref --index ref  # all series
python benchmarks/bench.py ban run --name ref-off --index ref --autocomplete off
python benchmarks/bench.py ban run --name ref-typing --index ref --typing complete degraded
/path/to/other/venv/bin/python benchmarks/bench.py ban run --name my-branch --index ref complete reverse
python benchmarks/bench.py ban report ref my-branch        # Markdown, on the series both runs have
python benchmarks/bench.py ban load --index ref            # 1, 2, 4, 8 processes
python benchmarks/bench.py ban load --index ref reverse    # one series only
```

`ban` is the dataset, a folder next to `bench.py`. Index and run names (`ref`,
`my-branch`, etc. above) are free labels: `index NAME` saves an index under
`DATASET/indexes/NAME/` and `run --name NAME` its results under
`DATASET/results/NAME/`, then `--index` and `report` refer to them by these
names. Pick names that say what was measured, such as the reference version
and the branch compared to it: both record the versions of the packages
installed.

- An index is built once, saved, and served again by `run` and `load`
  (Redis restarts on it when needed, without persistence). Indexing the same
  data with another addok is only needed when indexing itself changed.
- `run` goes through the corpus `--repeat` times (3 by default) and keeps the
  fastest time of each query. For queries above 100 ms, it records the timed
  steps of addok's verbose mode. Results go to `DATASET/results/NAME/`.
- Search has two modes, autocomplete on or off: `--autocomplete on|off`,
  `on` by default as in the HTTP API. Runs in both modes compare directly,
  query by query.
- `--typing` sends every prefix of the searches instead of the whole query,
  as typed in a search field (with autocomplete on, by default), on 100
  queries per category (`--sample` changes it, and also works without
  `--typing`). Reverse queries are skipped. `complete` and `degraded` give
  about 21,000 prefixes, all series about 62,000, so pick the series.
- `report` on one run lists times per category, slowest queries with their
  longest steps, Redis commands and errors. On two runs, it lists the queries
  whose time changed (at least x1.5 and 2 ms) and those whose results changed.
- For the queries that have an expected answer, `report` gives its place in the
  results: first, further, or missing. With `--typing`, it gives the number of
  letters to type before it is in the results, and the share of the prefixes
  whose results have it. With a center, it also gives how often the first result
  is more than 30 km away while the right answer, whose name begins with what is
  typed, is at most 10 km away. As an average hides what gets worse, it counts
  the right answers found by the first run and not by another one, and the other
  way round, with a sample of the lost ones. These tables, and the response
  times, accept more than two runs.

### Comparing two configurations

Any setting that addok reads from the environment can be changed for one run,
without editing `addok.conf`:

```sh
python benchmarks/bench.py ban run --name ref --index ref
ADDOK_BUCKET_MAX=200 python benchmarks/bench.py ban run --name bucket-200 --index ref
python benchmarks/bench.py ban report ref bucket-200
```

- Each run records the settings that `addok.conf` or the environment changes
  from addok's defaults, and `report` shows the ones that differ between the
  runs. Default values are not compared: they can change with the version of
  addok. Functions are compared by their name only.
- Some settings change what is indexed (`PROCESSORS_PYPATHS`, `FILTERS`,
  `GEOHASH_COARSE_PRECISIONS`, etc.). Give them to `index` too, under another
  index name. `run`, `load` and `report` tell when a run and its index do not
  have the same settings.
- A setting that the installed addok does not have stops the command, instead
  of being ignored.
- For a setting that cannot be given in the environment (`FIELDS`, a list of
  dictionaries), or for your own configuration as a whole, add a dataset folder
  with your `addok.conf`.

The figures measured with a configuration tell nothing certain about another
one: measure yours before drawing conclusions for your instance.

### Reading a comparison

Things to know when reading a comparison:

- On the same index, two runs of the same code give the same results: equal
  scores are ordered by `_id`, and autocomplete candidates of equal frequency
  by name. As `_id` is given at import, the order of equal scores changes
  between two indexes of the same data. With older versions of addok, it was
  undefined even on the same index (see #927), and a few other results changed
  between two processes. The report shows the results whose only change is the
  order of equal scores apart, as "ties only".
- Measure on an index reloaded from its save, as `index` leaves it: right after
  an import, Redis is noticeably slower.

## Datasets and series

Each dataset is a folder next to `bench.py`:

- `dataset.json`: source file (url, sha256, license), plugins, one line of
  description per series, mix of the load test;
- `addok.conf`: addok configuration for this data, Redis on port 6390;
- `series/*.jsonl`: one query per line, the arguments of `addok.core.search()`
  or `addok.core.reverse()`: what the user means to type and its filters.
  How it is played is the run's choice: no `autocomplete` here, and searches
  get `limit` 5 unless the line sets it.

```json
{"category": "degraded-typo", "search": {"query": "52 Avenue Pierre Curiie Draveil"}}
{"category": "reverse-type", "reverse": {"lat": 47.2295, "lon": 0.2503, "type": "street"}}
```

`expected` is optional: the `id` of the right answer, when the data tells it
without any doubt. With a center, `expected_km` is its distance from the center,
in kilometers, also taken from the data. It tells the report that the right
answer is near, even when no run finds it. Without it, the query does not count
among those whose right answer is near.

```json
{"category": "center-city-large", "search": {"query": "Lyon", "lat": 45.61415, "lon": 5.18659}, "expected": "69123", "expected_km": 31.6}
```

- An address or a city drawn from the data: itself.
- A name alone, with a center: the nearest place of that name. It is a
  convention: addok may rank a street of a large city before the one of a
  village a little nearer, on purpose (see `GEO_DISTANCE_SCALE` in the
  configuration). These then count as "further".

A query is identified by its content (without `expected` and `expected_km`), so
adding or editing lines leaves the other queries comparable. Parameters the
installed addok does not know make the query fail instead of being taken as
filters.

To make addok more reliable on your own data, add a dataset folder, or add
queries to an existing series. Keep series small: what matters is the variety
of cases, not the number of lines, and every query adds to the run time. Add
new cases rather than more of the same, and never rewrite a series in bulk:
git keeps every version.

`ban/` uses the French addresses of the Base Adresse Nationale (Licence
Ouverte 2.0), with addok-fr and addok-france. Its series are derived from that
data.
