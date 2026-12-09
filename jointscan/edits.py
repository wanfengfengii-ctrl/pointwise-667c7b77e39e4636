from dataclasses import dataclass
from typing import ClassVar, Tuple

from .errors import BadVolume
from .keys import window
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
    op: ClassVar[str] = 'move'

    def record(self):
        return {'op': self.op, 'seq': self.seq, 'lo': self.lo, 'hi': self.hi}


@dataclass(frozen=True)
class Pack:
    seq: int
    inputs: Tuple[str, ...]
    output: Tuple[Position, ...]
    op: ClassVar[str] = 'pack'

    def record(self):
        return {'op': self.op, 'seq': self.seq, 'inputs': list(self.inputs),
                'output': [row.record() for row in self.output]}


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
            return Move(seq, lo, hi)
        if op == Pack.op:
            inputs = tuple(check_run(name) for name in record['inputs'])
            if not inputs or len(set(inputs)) != len(inputs):
                raise ValueError('invalid input list')
            output = tuple(Position.parse(row) for row in record['output'])
            return Pack(seq, inputs, output)
    except (KeyError, TypeError, ValueError) as exc:
        raise BadVolume('invalid edit') from exc
    raise BadVolume('unknown edit type')
