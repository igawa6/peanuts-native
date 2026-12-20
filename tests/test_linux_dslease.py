"""dslease (linux/third_party/dslease), the leased-panel library of the Linux host's companion panel: its two tests that need no hardware, built with
the C compiler and run. touch_test: a press and a release that arrive in one read are two changes. revoke_test: a lease that ends keeps its fd while
a panel waits for a flip, and the wait ends on an fd that is hung up or closed. Skipped where there is no Linux, no cc or no pkg-config."""
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

DSLEASE = Path(__file__).resolve().parents[1] / 'linux/third_party/dslease'


@unittest.skipUnless(sys.platform.startswith('linux') and shutil.which('cc') and shutil.which('pkg-config'),
                     'needs Linux, a C compiler and pkg-config')
class Dslease(unittest.TestCase):
    def build_and_run(self, test, extra_sources):
        with tempfile.TemporaryDirectory() as tmp:
            exe = os.path.join(tmp, test)
            deps = subprocess.run(['pkg-config', '--cflags', '--libs', 'libdrm', 'wayland-client'], capture_output=True, text=True,
                                  check=True).stdout.split()
            cmd = ['cc', '-std=c11', '-D_GNU_SOURCE', '-O1', '-Wall', '-o', exe, str(DSLEASE / 'tests' / f'{test}.c'),
                   *[str(DSLEASE / s) for s in extra_sources], f'-I{DSLEASE / "include"}', f'-I{DSLEASE / "protocol"}', *deps, '-lpthread']
            subprocess.run(cmd, check=True)
            run = subprocess.run([exe], capture_output=True, text=True, timeout=60)
            self.assertEqual(run.returncode, 0, run.stdout + run.stderr)
            self.assertIn(f'{test}: ok', run.stdout)

    def test_touch(self):
        self.build_and_run('touch_test', [])

    def test_revoke(self):
        self.build_and_run('revoke_test', ['src/dsl_rotate.c', 'protocol/drm-lease-v1-protocol.c'])


if __name__ == '__main__':
    unittest.main()
