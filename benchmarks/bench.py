"""Benchmark addok on a dataset: build an index once, measure the response
times and results of query series, and compare two runs.

    python benchmarks/bench.py DATASET COMMAND [options]

DATASET is a folder next to this file (for instance ban/) holding:

- dataset.json: the source file (url, sha256, license), the plugins it needs,
  one line of description per series and the mix of the load test;
- addok.conf: the addok configuration for this data, with Redis on the
  bench's own instance (port 6390);
- series/NAME.jsonl: one query per line, {"category": ..., "search": {...}}
  or {"category": ..., "reverse": {...}}, where the object holds the
  arguments of addok.core.search() or addok.core.reverse(): what the user
  means to type and its filters. How a search is played (autocomplete on or
  off, whole or keystroke by keystroke) is chosen when running. "expected",
  when the data tells it, is the id of the right answer, and "expected_km" its
  distance from the center of the search.

The addok measured is the one installed with the Python running this script:
install each version to measure in its own virtualenv.
"""

import argparse
import gzip
import hashlib
import inspect
import json
import multiprocessing
import os
import platform
import random
import shutil
import subprocess
import sys
import time
import urllib.request
from collections import defaultdict
from importlib.metadata import distributions, version
from pathlib import Path

PORT = 6390
SLOW_MS = 100  # Above this, a query is slow.
CHANGE_RATIO, CHANGE_MS = 1.5, 2  # A query's time changed if both are exceeded.
SEARCH_LIMIT = 5  # The HTTP API's default; a series line may set its own.
TYPING_SAMPLE = 100  # Queries per category played keystroke by keystroke.


class Dataset:
    def __init__(self, name):
        self.dir = Path(__file__).parent / name
        self.meta = json.loads((self.dir / "dataset.json").read_text())
        url = self.meta["source"]["url"]
        self.data = self.dir / "data" / url.rsplit("/", 1)[-1]

    def series(self, names=None):
        """{series: {id: query}}; a query's id is a hash of its content."""
        names = names or sorted(p.stem for p in (self.dir / "series").glob("*.jsonl"))
        out = {}
        for name in names:
            queries = {}
            for line in open(self.dir / "series" / f"{name}.jsonl"):
                q = json.loads(line)
                queries[ident(q)] = q
            out[name] = queries
        return out


def ident(query):
    query = {k: v for k, v in query.items() if k not in ("expected", "expected_km")}
    return hashlib.sha1(json.dumps(query, sort_keys=True, ensure_ascii=False).encode()).hexdigest()[:12]


def play(queries, typing=False, sample=None):
    """{id: query}: a series' queries as played. Whole, or with typing, every
    prefix of a sample of the searches, as typed in a search field (no prefix
    ending with a space), and no reverse. Ids are hashes of what is played: a
    query played whole keeps its id whatever the run."""
    if typing and sample is None:
        sample = TYPING_SAMPLE
    if sample is not None:  # The first ids of each category: always the same queries.
        ids = defaultdict(list)
        for qid in sorted(queries):
            ids[queries[qid]["category"]].append(qid)
        kept = {qid for cat in ids.values() for qid in cat[:sample]}
        queries = {qid: q for qid, q in queries.items() if qid in kept}
    if not typing:
        return queries
    played = {}
    for q in queries.values():
        for prefix in prefixes(q):
            played.setdefault(ident(prefix), prefix)
    return played


def prefixes(query):
    """The searches sent while the query is typed, shortest first."""
    text = query.get("search", {}).get("query", "")
    return [{**query, "search": {**query["search"], "query": text[:i]}}
            for i in range(1, len(text) + 1) if text[i - 1] != " "]


def redis(*args):
    return subprocess.run(["redis-cli", "-p", str(PORT), *args],
                          capture_output=True, text=True).stdout.strip()


def serve(directory):
    """(Re)start the bench's Redis on directory/dump.rdb, without persistence:
    the only save is the one made after an import."""
    redis("shutdown", "nosave")
    while redis("ping") == "PONG":
        time.sleep(0.2)
    subprocess.run(["redis-server", "--port", str(PORT), "--dir", str(directory),
                    "--dbfilename", "dump.rdb", "--save", "", "--appendonly", "no",
                    "--daemonize", "yes", "--logfile", str(directory / "redis.log")], check=True)
    while redis("ping") != "PONG":  # Answers LOADING while it reads the dump.
        time.sleep(0.5)


