class BadVolume(Exception):
    """The durable records or a referenced payload could not be read."""


class InterruptedAppend(OSError):
    """A short append was synchronized and the fault hook returned."""
