import struct
from dataclasses import dataclass


@dataclass(frozen=True)
class Reading:
    point: int
    raw: bytes
    peak: int


def peak_to_peak(raw):
    values = struct.iter_unpack('<h', raw)
    low, = next(values)
    high = low
    for value, in values:
        if value < low:
            low = value
        if value > high:
            high = value
    return high - low
