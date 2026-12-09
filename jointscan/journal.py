import os

from .errors import InterruptedAppend
from .frame import MAGIC, encode, read_prefix
from .fsops import flush_file, sync_directory, write_all


class Journal:
    def __init__(self, root, hooks):
        self.path = root / 'catalog.wal'
        self.hooks = hooks
        if not self.path.exists():
            with self.path.open('xb', buffering=0) as stream:
                write_all(stream, MAGIC)
                flush_file(stream)
            sync_directory(root)

    def load(self):
        with self.path.open('r+b') as stream:
            records, end = read_prefix(stream)
            if os.fstat(stream.fileno()).st_size != end:
                stream.truncate(end)
                flush_file(stream)
        return records

    def append(self, edit):
        raw = encode(edit.record())
        short = edit.op in self.hooks.short_ops
        prefix = raw[:len(raw) // 2] if short else raw
        with self.path.open('ab', buffering=0) as stream:
            write_all(stream, prefix)
            flush_file(stream)
        state = 'short' if short else 'synced'
        self.hooks.emit(edit.op + '-' + state, seq=edit.seq, written=len(prefix), total=len(raw))
        if short:
            raise InterruptedAppend('incomplete ' + edit.op + ' record')
