from dataclasses import dataclass
from typing import Callable, FrozenSet


def ignore_event(event, detail):
    pass


@dataclass(frozen=True)
class Hooks:
    observer: Callable = ignore_event
    short_ops: FrozenSet[str] = frozenset()

    def emit(self, event, **detail):
        self.observer(event, detail)
