"""scripts/pack_android.py: program 0 builds pass DLC RomFS directories to pack_shaders too (not only a.program > 0)."""
import ast
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
PACK_ANDROID = REPO / 'scripts' / 'pack_android.py'


class PackDlcShaders(unittest.TestCase):
    def test_program_zero_passes_dlc_to_pack_shaders(self):
        tree = ast.parse(PACK_ANDROID.read_text(encoding='utf-8'), filename=str(PACK_ANDROID))
        calls = [
            node for node in ast.walk(tree)
            if isinstance(node, ast.Call)
            and isinstance(node.func, ast.Name)
            and node.func.id == 'pack_shaders'
        ]
        self.assertEqual(len(calls), 1, 'expected one pack_shaders() call in pack_android.py')
        call = calls[0]
        self.assertGreaterEqual(len(call.args), 7, 'expected aoc argument in pack_shaders() call')
        aoc_arg = call.args[6]
        self.assertNotIsInstance(aoc_arg, ast.IfExp, 'aoc argument must not skip DLC when a.program is 0')
        self.assertEqual(ast.unparse(aoc_arg), 'list(dlc.values())')


if __name__ == '__main__':
    unittest.main()
