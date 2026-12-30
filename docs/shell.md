# Addok shell

Addok comes with a built-in shell, to inspect the internals of the index, and to test
queries and the processing of texts. Consider it as a debug tool.

Enter the shell with this command:

    addok shell

## Examples

Here is an example of running a simple search:

```
$ addok shell
> rue des lilas
Rue des Lilas 75019 Paris (pY2y1 | 0.8854609090909091)
Rue des Lilas 77500 Chelles (DkoDx | 0.87906)
Rue des Lilas 35510 Cesson-Sévigné (4xzMg | 0.876370909090909)
Rue des Lilas 35136 Saint-Jacques-de-la-Lande (nyQW | 0.8752045454545454)
Rue des Lilas 35400 Saint-Malo (rDO6 | 0.8715818181818181)
Rue des Lilas 22190 Plérin (vDjM | 0.8705581818181817)
Rue des Lilas 77330 Ozoir-la-Ferrière (31314 | 0.8701363636363636)
Rue des Lilas 22400 Lamballe-Armor (VKRW | 0.8695254545454545)
Rue des Lilas 35410 Châteaugiron (8263L | 0.8692618181818181)
Rue des Lilas 22440 Ploufragan (WmvQ | 0.8690763636363636)
8.3 ms — 1 run(s) — 10 results
--------------------------------------------------------------------------------
```

Same search, but in EXPLAIN mode:

```
> EXPLAIN rue des lilas
[1.345] Taken tokens: [<Token lilas>]
[1.349] Common tokens: [<Token des>, <Token rue>]
[1.350] Housenumbers token: []
[1.352] Not found tokens: []
[1.353] Filters: []
[1.356] ** HOUSENUMBER_TYPE_BUT_NO_HOUSENUMBER_ABORT **
[1.358] ** ONLY_COMMONS_BUT_GEOHASH_TRY_AUTOCOMPLETE_COLLECTOR **
[1.358] ** NO_TOKENS_BUT_HOUSENUMBERS_AND_GEOHASH **
[1.360] ** NO_AVAILABLE_TOKENS_ABORT **
[1.361] ** ONLY_COMMONS **
[1.363] ** NO_MEANINGFUL_BUT_COMMON_TRY_AUTOCOMPLETE_COLLECTOR **
[1.364] ** ONLY_COMMONS_TRY_AUTOCOMPLETE_COLLECTOR **
[1.367] ** MISSPELLED_AMONG_COMMONS_COLLECTOR **
[1.368] ** BUCKET_WITH_MEANINGFUL **
[1.378] New bucket with keys ['w|lilas', 'w|des'] and limit 0
[1.870] 100 ids in bucket so far
[1.874] ** REDUCE_WITH_OTHER_COMMONS **
[1.878] Now considering also common token rue
[1.880] New bucket with keys ['w|lilas', 'w|des', 'w|rue'] and limit 0
[2.302] 92 ids in bucket so far
[2.305] ** ENSURE_GEOHASH_RESULTS_ARE_INCLUDED_IF_CENTER_IS_GIVEN **
[2.308] ** AUTOCOMPLETE_MEANINGFUL_COLLECTOR **
[2.311] Autocompleting lilas
[2.492] No candidates. Aborting.
[2.495] ** FUZZY_COLLECTOR **
[2.499] ** EXTEND_RESULTS_EXTRAPOLING_RELATIONS **
[2.499] ** EXTEND_RESULTS_REDUCING_TOKENS **
[2.502] Computing results
[2.520] Done getting results data
[5.795] Done computing results
Rue des Lilas 75019 Paris (pY2y1 | importance: 0.074/0.1, str_distance: 0.9/1.0)
Rue des Lilas 77500 Chelles (DkoDx | importance: 0.067/0.1, str_distance: 0.9/1.0)
Rue des Lilas 35510 Cesson-Sévigné (4xzMg | importance: 0.064/0.1, str_distance: 0.9/1.0)
Rue des Lilas 35136 Saint-Jacques-de-la-Lande (nyQW | importance: 0.0627/0.1, str_distance: 0.9/1.0)
Rue des Lilas 35400 Saint-Malo (rDO6 | importance: 0.0587/0.1, str_distance: 0.9/1.0)
Rue des Lilas 22190 Plérin (vDjM | importance: 0.0576/0.1, str_distance: 0.9/1.0)
Rue des Lilas 77330 Ozoir-la-Ferrière (31314 | importance: 0.0572/0.1, str_distance: 0.9/1.0)
Rue des Lilas 22400 Lamballe-Armor (VKRW | importance: 0.0565/0.1, str_distance: 0.9/1.0)
Rue des Lilas 35410 Châteaugiron (8263L | importance: 0.0562/0.1, str_distance: 0.9/1.0)
Rue des Lilas 22440 Ploufragan (WmvQ | importance: 0.056/0.1, str_distance: 0.9/1.0)
5.9 ms — 1 run(s) — 10 results
--------------------------------------------------------------------------------
```

