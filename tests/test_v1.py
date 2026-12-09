import json
import struct
import tempfile
import unittest
from pathlib import Path

from jointscan import Store


def raw(*points):
    return struct.pack('<' + 'h' * len(points), *points)


class VolumeV1Tests(unittest.TestCase):
    def test_literal_old_volume_can_be_read_extended_and_reopened(self):
        seed = json.loads(Path(__file__).with_name('v1.fixture.json').read_text())
        with tempfile.TemporaryDirectory() as scratch:
            root = Path(scratch)
            (root / 'segments').mkdir()
            (root / 'catalog.wal').write_bytes(bytes.fromhex(seed['journal']))
            for run, body in seed['runs'].items():
                (root / 'segments' / (run + '.run')).write_bytes(bytes.fromhex(body))
            with Store(root) as store:
                with store.snapshot('pending') as old:
                    self.assertEqual([(r.point, r.raw, r.peak) for r in old], [(6, raw(-2, 6), 8)])
                self.assertGreater(store.put('pending', 6, raw(11, 12)), 1)
                store.compact()
            with Store(root) as store, store.snapshot('pending') as current:
                self.assertEqual([(r.point, r.raw, r.peak) for r in current], [(6, raw(11, 12), 1)])

    def test_unmoved_read_point_survives_compaction_and_keeps_order(self):
        with tempfile.TemporaryDirectory() as root:
            with Store(root) as store:
                store.put('formal', 9, raw(7, 8))
                store.put('formal', 3, raw(-32768, 32767))
                with store.snapshot('formal') as before:
                    first = next(before)
                    self.assertEqual((first.point, first.peak), (3, 65535))
                    store.put('formal', 9, raw(10, 12))
                    store.compact()
                    self.assertEqual([(item.point, item.raw) for item in before], [(9, raw(7, 8))])
                with store.snapshot('formal', 9, 10) as current:
                    self.assertEqual([(item.point, item.raw) for item in current], [(9, raw(10, 12))])
                with store.snapshot('formal', 7, 7) as empty:
                    self.assertEqual(list(empty), [])
                self.assertEqual(store.payload_bytes(), 8)

    def test_invalid_calls_leave_the_volume_writable(self):
        with tempfile.TemporaryDirectory() as root, Store(root) as store:
            with self.assertRaises(ValueError):
                store.put('formal', 7, b'\x00')
            with self.assertRaises(ValueError):
                store.move(8, 7)
            store.put('formal', 7, raw(-2, 12))
            with store.snapshot('formal') as view:
                self.assertEqual(next(view).peak, 14)
