"""Run the Android frame-generation pacing unit test on Linux CI."""
from pathlib import Path
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[2]

class FrameGeneration(unittest.TestCase):
    def test_pacer(self):
        with tempfile.TemporaryDirectory() as td:
            exe = Path(td) / "fgpace"
            subprocess.run(["cc", "-std=c11", "-O2", "-Wall", "-Werror", "-Wno-unused-function",
                            str(ROOT / "dm/host/tests/t_android_fgpace.c"),
                            str(ROOT / "dm/gfx/vk_android/lsfg/lsfg_pacer.c"), "-lm", "-o", str(exe)], check=True)
            subprocess.run([str(exe)], check=True)

if __name__ == "__main__":
    unittest.main()
