from . import archive
from .catalog import Catalog
from .edits import Move, Pack, Put, decode
from .errors import BadVolume
from .manifest import Manifest


def reconstruct(journal, disk):
    edits = tuple(decode(record) for record in journal.load())
    inventory = Manifest()
    serial = 0
    for edit in edits:
        if edit.seq != serial + 1:
            raise BadVolume('journal sequence is discontinuous')
        serial = edit.seq
        if isinstance(edit, Put):
            inventory.add(edit.row)
        elif isinstance(edit, Pack):
            inventory.replace(edit.inputs, edit.output)
    disk.verify_lengths(inventory.lengths())

    catalog = Catalog()
    for edit in edits:
        if isinstance(edit, Put):
            row = edit.row
            catalog.assign(row.group, row.point, row)
        elif isinstance(edit, Pack):
            catalog.relocate(edit.inputs, edit.output, edit.sources)
        elif isinstance(edit, Move):
            if edit.rows is not None:
                archive.accept_recorded(catalog, edit)
            else:
                archive.restore(catalog, edit, inventory)
    disk.remove_orphans(inventory.runs)
    return serial, inventory, catalog