## Commands

Here are the available commands:

### AUTOCOMPLETE
Shows autocomplete results for a given token.

    AUTOCOMPLETE lil

### BESTSCORE
Return the documents linked to a word, with the highest scores first.

    BESTSCORE lilas

### BENCH
Run a search multiple times to benchmark it (default 100 runs):

    BENCH rue des lilas
    BENCH 50 rue des lilas

Supports all search options.

### BUCKET
Issue a search and return all the collected bucket, not only up to limit elements:

    BUCKET rue des Lilas

Supports all search options.

### DBINFO
Print some useful information about the Redis databases.

### DBKEY
Print the raw content of a Redis key.

    DBKEY g|u09tyzfe

### DISTANCE
Print the distance score between two strings. Use | as separator.

    DISTANCE rue des lilas|porte des lilas

### EXPLAIN
Issue a search with debug info:

    EXPLAIN rue des Lilas

Supports all search options.

### FREQUENCY
Return the frequency of a word in the index.

    FREQUENCY lilas

### FUZZY
Compute the fuzzy extensions of a word.

    FUZZY lilas

### FUZZYINDEX
Compute the fuzzy extensions of a word that exist in the index.

    FUZZYINDEX lilas

### GEODISTANCE
Compute the distance from a result to a point.

    GEODISTANCE 772210180J 48.1234 2.9876

### GEOHASH
Compute a geohash from latitude and longitude.

    GEOHASH 48.1234 2.9876

### GEOHASHMEMBERS
Return members of a geohash and its neighbors. Use "NEIGHBORS 0"
to only target geohash.

    GEOHASHMEMBERS u09vej04 [NEIGHBORS 0]

### GEOHASHTOGEOJSON
Build the GeoJSON of the geohash given as parameter.

    GEOHASHTOGEOJSON u09vej04

### GET
Get a document from the index by its id.

    GET 772210180J

### HELP
Display the list of available commands.

### INDEX
Get index details for a document by its id.

    INDEX 772210180J

### INTERSECT
Do a raw intersect between tokens (default limit 100).

    INTERSECT rue des lilas [LIMIT 100]

### PAIR
See all the tokens associated with a given token.

    PAIR lilas

### REVERSE
Do a reverse search. Args: lat lon.

    REVERSE 48.1234 2.9876

Supports LIMIT and filters with multiple values (see SEARCH for filter syntax):

    REVERSE 48.1234 2.9876 LIMIT 5 TYPE street

### SEARCH
Issue a search (default command, can be omitted; arguments between `[]` are
optional):

    SEARCH rue des Lilas [CENTER lat lon] [LIMIT 10] [AUTOCOMPLETE 0]

Also, every registered filter is available, for example:

    rue des lilas CITY hautmont

Filters support multiple values using either repetition or pipe separator:

    rue des lilas TYPE street TYPE city
    rue des lilas TYPE street|city

### TOKENIZE
Inspect how a string is tokenized before being indexed.

    TOKENIZE Rue des Lilas
