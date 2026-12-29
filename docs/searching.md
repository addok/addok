# How addok searches

## Cleaning the input

Before trying to search in the index, Addok will clean the human input. While
the document values during the import phase is supposed to be clean (eg. no useless
words), this may not be the case when dealing with a value coming from humans.

This part is controlled by the `QUERY_PROCESSORS`. Here again, the core
Addok does very little, and let the plugin implement country and business specific
rules.

By default, it only refuses the queries that are too long:

```python
QUERY_PROCESSORS_PYPATHS = [
    "addok.helpers.text.check_query_length",
]
```

## Preparing tokens

As first step, Addok we'll qualify each token, in order to separate them in:
- housenumber tokens
- common tokens (means very common in the index)
- not found tokens (so not in the index)
- other tokens, which are called "meaningfull tokens" in the code, and are
  considered the most relevant one to identify the search.

This first step is controlled by the configuration key `SEARCH_PREPROCESSORS`.


## Querying the index

Here is the core part of the "search".

Keep in mind that what we call "search" here (a.k.a. geocoding) consist in trying
to guess a structured document from an unstructured. The key word here is "guess".

This part is controlled by the `RESULTS_COLLECTORS`.

Here is what it looks like:

```python
RESULTS_COLLECTORS_PYPATHS = [
    "addok.helpers.collectors.housenumber_type_but_no_housenumber_abort",
    "addok.autocomplete.only_commons_but_geohash_try_autocomplete_collector",
    "addok.helpers.collectors.no_tokens_but_housenumbers_and_geohash",
    "addok.helpers.collectors.no_available_tokens_abort",
    "addok.helpers.collectors.only_commons",
    "addok.autocomplete.no_meaningful_but_common_try_autocomplete_collector",
    "addok.autocomplete.only_commons_try_autocomplete_collector",
    "addok.fuzzy.misspelled_among_commons_collector",
    "addok.helpers.collectors.bucket_with_meaningful",
    "addok.helpers.collectors.reduce_with_other_commons",
    "addok.helpers.collectors.ensure_geohash_results_are_included_if_center_is_given",  # noqa
    "addok.autocomplete.autocomplete_meaningful_collector",
    "addok.fuzzy.fuzzy_collector",
    "addok.helpers.collectors.extend_results_extrapoling_relations",
    "addok.helpers.collectors.extend_results_reducing_tokens",
]
```

The key concept to have in mind is that Addok will select some tokens and try to
make sorted set intersections in Redis. Remember that each sorted set has a token
(a word) as key, and document ids as values. So we basically ask Redis: do you
have some documents ids that are in all those sorted set, in other words: do you
know documents ids that have all those words.

All the results collection is just about trying and trying again with some
tokens, adding tokens or removing tokens, to adjust the collect results.

Addok calls the results collection a "bucket". It will try to fill in this bucket
until it has enough results.

```mermaid
flowchart LR
  collector["<b>Next collector</b><br>looks for some tokens"] --> bucket[("<b>Bucket</b>")] --> enough{"Good enough,<br>or last one?"}
  enough -- no --> collector
  enough -- yes --> rank["<b>Rank</b>"]
```

Meanwhile it collect those results, it will compute a score (see
[how addok ranks the results](scoring.md)), in order to continue or not to collect, according to the "quality" of those
results. The "quality" result is internally called the "cream" (like in a bucket
of fresh milk).

