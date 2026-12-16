"""The companion page on a leased second panel on Linux (linux/host/companion_panel.c, drmlease.c): built with the C compiler and run against a panel
in memory (PEANUTS_DRM_LEASE_TEST) and stand-ins of the host's companion functions (linux/host/test/companion_panel_test.c). Checked: the panel is
leased only once a companion package is loaded, the runtime gets the panel's upright size and is told the page is shown and then not, the page is
on the panel turned by its orientation (the AYN Thor's bottom panel, 1080x1240, Right Side Up), a page of another shape is fitted and centred with
black around it, and a touch comes back at the page pixel it shows for every orientation. Skipped where there is no Linux or no cc."""
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
HOST = REPO / 'linux/host'


@unittest.skipUnless(sys.platform.startswith('linux') and shutil.which('cc') and shutil.which('pkg-config'),
                     'needs Linux, a C compiler and pkg-config')
class CompanionPanel(unittest.TestCase):
    def test_panel(self):
        with tempfile.TemporaryDirectory() as tmp:
            exe = os.path.join(tmp, 'companion_panel_test')
            dslease = REPO / 'linux/third_party/dslease'
            sources = [HOST / 'test/companion_panel_test.c', HOST / 'companion_panel.c', HOST / 'drmlease.c', HOST / 'lease_touch.c',
                       *sorted((dslease / 'src').glob('*.c')), dslease / 'protocol/drm-lease-v1-protocol.c']
            includes = [HOST, dslease / 'include', dslease / 'protocol', REPO / 'dm/peanuts', REPO / 'dm/peanuts/third_party']
            deps = subprocess.run(['pkg-config', '--cflags', '--libs', 'libdrm', 'wayland-client'], capture_output=True, text=True,
                                  check=True).stdout.split()
            cmd = [  # _GNU_SOURCE as the host build (linux/host/CMakeLists.txt): pthread_setname_np
                   'cc', '-std=gnu11', '-D_GNU_SOURCE', '-O1', '-Wall', '-Werror', '-Wno-unused-function', '-o', exe, *map(str, sources),
                   *[f'-I{i}' for i in includes], *deps, '-ldl', '-lpthread', '-lm']
            subprocess.run(cmd, check=True)
            run = subprocess.run([exe, os.path.join(tmp, 'panel.png')], capture_output=True, text=True, timeout=60)
            self.assertEqual(run.returncode, 0, run.stdout + run.stderr)
            self.assertIn('companion_panel: ok', run.stdout)


if __name__ == '__main__':
    unittest.main()
