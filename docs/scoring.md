# How addok ranks the results

While collecting results, from time to time (when needing to know whether to
continue collecting or not), Addok will compute a score for each result.

This score is controlled by the `SEARCH_RESULT_PROCESSORS` configuration key.

This score is composed by:

- mainly, the string distance between the original searched string and some
  computed labels for the result
- a score based on importance of the document
- if location bias is included in the search, a score based on geographical distance
