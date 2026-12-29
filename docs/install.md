# Installing Addok

## Dependencies

- Redis >= 7.2
- python >= 3.10 <= 3.15

## Install using a virtualenv

1. Install dependencies:

        sudo apt-get install redis-server python3 python3-dev python3-pip python3-venv

1. Create a virtual environment:

        python3 -m venv addok

1. Activate the virtual environment:

        source addok/bin/activate

1. install python packages:

        pip install addok

    The optional `perf` extra also installs `hiredis`, a C parser for Redis replies:

        pip install addok[perf]

    It makes imports about 10% faster and searches about 5% faster, with the same results.

## What to do next?
Now you certainly want to [configure Addok](config.md), install
[plugins](plugins.md) or directly [import data](import.md).

See also the full [installation tutorial](tutorial.md), and the guide for
[French addresses](france.md).
