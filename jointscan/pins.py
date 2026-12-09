from collections import Counter


class Pins:
    def __init__(self, disk):
        self.disk = disk
        self.readers = Counter()
        self.retired = set()

    def hold(self, entries):
        runs = frozenset(row.run for _, row in entries)
        self.readers.update(runs)
        return runs

    def release(self, runs):
        for run in runs:
            self.readers[run] -= 1
            if self.readers[run] == 0:
                del self.readers[run]
        self.sweep()

    def retire(self, runs):
        self.retired.update(runs)
        self.sweep()

    def sweep(self):
        for run in sorted(self.retired.difference(self.readers)):
            self.disk.remove(run)
            self.retired.remove(run)
