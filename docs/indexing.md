# How addok indexes

## Preparing

Before indexing, for each document, Addok iterates over the `BATCH_PROCESSORS`, which are by
default:

```python
BATCH_PROCESSORS_PYPATHS = [
    "addok.batch.to_json",
    # Apply the string preprocessor to the housenumbers values, so they can be
    # searched like any other string.
    "addok.helpers.index.prepare_housenumbers",
    # Asks to the documents store to actually store this given document.
    "addok.ds.store_documents",
    # Actually indexes the document.
    "addok.helpers.index.index_documents",
]
```

Those processors prepare the data before it is indexed. You can for example add one that
computes the importance of a document from another field (e.g. the population), or that
converts another JSON structure to the one that Addok expects.

## Indexing

The indexing process is controlled by the configuration key `INDEXERS`, which
looks like:

```python
INDEXERS_PYPATHS = [
    "addok.helpers.index.HousenumbersIndexer",
    "addok.helpers.index.FieldsIndexer",
    # Pairs indexer must be after `FieldsIndexer`.
    "addok.pairs.PairsIndexer",
    # Edge ngram indexer must be after `FieldsIndexer`.
    "addok.autocomplete.EdgeNgramIndexer",
    "addok.helpers.index.FiltersIndexer",
    "addok.helpers.index.GeohashIndexer",
]
```

What does "indexing" mean in detail? It creates keys and values in the Redis
database.

The main indexer is the `FieldsIndexer`. It breaks down each field into tokens
(small pieces of text, see "String processing" below) and create sorted sets in Redis.
Basically, each token will become a sorted set key, where the value will be the
document id, with a computed weight score (see "Computing weight" below).

For example, indexing the [example document](import.md#example) will create an index
structure like this (not exhaustive, and with dummy scores in parentheses):

w\|rue | w\|des | w\|lilas | w\|aucaleuc
----- | ------ | ------- | -------
22003_0120 (1.008)   | 22003_0120 (1.008)  | 22003_0120 (1.008) | 22003_0120 (1.032)

Now if we also index a document `Rue des Lauriers` in the same city, the index
will look like this:

w\|rue | w\|des | w\|lilas | w\|aucaleuc | w\|lauriers
----- | ------ | ------- | -------| -------
22003_0120 (1.008)   | 22003_0120 (1.008)  | 22003_0120 (1.008) | 22003_0120 (1.032) |
22003_0100 (1.008)   | 22003_0100 (1.008)  |  | 22003_0100 (1.032) | 22003_0100 (1.032)

The `HousenumbersIndexer` and `GeohashIndexer` will create geohash index
entries, in order to perform geolocation bias and reverse search.

The `FiltersIndexer` will create sets with the values of the `FILTERS` configuration
key. Example with the previous documents:

| f\|citycode\|22003
| --------
| 22003_0120
| 22003_0100

The `PairsIndexer` and the `EdgeNgramIndexer` will not create the same index
structure: values will not be document ids. The `PairsIndexer` will index all
tokens that have been seen with a given token. Still with the same example, it
will look like this:

p\|rue   | p\|des   | p\|lilas | p\|aucaleuc | p\|lauriers
-----    | ------   | -------  | -------     | -------
des      | rue      | rue      | rue         | rue      |
lilas    | lilas    | des      | des         | des      |
lauriers | lauriers | aucaleuc | lilas       | aucaleuc |
aucaleuc | aucaleuc |          | lauriers    |          |

This index will be used to target relevant tokens when trying to compute autocomplete
and fuzzy.

The `EdgeNgramIndexer` will list all the tokens that start with a given text. For
example:

n\|lil | n\|lau   | n\|laur  | n\|lauri |
-----  | ----     | ----     | ----     |
lilas  | lauriers | lauriers | lauriers |


## Computing weight

When indexing, each document is associated to all the tokens (words) it contains.
This relation is weighted. For example, in France, streets are often called
`rue de Something`, but there is also a city called `Rue`. So if someone types
`rue` without any other info (no location bias, no filter…), we want to find
the city, and the thousands of streets are not relevant in this case.

This is why addok uses `sorted set` and not simple `set`.

This "boost" value is computed this way:

- a given field (as in `FIELDS`) can have a boost (which can also be a callable
  that takes the document as argument); so one may boost differently the `name`
  field (higher) than the `state` (lower), for example. Also, using a callable
  may allow to boost some field (e.g. `citycode`) only for some document types
  (e.g. `city`)
- a given document can have an importance (which is usually a property given
  in the dataset); this importance may for example be related to the size of the
  city, so `rue des Lilas` (without any other context) will first return the street
  of a big city instead of the one of a random small town
- those two first scores are added, then divided by the number of tokens in the
  indexed field. So for example `lilas` will return the city `les lilas`
  before a street called `rue des lilas bleus`


## String processing

In Addok, the value of each field is split into small tokens, that are roughly cleaned
words. The core of Addok does a part of this work, but most of it is done in plugins, as it
often depends on the language (for French, `addok-fr`).

This part is controlled by the `PROCESSORS`, which are by default:

```python
PROCESSORS_PYPATHS = [
    "addok.helpers.text.tokenize",
    "addok.helpers.text.normalize",
    "addok.helpers.text.flag_housenumber",
    "addok.helpers.text.synonymize",
]
```

The `tokenize` function will actually split the value in, say, actual instances
of `addok.helpers.text.Token`, which is roughly an extension of the python `str`,
with custom behaviour and properties (like the `position` in the initial string,
the original string value (before any cleaning), or many helpers to compute the
frequency in the index…).

The `normalize` helper will remove any diacritics and put all the tokens in lower case.

The `flag_housenumber` is a very minimal way of marking a token as a housenumber.
It is supposed to be replaced by rules that are specific to a country (as the `addok-france`
plugin does for example).

The `synonymize` will replace tokens by others, using mapping files set in the
configuration. They usually are specific to a language and to your data.
