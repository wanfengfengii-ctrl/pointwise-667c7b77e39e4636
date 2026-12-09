import struct
import tempfile
import unittest

from jointscan import Store


def raw(a, b):
    return struct.pack('<hh', a, b)


def read_samples(store, group):
    with store.snapshot(group) as cursor:
        return [(row.point, row.raw, row.peak) for row in cursor]


class ArchiveTests(unittest.TestCase):
    def test_sparse_interval_preserves_other_formal_points(self):
        with tempfile.TemporaryDirectory() as root:
            with Store(root) as store:
                store.put('pending', 10, raw(2, 6))
                store.put('pending', 12, raw(5, 9))
                store.put('formal', 10, raw(8, 9))
                store.put('formal', 11, raw(7, 7))
                store.move(10, 12)
                store.compact()
            with Store(root) as store:
                self.assertEqual(read_samples(store, 'formal'), [(10, raw(2, 6), 4), (11, raw(7, 7), 0)])
                self.assertEqual(read_samples(store, 'pending'), [(12, raw(5, 9), 4)])

    def test_reopen_after_refill(self):
        with tempfile.TemporaryDirectory() as root:
            with Store(root) as store:
                store.put('pending', 10, raw(2, 6))
                store.move(10, 12)
                store.put('pending', 10, raw(30, 31))
                self.assertEqual(read_samples(store, 'formal'), [(10, raw(2, 6), 4)])
            with Store(root) as store:
                self.assertEqual(read_samples(store, 'formal'), [(10, raw(2, 6), 4)])
                self.assertEqual(read_samples(store, 'pending'), [(10, raw(30, 31), 1)])
