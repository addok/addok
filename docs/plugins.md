# Plugins

## Installing a plugin

Each plugin may have its own installation process, but usually it takes two steps:

- install a python package, for example: `pip install addok-france`
- adapt your local configuration to the plugin needs

Check each plugin home page to have specific documentation.


## Known plugins

- [addok-france](https://github.com/addok/addok-france): add specificities of France addresses to
  addok (for example address parsing, address labelling for score computing, etc.)
- [addok-fr](https://github.com/addok/addok-fr): French dedicated plugin, for example for phonemisation
  (better typo tolerance).
- [addok-csv](https://github.com/addok/addok-csv): add a CSV endpoint to your Addok server (for batch
  geocoding of CSV files)
- [addok-psql](https://github.com/addok/addok-psql): import from PostgreSQL database into Addok.
- [addok-trigrams](https://github.com/addok/addok-trigrams): alternative index algorithm based on trigrams.
- [addok-sqlite-store](https://github.com/addok/addok-sqlite-store): store documents into SQLite.
