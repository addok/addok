# Examples

These examples call a local instance, started with `addok serve`, which holds the two streets of the
[installation](install.md#check-that-it-works). Feel free to add your own with a pull-request!

## Python

```python
import requests

response = requests.get('http://localhost:7878/search/', params={'q': 'rue des lilas'})

for feature in response.json()['features']:
    print(feature['properties']['label'])

# Rue des Lilas 22100 Aucaleuc
```

## JavaScript

In an ES module, in a browser or with Node.js:

```javascript
const params = new URLSearchParams({q: 'rue des lilas'})
const response = await fetch(`http://localhost:7878/search/?${params}`)
const {features} = await response.json()

for (const feature of features) {
  console.log(feature.properties.label)
}

// Rue des Lilas 22100 Aucaleuc
```

## Geocoding a whole file

This one needs the plugin [addok-csv](https://github.com/addok/addok-csv). Take this file,
`addresses.csv`:

```
street,city
2 rue des lilas,Aucaleuc
1 rue des lauriers,Aucaleuc
```

Give the columns that hold the address, and the name of the file to write:

    curl -F data=@addresses.csv -F columns=street -F columns=city -o result.csv http://localhost:7878/search/csv/

`result.csv` has the same rows, with more columns, such as `latitude`, `longitude` and
`result_label`.
