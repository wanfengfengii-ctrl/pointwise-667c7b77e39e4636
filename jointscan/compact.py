from .runio import RunWriter


def _planning(store, point):
    """Return (input runs to retire, exact catalog rows to preserve).

    The catalog is the authority on current ownership: every row the catalog
    points at for this point is copied into the new pack.  The input set is
    all runs registered under the point, so superseded versions are reclaimed
    as well.  Matching the carried extents back to catalog pointers uses the
    exact (run, offset, size) coordinates recorded on the Pack edit.
    """
    with store.gate:
        selected = tuple(row for _group, _point, row in store.catalog.entries_at(point))
        inputs, existing = store.inventory.input_rows(point)
        if not inputs:
            return (), ()
        if len(inputs) == 1 and set(existing) == set(selected):
            return (), ()
        return inputs, selected


def _materialize(store, selected):
    if not selected:
        return (), ()
    sources = tuple((row.run, row.offset, row.size) for row in selected)
    with RunWriter(store.disk, store.hooks, packing=True) as output:
        rows = tuple(output.carry(row) for row in selected)
        output.finish()
    return rows, sources


def consolidate(store):
    with store.packing:
        with store.gate:
            store.ensure_open()
            points = tuple(sorted(store.inventory.points))
            store.pins.sweep()
        for point in points:
            inputs, selected = _planning(store, point)
            if inputs:
                rows, sources = _materialize(store, selected)
                store.publish_pack(inputs, rows, sources)
