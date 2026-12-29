# Plugins

These plugins are developed along with addok, in the same [organization](https://github.com/addok)
on GitHub.

## French addresses

- **[addok-france](https://github.com/addok/addok-france)** knows how an address is written in
  France: it finds the address in the text of the search, and writes the labels of the results.
- **[addok-fr](https://github.com/addok/addok-fr)** knows the French language: usual abbreviations,
  and words that sound the same.

They work together: see the guide for [French addresses](france.md).

## CSV files

**[addok-csv](https://github.com/addok/addok-csv)** adds
[two endpoints](api.md#searchcsv-and-reversecsv) to the API, to geocode a whole file in one request.

## Storage

**[addok-sqlite-store](https://github.com/addok/addok-sqlite-store)** stores the documents in SQLite
instead of Redis, to use less memory.

## Experimental

**[addok-trigrams](https://github.com/addok/addok-trigrams)** indexes groups of three letters instead
of words.

## Installing a plugin

Install its Python package, for example:

    pip install addok-france

Addok loads it at the next start. Most plugins also need a few lines in your
[configuration file](config.md#registering-your-custom-config-file): the page of each one tells
which.

## Your plugin?

See [how to write a plugin](extending.md#writing-a-plugin). If you published one, tell us so that we
list it here: add it to [this page](https://github.com/addok/addok/edit/main/docs/plugins.md), and
open a pull request.
