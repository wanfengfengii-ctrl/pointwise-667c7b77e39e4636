from contextlib import contextmanager

from .errors import BadVolume
from .fsops import sync_directory, write_all
from .meter import PayloadMeter


class PayloadDisk:
    def __init__(self, root):
        self.path = root / 'segments'
        if not self.path.exists():
            self.path.mkdir()
            sync_directory(root)
        self.meter = PayloadMeter(self.path)

    def file(self, run):
        return self.path / (run + '.run')

    def create(self, run):
        return self.file(run).open('xb', buffering=0)

    def write(self, stream, data):
        with self.meter.lock:
            write_all(stream, data)
            self.meter.current()

    @contextmanager
    def reader(self, pos):
        try:
            with self.file(pos.run).open('rb') as stream:
                stream.seek(pos.offset)
                yield stream
        except FileNotFoundError as exc:
            raise BadVolume('missing run ' + pos.run) from exc

    def fetch(self, pos):
        with self.reader(pos) as stream:
            raw = stream.read(pos.size)
        if len(raw) != pos.size:
            raise BadVolume('truncated run ' + pos.run)
        return raw

    def verify_lengths(self, lengths):
        for run, size in lengths.items():
            try:
                actual = self.file(run).stat().st_size
            except FileNotFoundError as exc:
                raise BadVolume('missing run ' + run) from exc
            if actual != size:
                raise BadVolume('unexpected run length ' + run)

    def remove(self, run):
        with self.meter.lock:
            self.file(run).unlink()
            self.meter.current()

    def remove_orphans(self, active):
        for path in sorted(self.path.glob('*.run')):
            if path.stem not in active:
                self.remove(path.stem)
