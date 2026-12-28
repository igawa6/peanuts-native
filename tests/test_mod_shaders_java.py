"""dev.peanuts.mods.ModShaders (the shaders a files mod brings, peanuts-docs/development/android/SHADERS.md "Shaders a mod brings"): which mods of a start still need their shaders
translated (enabled, with files, neither a library nor the answer "none" for this shader version), the DM_VK_SHLIB_MODS line of a start (first mod first), and the
wait's text from the packer's log; and dev.peanuts.companion.CompanionShaders (the shaders a companion changes, the same page), which gives the same answers for a companion.
Plain Java on the JVM (app/src/jvmtest/java/dev/peanuts/mods/ModShadersJvmTest.java); skipped without a JDK. The wiring checks say that the start, the install and the packer
use them as the host and the tools expect."""
import re
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
APP = REPO / 'app/src'
SRC = [APP / 'main/java/dev/peanuts/mods/ModShaders.java', APP / 'main/java/dev/peanuts/mods/ModStore.java', APP / 'main/java/dev/peanuts/companion/CompanionShaders.java']
TEST = APP / 'jvmtest/java/dev/peanuts/mods/ModShadersJvmTest.java'


def read(p): return Path(p).read_text(encoding='utf-8')


@unittest.skipUnless(shutil.which('javac') and shutil.which('java'), 'no JDK')
class Jvm(unittest.TestCase):
    def test_rules(self):
        with tempfile.TemporaryDirectory() as d:
            c = subprocess.run(['javac', '-encoding', 'UTF-8', '-d', d] + [str(s) for s in SRC] + [str(TEST)], capture_output=True, text=True)
            self.assertEqual(c.returncode, 0, c.stderr)
            r = subprocess.run(['java', '-cp', d, 'dev.peanuts.mods.ModShadersJvmTest'], capture_output=True, text=True, timeout=120)
            self.assertEqual(r.returncode, 0, r.stderr)
            self.assertEqual(r.stdout.strip(), 'ok')


class Wiring(unittest.TestCase):
    def test_names_agree(self):
        java = read(SRC[0])
        self.assertIn('ENV = "DM_VK_SHLIB_MODS"', java)
        self.assertIn('getenv("DM_VK_SHLIB_MODS")', read(REPO / 'engine/gfx/vk_android/vka_shader.c'))
        self.assertIn('TOOL = "engine/peanuts/mods/mod_shaders.py"', java)
        self.assertTrue((REPO / 'engine/peanuts/mods/mod_shaders.py').is_file())
        self.assertIn("include 'engine/peanuts/mods/*.py'", read(REPO / 'app/build.gradle'))   # the tool reaches the phone in tools.zip
        tool = read(REPO / 'engine/peanuts/mods/mod_shaders.py')
        self.assertIn("NONE, LIB = 'none', 'dmsh_vk.lib'", tool)
        self.assertIn('NONE = "none"', java); self.assertIn('LIB = "dmsh_vk.lib"', java)

    def test_message_numbers(self):   # the client sends and reads the packer's numbers by value (it is in another source set)
        svc = read(APP / 'ondevice/java/dev/peanuts/app/PackService.java')
        self.assertIn('MSG_MOD_SHADERS = 6, MSG_MOD_SHADERS_DONE = 7, MSG_MOD_SHADERS_STOP = 8', svc)
        ui = read(APP / 'main/java/dev/peanuts/build/ModShadersUi.java')
        self.assertIn('Message.obtain(null, 6)', ui); self.assertIn('m.what != 7', ui); self.assertEqual(ui.count('Message.obtain(null, 8)'), 2)

    def test_hooks(self):
        self.assertIn('ModShadersUi.before(this, g.titleId', read(APP / 'main/java/dev/peanuts/app/MainActivity.java'))
        self.assertIn('ModRuntime.shadersEnv(', read(APP / 'main/java/dev/peanuts/app/GameActivity.java'))
        self.assertIn('ModShadersUi.before(a, s.titleId, s.pack, s.home, false', read(APP / 'main/java/dev/peanuts/settings/ModsSection.java'))
        svc = read(APP / 'ondevice/java/dev/peanuts/app/PackService.java')
        self.assertRegex(svc, r'case MSG_MOD_SHADERS:[^\n]*\n\s+modShaders\(m\);')
        self.assertTrue(re.search(r'\{"DM_NUP_FD", ""\}', svc), 'a job\'s .nup descriptor is not passed to the tool\'s workers')

    def test_companion(self):
        java, tool = read(SRC[2]), read(REPO / 'engine/peanuts/mods/companion_shaders.py')
        self.assertIn('ENV = "PN_COMPANION_SHLIB", TOOL = "engine/peanuts/mods/companion_shaders.py", CHANGES = "dualscreen/shader_changes.json"', java)
        self.assertIn('getenv("PN_COMPANION_SHLIB")', read(REPO / 'engine/gfx/vk_android/vka_shader.c'))
        self.assertIn("CHANGES = 'dualscreen/shader_changes.json'", tool)
        self.assertIn('Companion.shaderChanger(this, new File(g.packDir), g.titleId), gd, true', read(APP / 'main/java/dev/peanuts/app/MainActivity.java'))
        self.assertIn('CompanionShaders.envLine(dev.peanuts.companion.Companion.shaderChanger(this, packDir, id)', read(APP / 'main/java/dev/peanuts/app/GameActivity.java'))
        ui, svc = read(APP / 'main/java/dev/peanuts/build/ModShadersUi.java'), read(APP / 'ondevice/java/dev/peanuts/app/PackService.java')
        for key in ('KEY_COMPANION', 'KEY_GAME'): self.assertIn(f'CompanionShaders.{key}', ui); self.assertIn(f'CompanionShaders.{key}', svc)
        self.assertIn('engine.run(dev.peanuts.companion.CompanionShaders.TOOL', svc)

    def test_the_host_makes_the_keys_again(self):   # every write of the companion runtime is seen, and its tick's end takes the new keys
        rt = read(REPO / 'engine/peanuts/peanuts.c')
        write = rt[rt.index('static int rt_mem_write('):rt.index('static uint8_t *rt_mem_pointer(')]
        self.assertEqual(write.count('nvn_prog_code_written(addr, len);'), write.count('return 1;'))
        self.assertRegex(rt, r'pn_rt_tick\(g_rt\);[^\n]*\n\s+nvn_prog_code_flush\(rt_mem_read\);')


if __name__ == '__main__':
    unittest.main()
