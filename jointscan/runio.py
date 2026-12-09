from uuid import uuid4

from .errors import BadVolume
from .fsops import flush_file, sync_directory
from .position import Position

CHUNK = 64 << 10


class RunWriter:
    def __init__(self, disk, hooks, packing=False):
        self.disk = disk
        self.hooks = hooks
        self.packing = packing
        self.run = uuid4().hex
        self.offset = 0
        self.announced = False

    def __enter__(self):
        self.stream = self.disk.create(self.run)
        return self

    def __exit__(self, *_):
        self.stream.close()

    def _write(self, data):
        self.disk.write(self.stream, data)
        self.offset += len(data)
        if self.packing and not self.announced:
            flush_file(self.stream)
            self.announced = True
            self.hooks.emit('pack-data', written=self.offset, payload=self.disk.meter.current())

    def add(self, group, point, raw):
        location = Position(self.run, self.offset, len(raw), group, point)
        source = memoryview(raw)
        for offset in range(0, len(raw), CHUNK):
            self._write(source[offset:offset + CHUNK])
        return location

    def carry(self, source):
        location = Position(self.run, self.offset, source.size, source.group, source.point)
        left = source.size
        with self.disk.reader(source) as reader:
            while left:
                block = reader.read(min(left, CHUNK))
                if not block:
                    raise BadVolume('short compaction input ' + source.run)
                self._write(block)
                left -= len(block)
        return location

    def finish(self):
        flush_file(self.stream)
        sync_directory(self.disk.path)
