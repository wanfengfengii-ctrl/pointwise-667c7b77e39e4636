from .runio import RunWriter


def _planning(store, point):
    with store.gate:
        inputs, existing = store.inventory.input_rows(point)
        wanted = store.catalog.origins_at(point)
        head = store.inventory.heads
        selected = tuple(head[origin] for origin in sorted(wanted) if origin in head)
        if not inputs or (len(inputs) == 1 and set(existing) == set(selected)):
            return (), ()
        return inputs, selected


def _materialize(store, selected):
    if not selected:
        return ()
    with RunWriter(store.disk, store.hooks, packing=True) as output:
        rows = tuple(output.carry(row) for row in selected)
        output.finish()
    return rows


def consolidate(store):
    with store.packing:
        with store.gate:
            store.ensure_open()
            points = tuple(sorted(store.inventory.points))
            store.pins.sweep()
        for point in points:
            inputs, selected = _planning(store, point)
            if inputs:
                rows = _materialize(store, selected)
                store.publish_pack(inputs, rows)
