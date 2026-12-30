# Installing Addok

## Requirements

- **Python** 3.10 to 3.15, to run addok.
- **Redis** 7.2 or later, where addok stores its index and, by default, your documents.

## Install using a virtualenv

These commands are **an example, for Ubuntu 26.04**. They may not work as they are on another
system (Debian, Arch, macOS, Windows…), or on an older Ubuntu: 24.04, for instance, comes with
Redis 7.0.

1. Install Python, Redis, and the compiler that one of the dependencies of addok needs:

        sudo apt-get install redis-server python3 python3-dev python3-pip python3-venv g++

1. Create a virtual environment:

        python3 -m venv addok

1. Activate the virtual environment:

        source addok/bin/activate

1. Install addok:

        pip install addok

    The optional `perf` extra also installs `hiredis`, a C parser for Redis replies:

        pip install addok[perf]

    It makes imports about 10% faster and searches about 5% faster, with the same results.

## Check that it works

Create a file named `addresses.ndjson` with these two streets, one per line. This is the
[format](import.md) that addok imports:

```
{"id": "22003_0120", "type": "street", "name": "Rue des Lilas", "postcode": "22100", "city": "Aucaleuc", "lat": 48.456986, "lon": -2.125871, "importance": 0.34, "housenumbers": {"2": {"lat": 48.456952, "lon": -2.126278}, "4": {"lat": 48.457019, "lon": -2.125464}}}
{"id": "22003_0100", "type": "street", "name": "Rue des Lauriers", "postcode": "22100", "city": "Aucaleuc", "lat": 48.457144, "lon": -2.126746, "importance": 0.4, "housenumbers": {"1": {"lat": 48.457284, "lon": -2.127165}, "2": {"lat": 48.456569, "lon": -2.126626}}}
```

Import it:

    addok batch addresses.ndjson
    addok ngrams

Then open the [shell](shell.md), and type `rue des lilas`: you should see the first street.

    addok shell

To remove these two streets before importing your own data, run `addok reset`.

## What to do next?
Now you certainly want to [configure Addok](config.md), install
[plugins](plugins.md) or directly [import data](import.md).

See also the guide for [French addresses](france.md).
