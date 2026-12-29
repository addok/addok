# Adding a search step

Example of a custom collector:

```python
from addok.helpers import keys


def target_city(helper):
    # Dumb way of targeting only cities when the search string is very small.
    if len(helper.query) <= 4 and not helper.autocomplete:
        helper.filters.append(keys.filter_key("type", "municipality"))


RESULTS_COLLECTORS_PYPATHS = [
    "addok.autocomplete.only_commons_but_geohash_try_autocomplete_collector",
    ...,
    target_city,
    ...
]
```
