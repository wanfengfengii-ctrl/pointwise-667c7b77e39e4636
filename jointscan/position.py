from dataclasses import dataclass
from string import hexdigits

from .errors import BadVolume
from .keys import MAX_SAMPLE_BYTES, group_key, point_key


def check_run(name):
    if not isinstance(name, str) or len(name) != 32 or any(c not in hexdigits.lower() for c in name):
        raise BadVolume('invalid run name')
    return name


@dataclass(frozen=True)
class Position:
    run: str
    offset: int
    size: int
    group: str
    point: int

    @property
    def origin(self):
        return self.group, self.point

    def record(self):
        return [self.run, self.offset, self.size, self.group, self.point]

    @classmethod
    def parse(cls, fields):
        try:
            run, offset, size, group, point = fields
            check_run(run)
            group_key(group)
            point_key(point)
            if type(offset) is not int or offset < 0 or offset % 2:
                raise ValueError('invalid offset')
            if type(size) is not int or not 0 < size <= MAX_SAMPLE_BYTES or size % 2:
                raise ValueError('invalid extent')
        except (TypeError, ValueError) as exc:
            raise BadVolume('invalid payload position') from exc
        return cls(run, offset, size, group, point)
