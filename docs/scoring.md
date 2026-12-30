# How addok ranks the results

While collecting results, from time to time (when needing to know whether to
continue collecting or not), Addok will compute a score for each result.

This score is controlled by the `SEARCH_RESULT_PROCESSORS` configuration key.

The score is made of:

- string distance between the original searched string and some computed labels
  for the result, on a 0-1 range scale
- document importance on a 0-0.1 range scale (0-0.03 if a center has been given)
- optionally geographical distance on a 0-0.1 range scale
  (if a center has been given)

Then it is scaled back to a 0-1 range scale.

*Note: the score computation is considered an internal detail and may change
anytime. It's only used for sorting.*

## Abbreviations

For instance: I'm looking for "BD République" and "Rue République" comes before "Boulevard République" in results.

Addok only resolves abbreviations for searching but never for scoring.
This is because when searching it tries to make its best to guess what the user
is really looking for. At scoring time and by design, we only keep the
original input to be sure that our guesses aren't too magical and far from
the reality.
