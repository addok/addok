"""Markdown report for bench.py: one run, or two runs compared query by query.

Results sharing a score are compared as a set: their order is not defined
(see addok issue #927).
"""

import json
import math

from bench import CHANGE_MS, CHANGE_RATIO, SLOW_MS, different, ident, pct, prefixes

SLOWEST = 25
LOST = 8
# While typing with a center: a first result is far, a right answer is near, and
# prefixes count from the third letter, the first that addok completes.
FAR_KM, NEAR_KM, FROM_LETTER = 30, 10, 3


def describe(query):
    function = "search" if "search" in query else "reverse"
    params = dict(query[function])
    if function == "search":
        text = params.pop("query")
    else:
        text = f"reverse {params.pop('lat')}, {params.pop('lon')}"
    return text[:60] + (f" {params}" if params else "")


def print_report(runs, series, whole):
    """runs: {name: {series: (meta, {id: record}, redis)}}; series: {series: {id: query}},
    as played; whole: {id: query}, before being typed keystroke by keystroke."""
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
    settings_table({n: [runs[n][s][0] for s in series] for n in names})
    print(f"\n## Response times (ms, {len(queries)} queries)\n")
    latency_table(records, queries)
    typing = {runs[n][s][0]["typing"] for n in names for s in series}
    if typing == {True}:
        typing_table(records, whole)
    elif typing == {False}:
        answers_table(records, queries)
    for name in names[1:]:
        lost_answers(names[0], records[names[0]], name, records[name], queries)
    if len(names) == 1:
        single(records[names[0]], [runs[names[0]][s][2] for s in series], queries)
    else:
        a, b = names[:2]
        time_changes(a, records[a], b, records[b], queries)
        result_changes(a, records[a], b, records[b], queries)


def settings_table(metas):
    """metas: {name: [meta of each series]}. The settings that are not the same
    everywhere: between runs, or between the series of a run."""
    # Older runs did not record them.
    known = {n: ms for n, ms in metas.items() if all("settings" in m for m in ms)}
    rows = {}
    for k in sorted({k for ms in known.values() for m in ms for k in m["settings"]}):
        values = {n: list(dict.fromkeys(f"`{json.dumps(m['settings'][k])}`" if k in m["settings"] else "default"
                                        for m in ms)) for n, ms in known.items()}
        if len({v for vs in values.values() for v in vs}) > 1:
            rows[k] = [" or ".join(vs) for vs in values.values()]  # Several: not the same for all its series.
    lines = []
    if rows:
        lines += [f"| setting | {' | '.join(known)} |", "|---|" + "---|" * len(known)]
        lines += [f"| `{k}` | {' | '.join(cells)} |" for k, cells in rows.items()]
        lines += ["", "default: the value of the addok measured, when nothing sets another one.", ""]
    elif len(known) == len(metas) > 1:
        lines += ["No difference in what addok.conf and the environment set.", ""]
    for n, ms in metas.items():
        notes = dict.fromkeys(map(index_note, ms)) if n in known else ["settings not recorded, maybe not the same"]
        lines += [f"- **{n}**: {note}" for note in notes if note]
    if lines:
        print("\n## Settings\n")
        print("\n".join(lines))


def index_note(meta):
    if meta["index_settings"] is None:
        return f"index {meta['index']} does not say which settings it was built with"
    if names := different(meta["index_settings"], meta["settings"]):
        return f"index {meta['index']} was built with another value of {', '.join(f'`{k}`' for k in names)}"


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


def answers_table(records, queries):
    """Where the right answer is, for the queries that have an expected one."""
    ids = [i for i, q in queries.items() if "expected" in q]
    if not ids:
        return
    ranks = {n: {i: rank(r[i], queries[i]["expected"]) for i in ids} for n, r in records.items()}
    print("## Right answer (% of the queries)\n")
    print("| category | n | " + " | ".join(f"{n} first | further | missing" for n in ranks) + " |")
    print("|---|---:|" + "---:|---:|---:|" * len(ranks))
    for cat in dict.fromkeys(queries[i]["category"] for i in ids):
        cells = []
        of = [i for i in ids if queries[i]["category"] == cat]
        for r in ranks.values():
            first = sum(r[i] == 1 for i in of)
            missing = sum(r[i] is None for i in of)
            cells += [f"{100 * n / len(of):.1f}" for n in (first, len(of) - first - missing, missing)]
        print(f"| {cat} | {len(of)} | {' | '.join(cells)} |")
    print()


