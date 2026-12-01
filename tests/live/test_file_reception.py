import hashlib
import importlib.util
from pathlib import Path
import unittest

path = Path(__file__).resolve().parents[2]/'live_ot/scenarios/defense/file_reception.py'
spec = importlib.util.spec_from_file_location('file_reception', path)
m = importlib.util.module_from_spec(spec)
spec.loader.exec_module(m)

class ReceptionTests(unittest.TestCase):
    def reception(self):
        return m.FileReception(10, hashlib.sha256(b'0123456789').hexdigest())

    def test_holes_retransmission_and_overlap(self):
        r = self.reception()
        r.accept(6, b'6789', 1)
        self.assertEqual(r.summary()['reception_pct'], 40)
        r.accept(6, b'6789', 2)
        self.assertEqual(r.summary()['reception_pct'], 40)
        r.accept(0, b'01234567', 3)
        s = r.summary()
        self.assertEqual(s['unique_received_bytes'], 10)
        self.assertEqual(s['duplicate_or_overlap_bytes'], 6)
        self.assertEqual(s['coverage_complete_s'], 3)
        self.assertTrue(s['reconstructed_sha256_matches'])

    def test_corruption_is_not_success(self):
        r = self.reception()
        r.accept(0, b'X123456789', 1)
        self.assertFalse(r.summary()['reconstructed_sha256_matches'])
        r.accept(0, b'0', 2)
        self.assertEqual(r.summary()['conflicting_bytes'], 1)

    def test_invalid_bounds_and_clock(self):
        r = self.reception()
        for offset, data in [(-1,b'1'),(10,b'1'),(9,b'12')]:
            with self.assertRaises(ValueError): r.accept(offset,data,0)
        r.accept(0,b'0',2)
        with self.assertRaises(ValueError): r.accept(1,b'1',1)

if __name__ == '__main__': unittest.main()
