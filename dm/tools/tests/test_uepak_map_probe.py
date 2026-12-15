"""Reject false shader tables before invoking an external decoder."""
import struct
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'gfx' / 'tools'))
import uepak


def table(code, raw):
    return struct.pack('<I', 1) + bytes(20) + struct.pack('<II', 1, len(code)) + code + struct.pack('<IB', raw, 0)


class MapProbe(unittest.TestCase):
    def test_export_like_bytes_do_not_request_decoder(self):
        data = table(bytes.fromhex('8c0b000000000000'), 48258)
        def unexpected(row):
            self.fail('invalid quantum must not request a decoder')
        self.assertEqual(uepak.shader_map_entries(data, unexpected), [])

    def test_complete_quantum_still_requires_decoder_proof(self):
        data = table(bytes.fromhex('8c0b000002010203'), 48258)
        calls = []
        def refuse(row):
            calls.append(row)
            return False
        self.assertEqual(uepak.shader_map_entries(data, refuse), [])
        self.assertEqual(len(calls), 1)

    def test_multiple_quanta_are_left_to_decoder(self):
        data = table(bytes.fromhex('8c0b000000000000'), 0x40001)
        self.assertEqual(len(uepak.shader_map_entries(data, lambda row: True)), 1)


if __name__ == '__main__':
    unittest.main()
