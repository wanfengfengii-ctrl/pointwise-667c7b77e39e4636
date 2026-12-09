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

    def origins_at(self, point):
        return {points[point].origin for points in self.groups.values() if point in points}

    def relocate(self, inputs, output):
        retired = set(inputs)
        by_origin = {row.origin: row for row in output}
        for points in self.groups.values():
            for point, previous in tuple(points.items()):
                if previous.run in retired:
                    replacement = by_origin.get(previous.origin)
                    if replacement is None:
                        del points[point]
                    else:
                        points[point] = replacement
