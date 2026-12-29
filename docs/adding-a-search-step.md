# Adding a search step

A search is a list of steps, called [collectors](searching.md#querying-the-index). You can add your
own: it is a Python function, that you can write directly in your
[configuration file](config.md#registering-your-custom-config-file).

For example, this one only looks for cities when the search is very short:

```python
from addok.config.default import RESULTS_COLLECTORS_PYPATHS
from addok.helpers import keys


def target_city(helper):
    if len(helper.query) <= 4 and not helper.autocomplete:
        helper.filters.append(keys.filter_key("type", "municipality"))


RESULTS_COLLECTORS_PYPATHS.insert(0, target_city)
```

The order matters: here, the step comes first, so that all the others only look for cities.
