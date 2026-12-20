"""Sunshine's offline HTML page, the launcher side without Android: WebPauseProtocol (and PadMap) on a JVM. The page is games/010049900F546002's launcher_pause_menu.htdocs
(nn::web): the callback URL that ends it, the HtmlDocument file boundary the WebView may serve, the Switch buttons as its DOM keys and virtual gamepad, and the messages
held until the shim is ready. The JVM part is skipped without a JDK."""
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
JAVA = REPO / 'app/src/main/java/dev/peanuts/app'
SRC = [JAVA / 'PadMap.java', JAVA / 'WebPauseProtocol.java']
TEST = REPO / 'app/src/jvmtest/java/dev/peanuts/app/WebPauseJvmTest.java'


@unittest.skipUnless(shutil.which('javac') and shutil.which('java'), 'no JDK')
class WebPauseJvm(unittest.TestCase):
    def test_jvm(self):
        with tempfile.TemporaryDirectory() as d:
            subprocess.run(['javac', '-Xlint:all', '-Werror', '-encoding', 'UTF-8', '-d', d, *map(str, SRC), str(TEST)], check=True, capture_output=True, text=True)
            r = subprocess.run(['java', '-cp', d, 'dev.peanuts.app.WebPauseJvmTest'], capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stderr)
            self.assertEqual(r.stdout.strip(), 'ok')


if __name__ == '__main__':
    unittest.main()
