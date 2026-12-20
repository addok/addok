"""Markdown report for bench.py: one run, or two runs compared query by query.

Results sharing a score are compared as a set: their order is not defined
(see addok issue #927).
"""

from bench import CHANGE_MS, CHANGE_RATIO, SLOW_MS, pct

SLOWEST = 25


def describe(query):
    function = "search" if "search" in query else "reverse"
    params = dict(query[function])
    if function == "search":
        text = params.pop("query")
    else:
        text = f"reverse {params.pop('lat')}, {params.pop('lon')}"
    return text[:60] + (f" {params}" if params else "")


def print_report(runs, series):
    """runs: {name: {series: (meta, {id: record}, redis)}}; series: {series: {id: query}}."""
    names = list(runs)
    # Only the queries measured in every run and still in the series files.
    queries = {qid: q for s, qs in series.items() for qid, q in qs.items()
               if all(qid in runs[n][s][1] for n in names)}
    records = {n: {qid: r for s in series for qid, r in runs[n][s][1].items() if qid in queries}
               for n in names}
    print(f"# Bench: {' → '.join(names)}\n")
    for n in names:
        meta = next(iter(runs[n].values()))[0]
        print(f"- **{n}**: {', '.join(meta['packages'])}; store {meta['store']}; index {meta['index']}; "
              f"Python {meta['python']}; Redis {meta['redis']}; {meta['repeat']} passes; "
              f"autocomplete {'on' if meta['autocomplete'] else 'off'}"
              + ("; typing" if meta["typing"] else "")
              + (f"; {meta['sample']} per category" if meta["sample"] else ""))
    for s in series:
        shas = {runs[n][s][0]["series_sha256"][:12] for n in names}
        note = "" if len(shas) == 1 else " (series changed between runs: common queries only)"
        print(f"- series **{s}**: {len(series[s])} queries{note}")
    print(f"\n## Response times (ms, {len(queries)} queries)\n")
    latency_table(records, queries)
    if len(names) == 1:
        single(records[names[0]], [runs[names[0]][s][2] for s in series], queries)
    else:
        a, b = names[:2]
        time_changes(a, records[a], b, records[b], queries)
        result_changes(a, records[a], b, records[b], queries)


def latency_table(records, queries):
    names = list(records)
    head = " | ".join(f"{n} p50 | p95 | p99 | max | > {SLOW_MS} ms" for n in names)
    print(f"| category | n | {head} |")
    print("|---|---:|" + "---:|---:|---:|---:|---:|" * len(names))
    cats = list(dict.fromkeys(q["category"] for q in queries.values()))
    for cat in cats + ["**all**"]:
        ids = [i for i, q in queries.items() if cat == "**all**" or q["category"] == cat]
        cells = []
        for n in names:
            ms = sorted(records[n][i]["ms"] for i in ids)
            slow = sum(m > SLOW_MS for m in ms)
            cells.append(f"{pct(ms, .5):.1f} | {pct(ms, .95):.1f} | {pct(ms, .99):.1f} | {ms[-1]:.0f} | {slow}")
        print(f"| {cat} | {len(ids)} | {' | '.join(cells)} |")
    print()


def heaviest_steps(steps, count=3):
    """Largest gaps between addok's timed debug lines ("[12.345] message")."""
    timed = []
    for line in steps:
        try:
            timed.append((float(line[1:line.index("]")]), line[line.index("]") + 2:]))
        except ValueError:
            continue
    gaps = [(b[0] - a[0], b[1]) for a, b in zip(timed, timed[1:], strict=False)]
    return "; ".join(f"{ms:.0f} ms → {msg[:70]}" for ms, msg in sorted(gaps, reverse=True)[:count])


