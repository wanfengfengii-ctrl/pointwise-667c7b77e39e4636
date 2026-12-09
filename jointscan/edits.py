from dataclasses import dataclass
from typing import ClassVar, Optional, Tuple

from .errors import BadVolume
from .keys import MAX_SAMPLE_BYTES, window
from .position import Position, check_run


@dataclass(frozen=True)
class Put:
    seq: int
    row: Position
    op: ClassVar[str] = 'put'

    def record(self):
        return {'op': self.op, 'seq': self.seq, 'row': self.row.record()}


@dataclass(frozen=True)
class Move:
    seq: int
    lo: int
    hi: int
    # Exact payload rows owned by the pending group at confirmation time, in
    # point order.  None marks a legacy interval-only record whose replay has
    # to re-derive the selection.
    rows: Optional[Tuple[Position, ...]] = None
    op: ClassVar[str] = 'move'

    def record(self):
        return {'op': self.op, 'seq': self.seq, 'lo': self.lo, 'hi': self.hi,
                'rows': [row.record() for row in (self.rows or ())]}


@dataclass(frozen=True)
class Pack:
    seq: int
    inputs: Tuple[str, ...]
    output: Tuple[Position, ...]
    # Source extents (run, offset, size) copied into ``output``, parallel to it.
    # Empty means a legacy origin-based pack record.
    sources: Tuple[Tuple[str, int, int], ...] = ()
    op: ClassVar[str] = 'pack'

    def record(self):
        return {'op': self.op, 'seq': self.seq, 'inputs': list(self.inputs),
                'output': [row.record() for row in self.output],
                'sources': [list(source) for source in self.sources]}


def _parse_sources(raw, output_count):
    if 'sources' not in raw:
        return ()
    sources = raw['sources']
    if not isinstance(sources, list) or len(sources) != output_count:
        raise ValueError('invalid pack source mapping')
    parsed = []
    for source in sources:
        try:
            run, offset, size = source
        except (TypeError, ValueError) as exc:
            raise ValueError('invalid pack source extent') from exc
        check_run(run)
        if type(offset) is not int or offset < 0 or offset % 2:
            raise ValueError('invalid source offset')
        if type(size) is not int or not 0 < size <= MAX_SAMPLE_BYTES or size % 2:
            raise ValueError('invalid source size')
        parsed.append((run, offset, size))
    return tuple(parsed)


def decode(record):
    try:
        seq = record['seq']
        if type(seq) is not int or seq <= 0:
            raise ValueError('invalid sequence')
        op = record['op']
        if op == Put.op:
            return Put(seq, Position.parse(record['row']))
        if op == Move.op:
            lo, hi = window(record['lo'], record['hi'])
            rows = None
            if 'rows' in record:
                raw_rows = record['rows']
                if not isinstance(raw_rows, list):
                    raise ValueError('invalid move rows')
                rows = tuple(Position.parse(row) for row in raw_rows)
            return Move(seq, lo, hi, rows)
        if op == Pack.op:
            inputs = tuple(check_run(name) for name in record['inputs'])
            if not inputs or len(set(inputs)) != len(inputs):
                raise ValueError('invalid input list')
            output = tuple(Position.parse(row) for row in record['output'])
            sources = _parse_sources(record, len(output))
            return Pack(seq, inputs, output, sources)
    except (KeyError, TypeError, ValueError) as exc:
        raise BadVolume('invalid edit') from exc
    raise BadVolume('unknown edit type')
