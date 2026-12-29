# Batch importing data in Addok

Even once loaded, data should not be considered as your reference but versatile, each reindexation requires initial source files to be loaded again.

## Import format

By default, Addok expect a [line delimited JSON stream](http://en.wikipedia.org/wiki/JSON_Streaming)
as input file. This means *one JSON object per line*.


#### Keys
The expected keys are the ones declared in the `FIELDS` attribute of your
[configuration](config.md), plus some special cases:

- **type** is expected even if not declared as index field
- **importance** is expected; must be a `float` between 0 and 1
- **_id** is optional and for internal use only, if not present a [hashid](http://hashids.org/)
  will be generated; note that shorter keys lead to smaller memory consumption on the Redis side
- **lat** and **lon** are expected
- **housenumbers** has a special format: `{number: {lat: yyy, lon: xxx}}` (optionally you can
  add any custom attribute)

Each value can be either a unique value or a list of values. In the latter case,
the first value will be considered as the active one (for example to display the label),
the optional other ones are considered as aliases.
They will be indexed and searchable though.

The `FIELDS` are the fields that Addok will indexe, and that will be searchable. A document
can contain many other fields, which will be returned in the final response.

Addok wants at least a `name` field, which can either be named `name`, or have
another name and have the `type="name"` attribute, or be declared through the
`NAME_FIELD` configuration key.

If you want to control the internal document ids (usefull for reindexing, for example),
you need to either declare an `ID_FIELD`, or to have a field `_id` in the document,
or a field with the `type="id"` attribute.

See [configuration](config.md#fields-list-of-dicts) for more about this setting.

Also, see `BATCH_FILE_LOADER_PYPATH` to load other formats of files.

#### Example

One line, reformated, looks like this:

```json
{
    "id": "22003_0120",
    "name": "Rue des Lilas",
    "postcode": "22100",
    "citycode": [
        "22003"
    ],
    "oldcitycode": null,
    "lon": -2.126067,
    "lat": 48.457051,
    "x": 321263.77,
    "y": 6829717.72,
    "city": [
        "Aucaleuc"
    ],
    "oldcity": null,
    "context": "22, Côtes-d'Armor, Bretagne",
    "type": "street",
    "importance": 0.3562,
    "housenumbers": {
        "1": {
            "id": "22003_0120_00001",
            "x": 321239.59,
            "y": 6829718.52,
            "lon": -2.126394,
            "lat": 48.457044
        },
        "2": {
            "id": "22003_0120_00002",
            "x": 321242.31,
            "y": 6829714.77,
            "lon": -2.126354,
            "lat": 48.457012
        },
        "4": {
            "id": "22003_0120_00004",
            "x": 321309.47,
            "y": 6829719.77,
            "lon": -2.125452,
            "lat": 48.457096
        }
    }
}
```

#### Update and delete

If you want to manage diffs, you can add an `_action` key with one of the
following values:

- `update`: will first deindex document
- `delete`: will deindex document; only key `id` is required then

**Warning:** while an import runs on an index in service, searches with several
values for a filter (`type=housenumber street`) or with several filters
(`type=street&postcode=75001`) may not reflect the documents added or changed
by the import until it ends.

#### Tuning Redis

Make sure to check the [Redis tuning tips](redis.md).


#### Command line
To run the actual import:

    addok batch path/to/file.sjson

Then you need to index ngrams:

    addok ngrams


### Example with BANO

1. Download [BANO data](http://bano.openstreetmap.fr/data/full.sjson.gz) and
   uncompress it

2. Run batch command:

        addok batch path/to/full.sjson

3. Index edge ngrams:

        addok ngrams

If you only want a subset of the data (the whole BANO dataset requires 20GB of RAM),
you can extract it from full file with a command like:

    sed -n 's/"Île-de-France"/&/p' path/to/full.sjson > idf.sjson


## Import from PostgreSQL


See [addok-psql](https://github.com/addok/addok-psql) plugin.


## Read from stdin

`import` command can read from stdin, for example:

    $ addok batch < ~/Data/geo/ban/communes-context.json

Or:

    $ less ~/Data/geo/ban/communes-context.json | addok batch

## More options

Run `addok --help` to see the available options.
