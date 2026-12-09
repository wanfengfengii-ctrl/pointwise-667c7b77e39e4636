GROUPS = ('pending', 'formal')
POINT_LIMIT = 1 << 32
MAX_SAMPLE_BYTES = 1 << 20


def group_key(group):
    if group not in GROUPS:
        raise ValueError('unknown group')
    return group


def point_key(point):
    if type(point) is not int or not 0 <= point < POINT_LIMIT:
        raise ValueError('invalid point')
    return point


def window(lo, hi):
    if type(lo) is not int or type(hi) is not int or not 0 <= lo <= hi <= POINT_LIMIT:
        raise ValueError('invalid point range')
    return lo, hi


def sample_bytes(raw):
    if not isinstance(raw, (bytes, bytearray, memoryview)):
        raise ValueError('expected sample bytes')
    raw = bytes(raw)
    if not raw or len(raw) > MAX_SAMPLE_BYTES or len(raw) % 2:
        raise ValueError('invalid sample length')
    return raw