def use_index(ds, name):
    """Serve the index if needed and set the environment addok will read."""
    directory = ds.dir / "indexes" / name
    info = json.loads((directory / "info.json").read_text())
    if redis("config", "get", "dir").splitlines()[-1:] != [str(directory)]:
        serve(directory)
    os.environ["ADDOK_CONFIG_MODULE"] = str(ds.dir / "addok.conf")
    if info["store"] == "sqlite":
        os.environ["ADDOK_DOCUMENT_STORE_PYPATH"] = "addok_sqlite_store.SQLiteStore"
        os.environ["ADDOK_SQLITE_DB_PATH"] = str(directory / "addok.db")
    return info


def settings():
    """Load addok's configuration. Return the settings that addok.conf or an
    ADDOK_ environment variable changes, as {name: value}: addok reads both
    between its plugins' defaults and its own processing of the values."""
    from addok.config import Config, config
    load_local, load_from_env = Config.load_local, Config.load_from_env
    before, after = {}, {}

    def first(self):
        before.update(plain(self))
        load_local(self)

    def last(self):
        load_from_env(self)
        after.update(plain(self))

    Config.load_local, Config.load_from_env = first, last
    config.load()
    own = {"CONFIG_MODULE", "SQLITE_DB_PATH"}  # Set by use_index.
    names = {k.removeprefix("ADDOK_") for k in os.environ if k.startswith("ADDOK_")} - own
    if unknown := names - after.keys():
        # Silently ignored by addok: refuse instead.
        sys.exit(f"Not a setting of this addok: {', '.join(sorted(unknown))}")
    return {k: after[k] for k in sorted(after.keys() - own) if after[k] != before.get(k)}


def plain(config):
    """A copy of the settings, to be saved and compared. Functions by name."""
    def name(value):
        return sorted(value) if isinstance(value, set) else getattr(value, "__name__", str(value))

    return json.loads(json.dumps({k: v for k, v in config.items() if k.isupper()}, default=name))


def check_index(name, info, current):
    """Some settings change what is indexed, others do not: only tell."""
    if "settings" not in info:
        print(f"Index {name} does not say which settings it was built with.")
    elif names := different(info["settings"], current):
        print(f"Index {name} was built with another value of {', '.join(names)}. "
              "If this changes what is indexed, build another index.")


def different(a, b):
    return sorted(k for k in a.keys() | b.keys() if a.get(k) != b.get(k))


def packages():
    return sorted({f"{d.metadata['Name']}=={d.version}" for d in distributions()
                   if d.metadata["Name"].lower().startswith("addok")})


def sha256(path):
    digest = hashlib.sha256()
    with open(path, "rb") as f:
        while chunk := f.read(1 << 20):
            digest.update(chunk)
    return digest.hexdigest()


def fetch(ds, args):
    if not ds.data.exists():
        ds.data.parent.mkdir(exist_ok=True)
        print(f"Downloading {ds.meta['source']['url']}")
        urllib.request.urlretrieve(ds.meta["source"]["url"], ds.data.with_suffix(".part"))
        ds.data.with_suffix(".part").rename(ds.data)
    if sha256(ds.data) != ds.meta["source"]["sha256"]:
        sys.exit(f"{ds.data}: checksum differs from dataset.json")
    print(f"{ds.data}: checksum ok")


def index(ds, args):
    for plugin in ds.meta["plugins"] + (["addok-sqlite-store"] if args.store == "sqlite" else []):
        version(plugin)  # Fails if missing.
    directory = ds.dir / "indexes" / args.name
    directory.mkdir(parents=True)
    info = {"store": args.store, "packages": packages(), "data_sha256": ds.meta["source"]["sha256"]}
    (directory / "info.json").write_text(json.dumps(info, indent=2))
    serve(directory)  # Empty: no dump yet.
    use_index(ds, args.name)
    info["settings"] = settings()
    addok = shutil.which("addok", path=str(Path(sys.executable).parent))
    start = time.time()
    with gzip.open(ds.data) as data, open(directory / "batch.log", "w") as log:
        batch = subprocess.Popen([addok, "batch"], stdin=subprocess.PIPE, stdout=log, stderr=log)
        shutil.copyfileobj(data, batch.stdin)
        batch.stdin.close()
        if batch.wait():
            sys.exit(f"addok batch failed, see {directory / 'batch.log'}")
    info["batch_s"] = round(time.time() - start)
    with open(directory / "ngrams.log", "w") as log:
        subprocess.run([addok, "ngrams"], stdout=log, stderr=log, check=True)
    info["ngrams_s"] = round(time.time() - start) - info["batch_s"]
    redis("save")
    serve(directory)  # Measures right after an import are slower than on a reloaded index.
    info["redis_memory"] = redis("info", "memory").split("used_memory_human:")[1].split()[0]
    (directory / "info.json").write_text(json.dumps(info, indent=2))
    print(json.dumps(info, indent=2))


