from pathlib import Path
from threading import Lock, RLock

from . import archive
from .compact import consolidate
from .cursor import Cursor
from .disk import PayloadDisk
from .edits import Move, Pack, Put
from .hooks import Hooks
from .journal import Journal
from .keys import POINT_LIMIT, group_key, point_key, sample_bytes, window
from .pins import Pins
from .recovery import reconstruct
from .runio import RunWriter


class Store:
    def __init__(self, path, *, hooks=None):
        self.root = Path(path)
        self.root.mkdir(parents=True, exist_ok=True)
        self.hooks = hooks if hooks is not None else Hooks()
        self.gate = RLock()
        self.packing = Lock()
        self.closed = False
        self.failed = False
        self.open_cursors = 0
        self.disk = PayloadDisk(self.root)
        self.journal = Journal(self.root, self.hooks)
        self.serial, self.inventory, self.catalog = reconstruct(self.journal, self.disk)
        self.pins = Pins(self.disk)

    def ensure_open(self):
        if self.closed or self.failed:
            raise RuntimeError('volume is closed or needs reopening')

    def _commit(self, edit):
        try:
            self.journal.append(edit)
        except Exception:
            self.failed = True
            raise
        self.serial = edit.seq

    def put(self, group, point, raw):
        group_key(group)
        point_key(point)
        raw = sample_bytes(raw)
        with self.gate:
            self.ensure_open()
            with RunWriter(self.disk, self.hooks) as writer:
                row = writer.add(group, point, raw)
                writer.finish()
            edit = Put(self.serial + 1, row)
            self._commit(edit)
            self.inventory.add(row)
            self.catalog.assign(group, point, row)
            return edit.seq

    def move(self, lo, hi):
        window(lo, hi)
        with self.gate:
            self.ensure_open()
            selected = archive.prepare(self.catalog, lo, hi)
            rows = tuple(position for _point, position in selected)
            edit = Move(self.serial + 1, lo, hi, rows)
            self._commit(edit)
            archive.accept(self.catalog, selected)
            return edit.seq

    def snapshot(self, group, lo=0, hi=POINT_LIMIT):
        group_key(group)
        window(lo, hi)
        with self.gate:
            self.ensure_open()
            return Cursor(self, self.catalog.interval(group, lo, hi))

    def compact(self):
        consolidate(self)

    def publish_pack(self, inputs, rows, sources=()):
        with self.gate:
            self.ensure_open()
            edit = Pack(self.serial + 1, inputs, rows, tuple(sources))
            self._commit(edit)
            self.inventory.replace(inputs, rows)
            self.catalog.relocate(inputs, rows, edit.sources)
            self.pins.retire(inputs)

    def payload_bytes(self):
        return self.disk.meter.current()

    def payload_peak(self):
        return self.disk.meter.peak()

    def close(self):
        with self.packing, self.gate:
            if self.open_cursors:
                raise RuntimeError('close open readers first')
            self.closed = True

    def __enter__(self):
        return self

    def __exit__(self, *_):
        self.close()
