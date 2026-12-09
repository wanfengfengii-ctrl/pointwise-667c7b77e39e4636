from .errors import BadVolume
from .keys import GROUPS


class Catalog:
    def __init__(self):
        self.groups = {group: {} for group in GROUPS}

    def assign(self, group, point, row):
        self.groups[group][point] = row

    def discard(self, group, point):
        self.groups[group].pop(point, None)

    def interval(self, group, lo, hi):
        points = self.groups[group]
        return tuple((point, points[point]) for point in sorted(points) if lo <= point < hi)

    def entries_at(self, point):
        """Current catalog rows for one point, ordered by owner group."""
        return tuple((group, point, self.groups[group][point])
                     for group in sorted(GROUPS) if point in self.groups[group])

    def origins_at(self, point):
        return {points[point].origin for points in self.groups.values() if point in points}

    def relocate(self, inputs, output, sources=()):
        retired = set(inputs)
        if sources:
            # New pack records carry the exact source extent copied into each
            # output row.  Match catalog pointers by those coordinates so a
            # moved sample and a later same-point refill never collapse onto
            # one another.
            by_source = {(run, offset, size): row
                         for (run, offset, size), row in zip(sources, output)}
            for points in self.groups.values():
                for point, previous in tuple(points.items()):
                    if previous.run in retired:
                        replacement = by_source.get(
                            (previous.run, previous.offset, previous.size))
                        if replacement is None:
                            raise BadVolume('packed extent is missing from the pack mapping')
                        points[point] = replacement
            return
        # Legacy pack records only know birth origins; keep their behaviour.
        by_origin = {row.origin: row for row in output}
        for points in self.groups.values():
            for point, previous in tuple(points.items()):
                if previous.run in retired:
                    replacement = by_origin.get(previous.origin)
                    if replacement is None:
                        del points[point]
                    else:
                        points[point] = replacement