def load_addok():
    from addok.config import config
    config.load()
    from addok import core
    accepted = {f: set(inspect.signature(getattr(core, f)).parameters) | set(config.FILTERS)
                for f in ("search", "reverse")}
    return core, accepted


def call(core, accepted, query, autocomplete, verbose=False):
    function = "search" if "search" in query else "reverse"
    params = query[function]
    if unknown := set(params) - accepted[function]:
        # Would silently become filters: refuse instead.
        raise TypeError(f"not supported by this addok: {sorted(unknown)}")
    if function == "search":
        params = {"limit": SEARCH_LIMIT, **params, "autocomplete": autocomplete}
    return getattr(core, function)(**params, verbose=verbose)


def steps(core, accepted, query, autocomplete):
    """Timed lines of addok's verbose mode ("[ms] message")."""
    lines, original = [], core.BaseHelper.debug

    def debug(self, *args):
        original(self, *args)
        lines.append(self._debug[-1])

    core.BaseHelper.debug = debug
    try:
        call(core, accepted, query, autocomplete, verbose=True)
    finally:
        core.BaseHelper.debug = original
    return lines


def run(ds, args):
    info = use_index(ds, args.index)
    current = settings()
    check_index(args.index, info, current)
    core, accepted = load_addok()
    from addok.db import DB
    out_dir = ds.dir / "results" / args.name
    out_dir.mkdir(parents=True, exist_ok=True)
    autocomplete = args.autocomplete == "on"
    sample = TYPING_SAMPLE if args.typing and args.sample is None else args.sample
    for name in args.series or ds.series():
        path = ds.dir / "series" / f"{name}.jsonl"
        queries, series_sha256 = play(ds.series([name])[name], args.typing, sample), sha256(path)
        print(f"{name}: {len(queries)} queries x {args.repeat}", flush=True)
        if not queries:
            continue
        for query in list(queries.values())[: args.warmup]:
            try:
                call(core, accepted, query, autocomplete)
            except Exception:
                pass
        DB.config_resetstat()
        DB.slowlog_reset()
        # Whole passes rather than timings in a row, which all suffer the same
        # passing slowdown of the machine; each query keeps its fastest time.
        records = {qid: {"id": qid, "ms": float("inf")} for qid in queries}
        for _ in range(args.repeat):
            for qid, query in queries.items():
                record, start = records[qid], time.perf_counter()
                try:
                    results = call(core, accepted, query, autocomplete)
                    record["results"] = [[r.id, round(r.score, 6), str(r)] for r in results]
                    if "lat" in query.get("search", {}):
                        record["km"] = [round(r.distance / 1000, 1) for r in results]
                except Exception as e:  # Recorded, not fatal.
                    record["error"] = f"{type(e).__name__}: {e}"
                record["ms"] = min(record["ms"], round((time.perf_counter() - start) * 1000, 2))
        meta = {"series": name, "series_sha256": series_sha256,
                "index": args.index, "store": info["store"], "packages": packages(),
                "python": platform.python_version(), "redis": DB.info("server")["redis_version"],
                "repeat": args.repeat, "autocomplete": autocomplete, "typing": args.typing,
                "sample": sample, "settings": current, "index_settings": info.get("settings")}
        with open(out_dir / f"{name}.jsonl", "w") as out:
            out.write(json.dumps({"meta": meta}) + "\n")
            for qid, record in records.items():
                if record["ms"] > SLOW_MS and "error" not in record:
                    record["steps"] = steps(core, accepted, queries[qid], autocomplete)
                out.write(json.dumps(record, ensure_ascii=False) + "\n")
            slowlog = [{"us": e["duration"], "command": e["command"].decode(errors="replace")[:200]}
                       for e in DB.slowlog_get(128)]
            out.write(json.dumps({"redis": {"commandstats": DB.info("commandstats"),
                                            "slowlog": slowlog}}) + "\n")


def worker(queries, offset, warmup_s, seconds, results):
    core, accepted = load_addok()
    i, end_warmup = offset, time.time() + warmup_s
    latencies = []
    while True:
        now = time.time()
        if now > end_warmup + seconds:
            break
        start = time.perf_counter()
        try:
            call(core, accepted, *queries[i % len(queries)])
        except Exception:
            pass  # Errors are run's business; here only time counts.
        if now > end_warmup:
            latencies.append((time.perf_counter() - start) * 1000)
        i += 1
    results.put(latencies)


