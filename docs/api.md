# API

Addok is a WSGI application, that you can run with gunicorn for example:

    gunicorn addok.http.wsgi

To try it on your machine, there is also a simple server, which handles one request at a time:

    addok serve

## Endpoints

### /search/

Issue a full text search.

#### Parameters

- **q** *(required)*: string to be searched
- **limit**: number of results to return, from 1 to 100 (default: 5)
- **autocomplete**: activate or deactivate the autocompletion (default: 1)
- **lat**/**lon**: define a center for giving priority to results close to this
  center (**lng** is also accepted instead of **lon**)
- every filter that has been declared in the [config](config.md) is available as
  parameters

##### Multi-value filters

Filters support multiple values with OR logic.

**Multiple parameters:**

```
/search/?q=Paris&type=street&type=city
```

Returns results where type is "street" OR "city".

**Separator in value:**

```
/search/?q=Paris&type=street+city
```

By default, values are split on spaces (`+` is decoded as space in URLs).

**Combining filters with AND logic:**

```
/search/?q=Paris&type=street+city&postcode=75001
```

Returns: `(type=street OR type=city) AND postcode=75001`

For advanced configuration (custom separators, Python API usage, etc.), see [FILTERS_MULTI_VALUE_SEPARATOR](config.md#filters_multi_value_separator-str) in the configuration documentation.

#### Response format

The response is a [GeoJSON](https://geojson.org) feature collection. It has `attribution`
and `licence` when they are set in the [configuration](config.md).
Here is an example, with the two streets of the [installation](install.md#check-that-it-works):

```
{
    "type": "FeatureCollection",
    "features": [
        {
            "type": "Feature",
            "geometry": {
                "type": "Point",
                "coordinates": [-2.126278, 48.456952]
            },
            "properties": {
                "label": "2 Rue des Lilas 22100 Aucaleuc",
                "score": 0.8490909090909091,
                "housenumber": "2",
                "id": "22003_0120",
                "type": "housenumber",
                "name": "2 Rue des Lilas",
                "postcode": "22100",
                "city": "Aucaleuc",
                "importance": 0.34,
                "street": "Rue des Lilas"
            }
        }
    ],
    "attribution": "My data",
    "licence": "My licence",
    "query": "2 rue des lilas",
    "limit": 5
}
```

### /reverse/

Issue a reverse geocoding.

Parameters:

- **lat**/**lon** *(required)*: center to reverse geocode (**lng** is also
  accepted instead of **lon**)
- **limit**: number of results to return, from 1 to 100 (default: 1)
- **max_distance**: distance in meters beyond which nothing is returned (default:
  [REVERSE_MAX_DISTANCE](config.md))
- every filter that has been declared in the [config](config.md) is available as
  parameters

Results are the nearest points: several housenumbers of the same street can be
returned. There are fewer than `limit` only when no more are within
`max_distance`.

Multi-value filters (with OR logic) are supported the same way as in `/search/`.
See [Multi-value filters](#multi-value-filters) above for details.

Same response format as the `/search/` endpoint.

### /search/csv/ and /reverse/csv/

The [addok-csv](https://github.com/addok/addok-csv) plugin adds these two endpoints, to geocode a
CSV file in one request. They return the same file, with the results in new columns.

To search for the address of each row, give the columns that hold it:

    curl -F data=@addresses.csv -F columns=street -F columns=city http://localhost:7878/search/csv/

To find the address of the coordinates of each row, the file needs the columns `lat` and `lon`:

    curl -F data=@points.csv http://localhost:7878/reverse/csv/

It suits files up to about 10,000 rows. The page of the plugin gives all the parameters, and there
is a complete [example](examples.md#geocoding-a-whole-file).

### /health

Tells whether searches can work, to monitor an instance. It answers 200, or 503 with the
reason: Redis is unavailable or still loading its data, the index is empty, or the documents
cannot be found.

## Errors

An error has a JSON body that tells the reason, sometimes with more details:

```
{
    "title": "Invalid parameter",
    "description": "The \"limit\" parameter is invalid. out of range (1..100)"
}
```

| Status | Reason |
|---|---|
| 400 | A parameter is missing, or its value is not accepted. |
| 413 | The search is longer than [QUERY_MAX_LENGTH](config.md#query_max_length-int), 200 characters by default. |
| 500 | Addok could not search, for example because Redis is unavailable: see [/health](#health). |

These are not errors, and answer 200:

- a search that finds nothing: the list of `features` is empty;
- a parameter that addok does not know, such as a filter that is not in
  [FILTERS](config.md#filters-list): it is ignored.
