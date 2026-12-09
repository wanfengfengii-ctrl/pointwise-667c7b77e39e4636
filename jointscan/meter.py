import errno
import os
import stat
from pathlib import Path
from threading import RLock


class PayloadMeter:
    def __init__(self, path):
        self.path = path
        self.lock = RLock()
        self._high = 0
        self._live = set()
        self.current()

    @staticmethod
    def descriptor_ids():
        listing = Path('/proc/self/fd')
        if not listing.is_dir():
            listing = Path('/dev/fd')
        if not listing.is_dir():
            raise RuntimeError('cannot enumerate open payload file descriptors')
        return [int(name) for name in os.listdir(listing) if name.isdecimal()]

    def current(self):
        with self.lock:
            lengths = {}
            for file in self.path.rglob('*'):
                try:
                    info = file.lstat()
                except FileNotFoundError:
                    continue
                if stat.S_ISREG(info.st_mode):
                    lengths[(info.st_dev, info.st_ino)] = info.st_size
            still_open = set()
            for fd in self.descriptor_ids():
                try:
                    info = os.fstat(fd)
                except OSError as error:
                    if error.errno == errno.EBADF:
                        continue
                    raise
                key = (info.st_dev, info.st_ino)
                if key in self._live or key in lengths:
                    still_open.add(key)
                    lengths[key] = info.st_size
            self._live = still_open | set(lengths)
            value = sum(lengths.values())
            self._high = max(self._high, value)
            return value

    def peak(self):
        with self.lock:
            self.current()
            return self._high
