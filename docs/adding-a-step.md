# Adding a step

Addok works in steps: it prepares each document, cuts texts into words, collects results, gives them
a score, etc. Each step is a function, and each list of steps is a setting: you can add yours, remove
one, or change their order.

You can write a function directly in your
[configuration file](config.md#registering-your-custom-config-file), as in the examples of this page,
or in a [plugin](writing-a-plugin.md) to use it on several instances.

## The lists of steps

| To change | Setting | Function |
|---|---|---|
| the documents, before they are indexed | `BATCH_PROCESSORS_PYPATHS` | `step(docs)` |
| what goes in the index | `INDEXERS_PYPATHS` | [a class](#what-goes-in-the-index) |
| the words of the documents and of the searches | `PROCESSORS_PYPATHS` | `step(tokens)` |
| the text of a search, before it is cut into words | `QUERY_PROCESSORS_PYPATHS` | `step(texts)` |
| how the words of a search are sorted (common, not found, etc.) | `SEARCH_PREPROCESSORS_PYPATHS` | `step(helper)` |
| how the results are collected | `RESULTS_COLLECTORS_PYPATHS` | `step(helper)` |
| the results of a search: score, label, etc. | `SEARCH_RESULT_PROCESSORS_PYPATHS` | `step(helper, result)` |
| the results of a reverse geocoding | `REVERSE_RESULT_PROCESSORS_PYPATHS` | `step(helper, result)` |
| the format of the answers | `RESULTS_FORMATTERS_PYPATHS` | `step(result)` |

The [configuration](config.md) page gives the default steps of each list. After a change in one of the
first three, run `addok reset` and import your data again.

## Documents, words and texts

These functions receive all the items, and yield them for the next step. With `yielder`, you write
them for one item: it receives the item, and returns it.

For example, this step gives each document an importance that depends on its population:

```python
from addok.config.default import BATCH_PROCESSORS_PYPATHS
from addok.helpers import yielder


@yielder
def importance_from_population(doc):
    if doc and 'population' in doc:
        doc['importance'] = min(doc['population'] / 1_000_000, 1)
    return doc


BATCH_PROCESSORS_PYPATHS.insert(1, importance_from_population)
```

It comes second, after the step that reads the JSON. `doc` is `None` when a line is not valid.

And this one completes the German abbreviation of "straße", so that `Hauptstr.` finds `Hauptstraße`:

```python
from addok.config.default import PROCESSORS_PYPATHS
from addok.helpers import yielder


@yielder
def complete_street(token):
    if token.endswith('str'):
        return token.update(token + 'asse')
    return token


PROCESSORS_PYPATHS.insert(2, complete_street)
```

It comes third, after the steps that cut the text into words, and remove upper case and accents. A
word is a `Token`: change it with its `update` method, which keeps its position in the text.

## What goes in the index

An indexer is a class with two methods, which add a document to the index, and remove it:

```python
class MyIndexer:

    @staticmethod
    def index(pipe, key, doc, tokens, **kwargs):
        ...

    @staticmethod
    def deindex(db, key, doc, tokens, **kwargs):
        ...
```

`key` is the key of the document in Redis. `pipe` and `db` are Redis clients: `pipe` sends its
commands later, all at once, so it cannot read anything. To refuse a document, `index` raises a
`ValueError`. The [default ones](https://github.com/addok/addok/blob/main/addok/helpers/index.py) are
good examples.

## How the results are collected

These steps are also called [collectors](searching.md#querying-the-index). They receive the search, and
change it. For example, this one only looks for cities when the search is very short:

```python
from addok.config.default import RESULTS_COLLECTORS_PYPATHS
from addok.helpers import keys


def target_city(helper):
    if len(helper.query) <= 4 and not helper.autocomplete:
        helper.filters.append(keys.filter_key("type", "municipality"))


RESULTS_COLLECTORS_PYPATHS.insert(0, target_city)
```

It comes first, so that all the others only look for cities. A collector that returns `True` stops the
collection: the next ones are not called.

## The results

These steps receive the search and one of its results. For example, this one gives an advantage to the
cities:

```python
from addok.config.default import SEARCH_RESULT_PROCESSORS_PYPATHS


def score_by_type(helper, result):
    score = 0.1 if result.type == 'municipality' else 0
    result.add_score('type', score, ceiling=0.1)


SEARCH_RESULT_PROCESSORS_PYPATHS.append(score_by_type)
```

`ceiling` is the highest score that this step can give: addok uses it to keep the
[final score](scoring.md) between 0 and 1. A step that returns `False` removes the result.

## Checking your step

The [shell](shell.md) shows what your step does:

- `TOKENIZE` gives the words of a text, as they are in the index;
- `EXPLAIN` gives the collectors called by a search, and the scores of its results. To add your own
  messages to it, call `helper.debug('my message')` in your function.
