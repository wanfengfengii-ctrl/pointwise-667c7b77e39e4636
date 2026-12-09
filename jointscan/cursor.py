from .samples import Reading, peak_to_peak


class Cursor:
    def __init__(self, owner, entries):
        self.owner = owner
        self.rows = iter(entries)
        self.runs = owner.pins.hold(entries)
        self.closed = False
        owner.open_cursors += 1

    def __iter__(self):
        return self

    def __next__(self):
        with self.owner.gate:
            if self.closed:
                raise StopIteration
            point, position = next(self.rows)
            raw = self.owner.disk.fetch(position)
        return Reading(point, raw, peak_to_peak(raw))

    def close(self):
        with self.owner.gate:
            if not self.closed:
                self.closed = True
                self.owner.open_cursors -= 1
                self.owner.pins.release(self.runs)

    def __enter__(self):
        return self

    def __exit__(self, *_):
        self.close()
