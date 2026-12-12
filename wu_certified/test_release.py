"""Test export gates on constructed records, never actual media."""
import tempfile
from pathlib import Path
import unittest
from .test_validation import fixture
from .release import technical, validate_one
from .audit import evaluate


class IndependentChecks(unittest.TestCase):
    def setUp(self):
        self.raw, self.case = fixture()
        for j in range(4):
            self.case['ends'][j] = [19500+200+(j+1)*1575000]*2
            for u in (0, 1):
                s = self.raw['browser']['segments'][u][j]
                for field, name in [('ended', 'ended'), ('reportReady', 'report_ready')]:
                    self.raw['browser']['events'].append(dict(j=j, u=u, at=s[field], type=name))
        self.row = dict(evaluate(self.raw, self.case), minimum_bytes=0)

    def test_validate(self):
        validate_one(self.raw, self.case, self.row)

    def test_detect_invalid_timestamp(self):
        self.raw['browser']['events'][-2]['at'] += 1
        with self.assertRaises(ValueError):
            validate_one(self.raw, self.case, self.row)

    def test_detect_invalid_budget(self):
        with self.assertRaises(ValueError):
            validate_one(self.raw, self.case, dict(self.row, minimum_bytes=1))

    def test_privacy_gate(self):
        with tempfile.TemporaryDirectory() as folder:
            file = Path(folder)/'sample.json'
            file.write_bytes(b'{"status":"completed"}')
            technical(file)
            file.write_bytes(b'{"path":"C:/Users/example/test"}')
            with self.assertRaises(ValueError):
                technical(file)
