# French addresses, with the Base Adresse Nationale

The [Base Adresse Nationale](https://adresse.data.gouv.fr) (BAN) is the reference database
of the addresses in France. It is open data, under the Licence Ouverte 2.0, and it is also
published in the format of addok: there is nothing to convert.

This page gives the plugins, the configuration and the data for it. First,
[install addok](install.md).

## Install the plugins

    pip install addok-fr addok-france

- [addok-france](https://github.com/addok/addok-france) knows how an address is written in
  France: ordinals (`bis`, `ter`), postcodes, words that are not part of the address…
- [addok-fr](https://github.com/addok/addok-fr) knows the French language: usual
  abbreviations, and words that sound the same.

They do not depend on the BAN: they are useful for any French addresses.

## Configure addok

Paste this in your [configuration file](config.md#registering-your-custom-config-file):

```
ATTRIBUTION = "Base Adresse Nationale"
LICENCE = "Licence Ouverte 2.0"
EXTRA_FIELDS = [
    {"key": "citycode"},
    {"key": "oldcitycode"},
    {"key": "oldcity"},
    {"key": "district"},
]
FILTERS = ["type", "citycode", "postcode"]
QUERY_PROCESSORS_PYPATHS = [
    "addok.helpers.text.check_query_length",
    "addok_france.extract_address",
    "addok_france.clean_query",
    "addok_france.remove_leading_zeros",
]
SEARCH_RESULT_PROCESSORS_PYPATHS = [
    "addok_france.disambiguate_housenumber",
    "addok.helpers.results.match_housenumber",
    "addok_france.make_labels",
    "addok.helpers.results.score_by_importance",
    "addok.helpers.results.score_by_autocomplete_distance",
    "addok.helpers.results.score_by_ngram_distance",
    "addok.helpers.results.score_by_geo_distance",
]
PROCESSORS_PYPATHS = [
    "addok.helpers.text.tokenize",
    "addok.helpers.text.normalize",
    "addok_france.glue_ordinal",
    "addok_france.fold_ordinal",
    "addok_france.flag_housenumber",
    "addok.helpers.text.synonymize",
    "addok_fr.phonemicize",
]
MIN_SCORE = 0.3
```

The [benchmarks](https://github.com/addok/addok/tree/main/benchmarks) use the same one. The
page of each plugin tells what each of its steps does. These settings also change the
index: if you already imported data, run `addok reset` and import it again.

## For the whole of France

With all of France, Redis needs about 6 GB of memory. **If your server has an SSD or NVMe disk**, we
recommend storing the documents on it, with
[addok-sqlite-store](https://github.com/addok/addok-sqlite-store): Redis then needs about 4 GB.

    pip install addok-sqlite-store

Add this to your configuration file, before the import:

```
DOCUMENT_STORE_PYPATH = "addok_sqlite_store.SQLiteStore"
SQLITE_DB_PATH = "/path/to/addok.db"
```

On a slower disk, keep the documents in Redis: addok reads some of them at each search.

## Download the data

This is for Seine-Saint-Denis, but choose the area you want from the
[download page](https://adresse.data.gouv.fr/data/ban/adresses/latest/addok/):

    wget https://adresse.data.gouv.fr/data/ban/adresses/latest/addok/adresses-addok-93.ndjson.gz
    gunzip adresses-addok-93.ndjson.gz

For the whole of France, take `adresses-addok-france.ndjson.gz`.

**Do not use `addok-france-bundle.zip`**, which is on the same page. It does not hold the addresses
to import, but an index already built for the older versions of addok, from 1.0.0 to 1.3.2.

## Import the data

    addok batch adresses-addok-93.ndjson
    addok ngrams

Then try a search, for example `epinay sur seine`, in the [shell](shell.md) or with the
[API](api.md).

## Upgrade an existing instance

[Upgrading to 1.4](upgrading-1.4.md) tells what changes in addok. Here is what is new for French
addresses.

**Update the plugins with addok.** They understand more ways of writing an address. addok-fr
also writes some words differently in the index, so some searches find less in an old one:
import the data again, even if you only update the plugins.

**Compare your configuration with the one above.** If yours comes from the old tutorial of
addok, it still works, but these are missing:

- `disambiguate_housenumber`, which must come first, tells the housenumber from a number that is
  in the name: "7 iles montfermeil" finds the Avenue des 7 Iles, and no longer its number 7. It
  needs the new version of addok-france.
- `MIN_SCORE = 0.3` removes the weakest results, where the default keeps them from 0.1. A search
  for an address that does not exist more often returns nothing.
- `EXTRA_FIELDS` and `FILTERS` let you search and filter by `citycode`, the INSEE code of the
  municipality.
- `ATTRIBUTION` and `LICENCE` give the source and the licence of the BAN. Without them, the
  answers no longer have these fields.
