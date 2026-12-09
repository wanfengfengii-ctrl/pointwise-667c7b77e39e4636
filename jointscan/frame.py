import json
import struct
import zlib

from .errors import BadVolume

MAGIC = b'JSCAN1\n'
WORD = struct.Struct('>I')
MAX_RECORD = 64 << 20


def encode(record):
    payload = json.dumps(record, sort_keys=True, separators=(',', ':')).encode('ascii')
    if not 0 < len(payload) <= MAX_RECORD:
        raise ValueError('record is too large')
    return WORD.pack(len(payload)) + payload + WORD.pack(zlib.crc32(payload))


def read_prefix(stream):
    if stream.read(len(MAGIC)) != MAGIC:
        raise BadVolume('unrecognized volume header')
    records = []
    end = stream.tell()
    while True:
        header = stream.read(WORD.size)
        if len(header) < WORD.size:
            return records, end
        size, = WORD.unpack(header)
        if not 0 < size <= MAX_RECORD:
            raise BadVolume('invalid journal length')
        payload = stream.read(size)
        seal = stream.read(WORD.size)
        if len(payload) != size or len(seal) != WORD.size:
            return records, end
        if WORD.pack(zlib.crc32(payload)) != seal:
            raise BadVolume('invalid journal checksum')
        try:
            record = json.loads(payload)
        except (ValueError, UnicodeError) as exc:
            raise BadVolume('invalid journal body') from exc
        if not isinstance(record, dict):
            raise BadVolume('journal entry is not an object')
        records.append(record)
        end = stream.tell()
