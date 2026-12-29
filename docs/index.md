# Welcome to Addok documentation

**Addok is an open source geocoder**: it finds places from a text, and the nearest ones from a
position. It is **made for addresses**, and it also searches for anything else that has a name and
coordinates, such as points of interest or kilometer markers.

## Overview

- **Your own data**: import it from the command line. Addok indexes it in Redis.
- **HTTP API**: a minimal one, which returns GeoJSON.
- **Reverse geocoding**: from coordinates to the nearest places.
- **Batch geocoding**: whole CSV files, with a [plugin](plugins.md).
- **Debug shell**: inspect the index, and see how a search works.
- **Configurable** in many details, and **extendable** by plugins.

## Where to start

- **Getting started**: [install addok](install.md), and make a first search.
- **Using addok** from an application: the [HTTP API](api.md), and some
  [examples](examples.md).
- **Running an instance**: [import your data](import.md), [configure addok](config.md),
  [tune Redis](redis.md), add [plugins](plugins.md), and inspect the index with the
  [shell](shell.md).
- **Understanding** [how it works](how-it-works.md): how addok indexes, searches and ranks.
- **Extending addok** with a [search step](adding-a-search-step.md), a
  [plugin](writing-a-plugin.md) or a [document store](writing-a-document-store.md).

## Addok and French addresses

Addok was first written in France, and it grew with French addresses. It is not tied to them:
what is specific to France, or to the French language, is in plugins.

To use it with the Base Adresse Nationale, the reference database of the addresses in France,
follow [its guide](france.md).

## Getting help

- **Ask a question** on the [forum](https://forum.geocommuns.fr/c/adresses/addok-le-geocodeur/17), in
  French or in English.
- **Report a problem** in the [issues](https://github.com/addok/addok/issues) on GitHub.

## Show me the code

The code is published via [GitHub](https://github.com/addok/addok/).

## Licence

Addok is released under the MIT Licence.
