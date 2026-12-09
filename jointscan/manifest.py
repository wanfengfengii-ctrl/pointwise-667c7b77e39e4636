from collections import defaultdict

from .errors import BadVolume


class Manifest:
    def __init__(self):
        self.runs = {}
        self.points = defaultdict(set)
        self.heads = {}

    def _register(self, rows):
        run, point = rows[0].run, rows[0].point
        if run in self.runs:
            raise BadVolume('run already active')
        end = 0
        for row in rows:
            if row.run != run or row.point != point or row.offset != end:
                raise BadVolume('inconsistent run positions')
            end += row.size
        self.runs[run] = rows
        self.points[point].add(run)

    def add(self, row):
        self._register((row,))
        self.heads[row.origin] = row

    def replace(self, inputs, output):
        try:
            input_points = {self.runs[run][0].point for run in inputs}
        except KeyError as exc:
            raise BadVolume('packing an inactive run') from exc
        if len(input_points) != 1 or (output and output[0].point not in input_points):
            raise BadVolume('packing unrelated points')
        if output:
            self._register(output)
        retired = set(inputs)
        by_origin = {row.origin: row for row in output}
        for origin, row in tuple(self.heads.items()):
            if row.run in retired:
                replacement = by_origin.get(origin)
                if replacement is None:
                    del self.heads[origin]
                else:
                    self.heads[origin] = replacement
        point, = input_points
        for run in inputs:
            del self.runs[run]
            self.points[point].remove(run)
        if not self.points[point]:
            del self.points[point]

    def input_rows(self, point):
        inputs = tuple(sorted(self.points.get(point, ())))
        rows = tuple(row for run in inputs for row in self.runs[run])
        return inputs, rows

    def lengths(self):
        return {run: rows[-1].offset + rows[-1].size for run, rows in self.runs.items()}
