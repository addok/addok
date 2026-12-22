import heapq
import itertools
import math

from addok.config import config
from addok.db import DB
from addok.ds import get_documents

from . import cells, keys

# A coarse cell with more documents than this is split, not loaded.
MAX_CELL_SIZE = 16


class Nearest:
    """Iterate over the points around a center, from the nearest to the
    farthest, as (document, point).

    Cells are opened from the nearest to the farthest too, and a point is
    given as soon as nothing unread can be nearer. So only what is needed is
    read: the caller stops when it has enough points.

    filters: Redis sets the documents must belong to.
    get_points: gives the (distance in km, point) of a document.
    max_distance: in km."""

    def __init__(self, lat, lon, filters, get_points, max_distance):
        self.lat = lat
        self.lon = lon
        self.filters = filters
        self.get_points = get_points
        self.max_distance = max_distance
        self.cells = []  # Heap of the cells to open.
        self.points = []  # Heap of the points to give.
        self.seen = set()  # A document can be in many cells.
        self.rank = itertools.count()

    def __iter__(self):
        for unread, edge in cells.around(self.lat, self.lon):
            self.add_cells(unread)
            edge = min(edge, self.max_distance)
            while True:
                cell = self.cells[0][0] if self.cells else math.inf
                point = self.points[0][0] if self.points else math.inf
                if min(cell, point) > edge:
                    break
                if point < cell:
                    yield heapq.heappop(self.points)[-2:]
                else:
                    self.open(*heapq.heappop(self.cells)[-2:])
            if edge == self.max_distance:
                break

    def add_cells(self, new):
        """Queue the cells having matching documents: with these documents for
        the finest cells, with only their number for the others."""
        pipe = DB.pipeline(transaction=False)
        for cell in new:
            sets = [keys.geohash_key(cell), *self.filters]
            if len(cell) == config.GEOHASH_PRECISION:
                pipe.sinter(sets)
            else:
                pipe.sintercard(len(sets), sets, limit=MAX_CELL_SIZE + 1)
        for cell, content in zip(new, pipe.execute(), strict=True):
            if content:
                distance = cells.distance(self.lat, self.lon, cell)
                heapq.heappush(self.cells, (distance, next(self.rank), cell, content))

    def open(self, cell, content):
        """Replace a cell by its points, or by smaller cells if it is full."""
        if len(cell) != config.GEOHASH_PRECISION:
            if content > MAX_CELL_SIZE:
                precision = min(p for p in cells.precisions() if p > len(cell))
                self.add_cells(cells.split(cell, precision))
                return
            content = DB.sinter([keys.geohash_key(cell), *self.filters])
        ids = set(content) - self.seen
        self.seen |= ids
        for _id, doc in get_documents(*ids):
            for distance, point in self.get_points(doc):
                # Same distance: by _id, then as ordered in the document.
                rank = (distance, doc[config.ID_FIELD], next(self.rank))
                heapq.heappush(self.points, (*rank, doc, point))