def single(records, redis_stats, queries):
    print("## Slowest queries\n")
    print("| ms | category | query | longest steps |")
    print("|---:|---|---|---|")
    for qid, r in sorted(records.items(), key=lambda kv: -kv[1]["ms"])[:SLOWEST]:
        q = queries[qid]
        print(f"| {r['ms']:.0f} | {q['category']} | {describe(q)} | {heaviest_steps(r.get('steps', []))} |")
    print("\n## Redis\n")
    totals = {}
    for stats in redis_stats:
        for cmd, s in stats["commandstats"].items():
            t = totals.setdefault(cmd.removeprefix("cmdstat_"), [0, 0])
            t[0] += s["calls"]
            t[1] += s["usec"]
    print("| command | calls | total µs | µs per call |")
    print("|---|---:|---:|---:|")
    for cmd, (calls, usec) in sorted(totals.items(), key=lambda kv: -kv[1][1])[:10]:
        print(f"| {cmd} | {calls} | {usec} | {usec / calls:.1f} |")
    slowlog = sorted((e for stats in redis_stats for e in stats["slowlog"]), key=lambda e: -e["us"])
    print("\nLongest commands in Redis' slow log:\n")
    for e in slowlog[:10]:
        print(f"- {e['us'] / 1000:.1f} ms: `{e['command'][:120]}`")
    errors = [(qid, r) for qid, r in records.items() if "error" in r]
    print(f"\nErrors: {len(errors)}")
    for qid, r in errors[:10]:
        print(f"- {describe(queries[qid])}: {r['error']}")
    print()


def time_changes(name_a, a, name_b, b, queries):
    changed = []
    for qid in queries:
        if "error" in a[qid] or "error" in b[qid]:
            continue  # An error is no timing: errors are counted with the results.
        ms_a, ms_b = a[qid]["ms"], b[qid]["ms"]
        ratio = max(ms_b, 0.1) / max(ms_a, 0.1)
        if abs(ms_b - ms_a) >= CHANGE_MS and max(ratio, 1 / ratio) >= CHANGE_RATIO:
            changed.append((ratio, qid, ms_a, ms_b))
    slower = sorted((c for c in changed if c[0] > 1), reverse=True)
    faster = sorted(c for c in changed if c[0] < 1)
    print(f"## Queries whose time changed ({name_a} → {name_b})\n")
    print(f"At least x{CHANGE_RATIO} and {CHANGE_MS} ms: {len(slower)} slower, {len(faster)} faster.\n")
    for title, rows in (("Slower", slower), ("Faster", faster)):
        if rows:
            print(f"### {title}\n")
            print(f"| query | category | {name_a} ms | {name_b} ms | ratio |")
            print("|---|---|---:|---:|---:|")
            for ratio, qid, ms_a, ms_b in rows[:20]:
                q = queries[qid]
                print(f"| {describe(q)} | {q['category']} | {ms_a:.1f} | {ms_b:.1f} | x{ratio:.2f} |")
            print()


def normalized(record):
    """Top results as (score, id) sorted, so that ties compare as sets."""
    return sorted((-score, i) for i, score, _ in record.get("results", []))


def result_changes(name_a, a, name_b, b, queries):
    print(f"## Result changes ({name_a} → {name_b})\n")
    columns = ("error", "first result", "rest of the results", "scores only", "ties only")
    changes = {}
    for qid, q in queries.items():
        ra, rb = normalized(a[qid]), normalized(b[qid])
        if ("error" in a[qid]) != ("error" in b[qid]):
            kind = "error"
        elif ra == rb:
            continue
        elif [s for s, _ in ra] == [s for s, _ in rb]:
            kind = "ties only"  # Same scores, other ids among equal scores.
        elif [i for _, i in ra] == [i for _, i in rb]:
            kind = "scores only"
        elif [i for _, i in ra[:1]] != [i for _, i in rb[:1]]:
            kind = "first result"
        else:
            kind = "rest of the results"
        changes.setdefault(q["category"], {}).setdefault(kind, []).append(qid)
    if not changes:
        print("No change.\n")
        return
    print(f"| category | {' | '.join(columns)} |")
    print("|---|" + "---:|" * len(columns))
    for cat, kinds in changes.items():
        print(f"| {cat} | {' | '.join(str(len(kinds.get(c, []))) for c in columns)} |")
    firsts = [qid for kinds in changes.values() for qid in kinds.get("first result", [])[:5]]
    if firsts:
        print("\n### Changed first results (sample)\n")
        print(f"| query | {name_a} | {name_b} |")
        print("|---|---|---|")
    for qid in firsts:
        tops = []
        for r in (a[qid], b[qid]):
            top = (r.get("results") or [[None, 0, "∅"]])[0]
            tops.append(f"{top[2]} ({top[1]})")
        print(f"| {describe(queries[qid])} | {tops[0]} | {tops[1]} |")
    print()