So let's take a very minimal example, still based on the same documents as
[in the index](indexing.md#indexing). Our index looks like this:

w\|rue | w\|des | w\|lilas | w\|aucaleuc | w\|lauriers
----- | ------ | ------- | -------| -------
22003_0120 (1.008)   | 22003_0120 (1.008)  | 22003_0120 (1.008) | 22003_0120 (1.032) |
22003_0100 (1.008)   | 22003_0100 (1.008)  |  | 22003_0100 (1.032) | 22003_0100 (1.008)

We certainly have others "rue des Lilas" in other cities.

Let's imagine someone searches "rue des lilas Aucaleuc". Addok will first qualify
the tokens, more or less like this:
- housenumber tokens: none
- common tokens: `rue`, `des` (those are very common in the index, which means that
  their sorted set have a lot of values)
- not found token: none
- meaningfull tokens: `lilas`, `aucaleuc`

Then Addok will ask Redis an intersect between those two sorted sets: `w|lilas` and
`w|aucaleuc`. It will find one document id.

```mermaid
flowchart TD
  query["rue des lilas aucaleuc"] --> lilas["<b>lilas</b><br>Rue des Lilas, Aucaleuc<br>Rue des Lilas, elsewhere"]
  query --> aucaleuc["<b>aucaleuc</b><br>Rue des Lilas, Aucaleuc<br>Rue des Lauriers, Aucaleuc"]
  query --> common["<b>rue, des</b><br>common tokens,<br>only used if needed"]
  lilas --> both["<b>In both</b><br>Rue des Lilas, Aucaleuc"]
  aucaleuc --> both
```

At this stage, the bucket contains one result (we know it's the "good" result,
but Addok does not).

As there are few results, Addok computes [their score](scoring.md) to extract
the "cream" from the bucket. The search is compared to the name of the document followed by
its postcode and its city: "Rue des Lilas 22100 Aucaleuc" is not close enough to "rue des
lilas Aucaleuc" for Addok to stop here. So it goes on: it looks for tokens that start with
the last one if autocomplete is active, then for typos, and so on. In the end, it returns
the only result it has.

If someone searches "rue des lilas 22100 Aucaleuc", the same result is "cream": without
autocomplete, Addok returns it and stops here.

This is a very simple version of the bucket heuristic. Basically, each collector
from the `RESULTS_COLLECTORS` will:
- try to determine weither it whould act or not according to the bucket state:
    - is it empty ?
    - does it have few results (less than the `limit` of the request) ?
    - does it overflow (`config.BUCKET_MAX` results) ?
    - does it have cream (at most `config.BUCKET_MIN` results, and one of them with a
      string score of at least `config.MATCH_THRESHOLD`) ?
- compute a set of keys to do an intersect in Redis
- add the results in the bucket
- let the next collector act

Each collector has its own heuristic. Here they are, in the order they run:

- `addok.helpers.collectors.housenumber_type_but_no_housenumber_abort`: only housenumbers are
  wanted (`type=housenumber`), and there is none in the search, so nothing can match
- `addok.autocomplete.only_commons_but_geohash_try_autocomplete_collector`: there
  are only common tokens (so high cost of intersect), but there is a location bias
  in the request, so let's complete the last token with the documents around the
  center
- `addok.helpers.collectors.no_tokens_but_housenumbers_and_geohash` : very specific
  case for searches with only a housenumber, like `8`, and a location bias. Without
  autocomplete, the text score of those documents is too low for them to be returned
- `addok.helpers.collectors.no_available_tokens_abort`: no usable token
- `addok.helpers.collectors.only_commons`: this is one of the main collectors,
  that deals with case where we have only common tokens. If there is a location bias in
  the request, it also looks for the documents around the center, and no other
  collector runs when enough of them match the query
- `addok.autocomplete.no_meaningful_but_common_try_autocomplete_collector`: there is no
  meaningful token, so let's complete the last token, even when autocomplete is off
- `addok.autocomplete.only_commons_try_autocomplete_collector`: there are only common tokens,
  so let's also complete the last one with tokens that are not common. No other collector runs
  when the bucket has results
- `addok.fuzzy.misspelled_among_commons_collector`: some tokens are not in the index
  and all the others are common, like `rue de tinseua`. Let's try to correct the
  unknown ones, before the common ones fill the bucket with unrelated documents
- `addok.helpers.collectors.bucket_with_meaningful`: the main one, that looks for the documents
  that have all the meaningful tokens. If there is only one, and no filter, it adds the rarest
  of the common tokens
- `addok.helpers.collectors.reduce_with_other_commons`: the bucket overflows, so let's also ask
  for the common tokens, one more at a time, from the rarest
- `addok.helpers.collectors.ensure_geohash_results_are_included_if_center_is_given`:
  there are more documents than addok can score, and a location bias in the request,
  so let's look for the ones around the center. Geohash sets are read from the
  finest to the widest (`config.GEOHASH_COARSE_PRECISIONS`), until there are
  `config.BUCKET_MIN` documents (or the `limit` of the request, if higher) whose
  name matches the query. They come in addition to the others
- `addok.autocomplete.autocomplete_meaningful_collector`: complete the last token,
  also around the center if there is a location bias in the request
- `addok.fuzzy.fuzzy_collector`: we'll try to extend tokens with fuzzy matching
  to find more results in case the bucket has few results, and no cream
- `addok.helpers.collectors.extend_results_extrapoling_relations`: that one tries
  to be smart finding the tokens that are more often seen together, so to do
  intersect with more chance of finding something
- `addok.helpers.collectors.extend_results_reducing_tokens`: that one is a bit
  of a broom wagon: we have few results and no cream until then, let's try with fewer
  tokens

### Words in many documents

- For **common tokens** (e.g., "rue", "de") with millions of occurrences, Redis intersection can be slow
- When all the tokens are above `INTERSECT_LIMIT` (default: 100,000), Addok only reads the most important documents of the rarest token, and the names that are long enough to hold all the tokens. It uses the intersection when this does not find enough documents
- As soon as one token is below this limit, or one **filter** is smaller than all the tokens → use Redis intersection
- A **filter** above this limit is never searched alone, when no document has the other tokens

## Order of the words

Is the position relevant within the input? For instance: "33 bd Bordeaux Troyes" vs. "bd de Troyes 33 Bordeaux"

Quick answer: No. Not all countries use the same order for addresses.
Even in one country we can have some subtilities as stated by
the example above.

## Filters

Filters are also indexed as `set` in Redis, and are used in the intersect when
collecting result.

Filters are fields that have been listed in the `FILTERS` configuration key.

Unlike indexed fields, the filters are not processed at all, and only perfect
match are considered.