def lost_answers(name_a, a, name_b, b, queries):
    """An average can go up while some answers are lost: count and show them."""
    kinds = {}
    for qid, q in queries.items():
        if "expected" in q:
            found = tuple(rank(r[qid], q["expected"]) is not None for r in (a, b))
            kinds.setdefault(q["category"], {}).setdefault(found, []).append(qid)
    if not kinds:
        return
    print(f"## Right answers lost and gained ({name_a} → {name_b})\n")
    print("In the results of one run and not of the other.\n")
    print("| category | n | lost | gained |")
    print("|---|---:|---:|---:|")
    for cat in [*kinds, "**all**"]:
        of = [found for c, found in kinds.items() if cat in (c, "**all**")]
        lost, gained = (sum(len(found.get(k, [])) for found in of) for k in ((True, False), (False, True)))
        print(f"| {cat} | {sum(len(ids) for found in of for ids in found.values())} | {lost} | {gained} |")
    lost = {cat: found[True, False] for cat, found in kinds.items() if (True, False) in found}
    if lost:
        print(f"\n### Lost (at most {LOST} per category)\n")
        print(f"| query | category | {name_a} | first result of {name_b} |")
        print("|---|---|---:|---|")
    for cat, ids in lost.items():
        for qid in ids[:: math.ceil(len(ids) / LOST)]:
            top = (b[qid].get("results") or [[None, 0, "∅"]])[0]
            print(f"| {describe(queries[qid])} | {cat} | {rank(a[qid], queries[qid]['expected'])} | {top[2]} |")
    print()


def typing_table(records, whole):
    """How many letters to type before the right answer is in the results, how
    often it is in them at any moment, and how often the first result is far
    when the right answer is near."""
    typed = {i: [ident(p) for p in prefixes(q)] for i, q in whole.items() if "expected" in q}
    typed = {i: ps for i, ps in typed.items() if all(p in r for r in records.values() for p in ps)}
    if not typed:
        return
    never = float("inf")
    near = {i for i in typed if whole[i].get("expected_km", math.inf) <= NEAR_KM}
    print("## While typing\n")
    print("| category | n | whole query | "
          + " | ".join(f"{n} letters | never | found | far first" for n in records) + " |")
    print("|---|---:|---:|" + "---:|---:|---:|---:|" * len(records))
    for cat in [*dict.fromkeys(whole[i]["category"] for i in typed), "**all**"]:
        of = [i for i in typed if cat in (whole[i]["category"], "**all**")]
        cells = [f"{pct(sorted(len(typed[i]) for i in of), .5)}"]
        for r in records.values():
            letters = sorted(next((k for k, p in enumerate(typed[i], 1) if rank(r[p], whole[i]["expected"])), never)
                             for i in of)
            median = pct(letters, .5)
            cells += ["never" if median == never else f"{median}", f"{100 * letters.count(never) / len(of):.1f} %"]
            found = [rank(r[p], whole[i]["expected"]) is not None for i in of for p in typed[i]]
            cells.append(f"{100 * sum(found) / len(found):.1f} %")
            shown = [r[p] for i in of if i in near for p in typed[i][FROM_LETTER - 1:]]
            # Older runs did not record the distance of their results.
            known = shown and all("km" in s or "error" in s for s in shown)
            cells.append(f"{100 * sum(map(is_far, shown)) / len(shown):.1f} %" if known else "")
        print(f"| {cat} | {len(of)} | {' | '.join(cells)} |")
    print(f"""
- letters: how many to type before the right answer is in the results (median, spaces not counted).
- never: queries whose right answer never is.
- found: prefixes whose results have the right answer.
- far first: prefixes, from {FROM_LETTER} letters, whose first result is more than {FAR_KM} km away, or that
  have no result, when the right answer is at most {NEAR_KM} km away, found or not.
""")


def is_far(record):
    return not record.get("km") or record["km"][0] > FAR_KM


def rank(record, expected):
    """1 for the first result, None when the right answer is missing."""
    ids = [i for i, _, _ in record.get("results", [])]
    return ids.index(expected) + 1 if expected in ids else None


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
