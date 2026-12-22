"""nn::ldn::GetNetworkInfo with NodeLatestUpdate (GitHub #1923: Sparking! ZERO read a null service object right after it hosted a local room). Builds and runs
engine/host/tests/t_peanuts_local.c, a host and a station node of the co-op module on 127.0.0.1, which checks what each side is told about the nodes; and checks
that a host built without the module still has an answer for every nn::ldn call it hooks."""
import re
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

HOST = Path(__file__).resolve().parents[1] / 'engine/host'
COOP = HOST.parent / 'peanuts/coop'
CC = shutil.which('clang') or shutil.which('cc')


class NodeUpdates(unittest.TestCase):
    @unittest.skipUnless(CC, 'no C compiler')
    def test_a_host_and_a_station(self):
        with tempfile.TemporaryDirectory() as t:
            exe = Path(t) / 't_peanuts_local'
            subprocess.run([CC, '-O1', '-w', '-D_GNU_SOURCE', '-DNX_COOP_VENDOR=1', f'-I{HOST}', f'-I{COOP}', '-o', exe, HOST / 'tests/t_peanuts_local.c', *sorted(COOP.glob('*.c')), '-lpthread'], check=True)
            r = subprocess.run([exe], capture_output=True, text=True, timeout=120)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def test_both_forms_are_hooked(self):
        src = (HOST / 'hle_offline.c').read_text(encoding='utf-8')
        for name in ('_ZN2nn3ldn14GetNetworkInfoEPNS0_11NetworkInfoE"', '_ZN2nn3ldn14GetNetworkInfoEPNS0_11NetworkInfoEPNS0_16NodeLatestUpdateEi"'):
            self.assertIn('HLE_FORCE("' + name, src)

    def test_a_host_without_the_module(self):
        used = set(re.findall(r'\b(coop_ldn_\w+)\(', (HOST / 'hle_offline.c').read_text(encoding='utf-8')))
        stubs = set(re.findall(r'#define (coop_ldn_\w+)\(', (HOST / 'hle_coop.h').read_text(encoding='utf-8')))
        self.assertIn('coop_ldn_network_info_update', used)
        self.assertEqual(used - stubs, set(), 'calls hle_coop.h has no stand-in for')


if __name__ == '__main__':
    unittest.main()