def load(ds, args):
    check_index(args.index, use_index(ds, args.index), settings())
    # {"series" or "series:typing": weight}, a frozen choice.
    mix = dict.fromkeys(args.series, 1) or ds.meta["load_mix"]
    played = {}
    for key in mix:  # Autocomplete on, as most interactive clients.
        name, _, how = key.partition(":")
        played[key] = [(q, True) for q in play(ds.series([name])[name], how == "typing").values()]
    rng = random.Random(0)
    picks = rng.choices(list(mix), weights=list(mix.values()), k=100_000)
    queries = [rng.choice(played[key]) for key in picks]
    ctx = multiprocessing.get_context("spawn")
    print("| processes | queries/min | p50 ms | p95 ms | p99 ms | Redis CPU |")
    print("|---:|---:|---:|---:|---:|---:|")
    for n in map(int, args.workers.split(",")):
        results = ctx.Queue()
        procs = [ctx.Process(target=worker, args=(queries, k * len(queries) // n, args.warmup,
                                                  args.seconds, results)) for k in range(n)]
        for p in procs:
            p.start()
        time.sleep(args.warmup)
        cpu = redis_cpu()
        latencies = sorted(ms for _ in procs for ms in results.get())
        cpu = redis_cpu() - cpu
        for p in procs:
            p.join()
        p50, p95, p99 = (pct(latencies, x) for x in (0.5, 0.95, 0.99))
        print(f"| {n} | {len(latencies) * 60 / args.seconds:.0f} | {p50:.1f} | {p95:.1f} | "
              f"{p99:.1f} | {100 * cpu / args.seconds:.0f} % |", flush=True)


def redis_cpu():  # Whole process: per-thread figures exist on Linux only.
    info = redis("info", "cpu")
    fields = dict(line.split(":") for line in info.splitlines() if ":" in line)
    return float(fields["used_cpu_sys"]) + float(fields["used_cpu_user"])


def pct(values, p):
    return values[min(len(values) - 1, int(len(values) * p))] if values else 0


def report(ds, args):
    from report import print_report  # Kept apart: it does not need addok.
    runs = {}
    for name in args.names:
        runs[name] = {}
        for path in sorted((ds.dir / "results" / name).glob("*.jsonl")):
            if args.series and path.stem not in args.series:
                continue
            lines = [json.loads(line) for line in open(path)]
            runs[name][path.stem] = (lines[0]["meta"], {r["id"]: r for r in lines[1:-1]}, lines[-1]["redis"])
    series, whole = {}, {}
    for s in [s for s in runs[args.names[0]] if all(s in r for r in runs.values())]:
        series[s] = {}
        for name in args.names:  # The queries as each run played them.
            meta = runs[name][s][0]
            series[s].update(play(ds.series([s])[s], meta["typing"], meta["sample"]))
            whole.update(play(ds.series([s])[s], sample=meta["sample"]))
    print_report(runs, series, whole)


def main():
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("dataset")
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("fetch", help="download the source file and check it")
    p = commands.add_parser("index", help="build an index with the addok installed here")
    p.add_argument("name")
    p.add_argument("--store", choices=["redis", "sqlite"], default="redis")
    p = commands.add_parser("serve", help="(re)start the bench's Redis on an index")
    p.add_argument("name")
    p = commands.add_parser("run", help="measure series (all by default)")
    p.add_argument("series", nargs="*")
    p.add_argument("--name", required=True, help="name of the results")
    p.add_argument("--index", required=True)
    p.add_argument("--repeat", type=int, default=3, help="passes, the fastest time is kept")
    p.add_argument("--warmup", type=int, default=500, help="queries run first, not measured")
    p.add_argument("--autocomplete", choices=["on", "off"], default="on",
                   help="search with autocomplete on (the HTTP default) or off")
    p.add_argument("--typing", action="store_true",
                   help="send every prefix of the searches instead of the whole query")
    p.add_argument("--sample", type=int,
                   help=f"queries per category (default: all, {TYPING_SAMPLE} with --typing)")
    p = commands.add_parser("report", help="report on one run, or compare two")
    p.add_argument("names", nargs="+")
    p.add_argument("--series", nargs="*")
    p = commands.add_parser("load", help="load test with parallel processes")
    p.add_argument("series", nargs="*",
                   help="played in equal parts (default: the mix of the dataset)")
    p.add_argument("--index", required=True)
    p.add_argument("--workers", default="1,2,4,8")
    p.add_argument("--seconds", type=int, default=60)
    p.add_argument("--warmup", type=int, default=5, help="seconds per step, not measured")
    args = parser.parse_args()
    ds = Dataset(args.dataset)
    if args.command == "serve":
        serve(ds.dir / "indexes" / args.name)
    else:
        globals()[args.command](ds, args)


if __name__ == "__main__":
    main()
