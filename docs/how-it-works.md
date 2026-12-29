# How addok works

Addok is a [geocoder](https://en.wikipedia.org/wiki/Geocoding). It allows to look for structured geographical documents from an unstructured string.

```mermaid
flowchart LR
  search["<b>Search</b><br>cut into tokens"] --> collect["<b>Collect</b><br>candidates"]
  documents["<b>Documents</b><br>cut into tokens"] --> index[("<b>Index</b><br>in Redis")] --> collect
  collect --> rank["<b>Rank</b><br>the best first"]
```

## Indexing

Each document goes through several processors defined in your [configuration file](config.md). There are two main steps to handle a document: strings preparation and indexes computation.

The document is split into tokens (by default words but it can be trigrams when using [addok-trigrams](https://github.com/addok/addok-trigrams) plugin). Each token becomes an item in a [Redis sorted set](https://redis.io/docs/latest/develop/data-types/sorted-sets/) storing the list of documents containing that token. Filters and geographical properties will be stored as Redis sets. A search query consists of intersections of these defined sets.

See [how addok indexes](indexing.md).

## Searching

Search is a three-steps process:

1. we clean and put into tokens the query (with same processors as during indexation),
2. then we try to find all candidates for a given query (the "collection" phase),
3. finally we iterate to order results by relevance (the "scoring" phase).

See [how addok searches](searching.md).

## Ranking

Through heuristics, we try to find a reasonable number of candidates (about 100) dealing with noise, typos and wrong input. Once the candidates are retrieved, they are ordered mainly by string comparisons with the original searched text.

Documents importances and geographical positions may also be taken into account. Additionally, a query can be explicitly filtered by the issuer based on documents' fields to restrain the number of potential results.

See [how addok ranks the results](scoring.md).

## Going further

These two were written for **much older versions of addok**. They are still useful to get the main
ideas, but many details have changed since.

- [Addok presentation](https://speakerdeck.com/yohanboniface/addok-presentation) (slides, December
  2016)
- [Sous le capot du géocodeur addok](https://cq94.medium.com/sous-le-capot-du-g%C3%A9ocodeur-addok-398ce9b2b1fa)
  (article in French, May 2018)
