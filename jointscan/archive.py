PENDING = 'pending'
FORMAL = 'formal'


def prepare(catalog, lo, hi):
    """The pending points actually present in the half-open interval now."""
    return catalog.interval(PENDING, lo, hi)


def accept(catalog, selected):
    """Apply a live transfer: move the selected rows into formal, drop them
    from pending.  Same-numbered formal points are overwritten; every other
    formal point is untouched."""
    for point, position in selected:
        catalog.assign(FORMAL, point, position)
        catalog.discard(PENDING, point)


def accept_recorded(catalog, edit):
    """Replay a durable Move record whose exact transferred rows are stored.

    The recorded rows are the ones that existed at confirmation time; later
    same-numbered puts in pending (or later compactions) must not be able to
    substitute different samples.
    """
    for row in edit.rows:
        catalog.assign(FORMAL, row.point, row)
        catalog.discard(PENDING, row.point)


def restore(catalog, edit, inventory):
    """Legacy replay for interval-only Move records written before the exact
    transfer rows were journaled."""
    selected = prepare(catalog, edit.lo, edit.hi)
    for point, position in selected:
        replacement = inventory.heads.get(position.origin)
        catalog.discard(PENDING, point)
        if replacement is None:
            catalog.discard(FORMAL, point)
        else:
            catalog.assign(FORMAL, point, replacement)
