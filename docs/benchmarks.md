# Benchmarks

To see what a change does to your searches, addok has a benchmark tool, in the
[benchmarks](https://github.com/addok/addok/tree/main/benchmarks) folder of its repository. It plays
series of searches on real data, and compares two versions of addok, or two configurations:

- the response times, and the searches that are slower or faster;
- the results that are different;
- how often the right answer is found, when it is known.

For example, this tells what another value of [BUCKET_MAX](config.md#bucket_max-int) changes:

    python benchmarks/bench.py ban fetch
    python benchmarks/bench.py ban index ref
    python benchmarks/bench.py ban run --name ref --index ref
    ADDOK_BUCKET_MAX=200 python benchmarks/bench.py ban run --name bucket-200 --index ref
    python benchmarks/bench.py ban report ref bucket-200

`ban` is the dataset that comes with the tool: the addresses of the whole of France, with the plugins
of [their guide](france.md). Redis needs about 6 GB of memory for it. You can also add a dataset, with
your own data and your own searches.

The [README of the tool](https://github.com/addok/addok/blob/main/benchmarks/README.md) tells what it
requires, all it can do, and how to read a report.
