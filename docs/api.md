# API

Addok exposes an very minimal WSGI interface, you can run it with gunicorn
for example:

    gunicorn addok.http.wsgi

For debug, you can run the simple Werkzeug server:

    addok serve

## Endpoints

### /search/

Issue a full text search.

#### Parameters

- **q** *(required)*: string to be searched
- **limit**: limit the number of results (default: 5)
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
Here is an example:

```
{
    "attribution": "My data",
    "licence": "My licence",
    "query": "8 bd du port",
    "type": "FeatureCollection",
    "features": [
        {
            "properties":
            {
                "context": "80, Somme, Picardie",
                "housenumber": "8",
                "label": "8 Boulevard du Port 80000 Amiens",
                "postcode": "80000",
                "id": "800216590L",
                "score": 0.3351181818181818,
                "name": "8 Boulevard du Port",
                "city": "Amiens",
                "type": "housenumber"
            },
            "geometry":
            {
                "type": "Point",
                "coordinates": [2.29009, 49.897446]
            },
            "type": "Feature"
        },
        {
            "properties":
            {
                "context": "34, H\u00e9rault, Languedoc-Roussillon",
                "housenumber": "8",
                "label": "8 Boulevard du Port 34140 M\u00e8ze",
                "postcode": "34140",
                "id": "341570770U",
                "score": 0.3287575757575757,
                "name": "8 Boulevard du Port",
                "city": "M\u00e8ze",
                "type": "housenumber"
            },
            "geometry":
            {
                "type": "Point",
                "coordinates": [3.605875, 43.425232]
            },
            "type": "Feature"
        }
    ]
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

### /health

Tells whether searches can work, to monitor an instance. It answers 200, or 503 with the
reason: Redis is unavailable or still loading its data, the index is empty, or the documents
cannot be found.
