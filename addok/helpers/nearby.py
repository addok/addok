from addok.config import config

from . import cells, keys as dbkeys, scripts


def add_nearby(helper, *lookups):
    """Look around the center, wider and wider, for documents that match one of
    the lookups: all its keys, and one of its completions if any. They are kept
    apart from the bucket: they come in addition to what is found without a
    center."""
    found, full = set(), {}
    limit = max(helper.wanted, config.NEARBY_MAX)
    for step, around in enumerate(cells.neighborhood(helper.lat, helper.lon)):
        around = [dbkeys.geohash_key(cell) for cell in around]
        most = limit + len(found)  # Wider cells also hold the finer ones.
        new = set()
        for index, (keys, completions) in enumerate(lookups):
            if step > 1 and full[index]:
                if helper.only_commons or not helper.nearby_full:
                    continue  # Slow to read, for documents that are farther.
            ids = scripts.nearby(
                keys=[*keys, *around, *completions],
                args=[helper.pid, len(keys), len(around), most],
            )
            full[index] = len(ids) >= most
            if step:  # The first one has two precisions, already limited.
                ids = [i for i in ids if i not in found][:limit]
            new.update(ids)
        found |= new
        helper.debug("%s ids near the center so far", len(found))
        if are_enough(helper, found, 1):
            helper.nearby_full = True
            break
        if are_enough(helper, found, config.MATCH_THRESHOLD):
            # Only a whole name can be better, farther than names that only
            # start with the query. The index gives whole names first.
            helper.nearby_full = True
            if any(completions for _, completions in lookups):
                break
            limit = helper.enough
    helper.nearby.update(found)


def are_enough(helper, ids, threshold):
    """Whether enough documents have a label that matches the query. Having its
    words is not enough: all the streets of Lyon have the ones of "rue de
    lyon"."""
    if len(ids) < helper.enough:
        return False
    helper.convert(ids)
    return helper.count_cream(ids, threshold) >= helper.enough
