PENDING = 'pending'
FORMAL = 'formal'


def prepare(catalog, lo, hi):
    return catalog.interval(PENDING, lo, hi)


def accept(catalog, selected):
    for point, position in selected:
        catalog.assign(FORMAL, point, position)
        catalog.discard(PENDING, point)


def restore(catalog, edit, inventory):
    selected = prepare(catalog, edit.lo, edit.hi)
    for point, position in selected:
        replacement = inventory.heads.get(position.origin)
        catalog.discard(PENDING, point)
        if replacement is None:
            catalog.discard(FORMAL, point)
        else:
            catalog.assign(FORMAL, point, replacement)
