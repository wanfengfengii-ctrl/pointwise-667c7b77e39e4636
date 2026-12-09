import errno
import os


def write_all(stream, data):
    remaining = memoryview(data)
    while remaining:
        count = stream.write(remaining)
        if not count:
            raise OSError('file write made no progress')
        remaining = remaining[count:]


def flush_file(stream):
    stream.flush()
    os.fsync(stream.fileno())


def sync_directory(path):
    handle = os.open(path, os.O_RDONLY)
    try:
        try:
            os.fsync(handle)
        except OSError as exc:
            if exc.errno not in (errno.EINVAL, errno.ENOTSUP):
                raise
    finally:
        os.close(handle)
