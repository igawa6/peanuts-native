"""The line under the count of the Preparing shaders screen (dev.peanuts.ui.PrepareCover). One screen stands over both things a start can wait for
(engine/gfx/vk_android/vka_pso.c vka_pso_prepare_launch): the shader parts of the game's programs, once per driver and minutes for a large game (pp_prepare),
and the pipelines the runs before used, at every start from the second on while Learn shaders while playing is on, its default (sw_wait_hot). So the line
must not promise that it happens once (#3840), and the players' pages quote the line as the app shows it."""
import re
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
JAVA = REPO / 'app/src/main/java/dev/peanuts'
PAGES = REPO / 'peanuts-docs/players/troubleshooting'


def line():
    """the English resource shown under the count and the driver's name"""
    resources = ET.parse(REPO / 'app/src/main/res/values/ui_home.xml').getroot()
    found = [item.text for item in resources.findall('string') if item.attrib.get('name') == 'home_this_happens_once_for_each_graphics']
    assert len(found) == 1, found
    return found[0]


class Line(unittest.TestCase):
    def test_it_holds_at_every_start(self):
        prefs = (JAVA / 'PeanutsPrefs.java').read_text(encoding='utf-8')
        cover = (JAVA / 'ui/PrepareCover.java').read_text(encoding='utf-8')
        self.assertIn('PUi.small(a, ui(a, R.string.home_this_happens_once_for_each_graphics))', cover)
        self.assertIn('getBoolean("learn_shaders", true)', prefs, 'on by default: the screen comes at every start from the second on')
        self.assertNotRegex(line(), r'(?i)\bonce\b|right away|only the first', 'it comes again at the next start')
        self.assertRegex(line(), r'(?i)\bfirst time\b.*\bdriver\b.*\blongest\b.*\bafter that\b.*\bshort\b', 'the long wait is the first one with a driver')

    def test_the_players_pages_quote_it(self):
        for name in ('start-and-crashes.md', 'graphics.md'):
            text = (PAGES / name).read_text(encoding='utf-8')
            self.assertTrue('"' + line() + '"' in text, name + ': not the line the app shows')   # (assertIn would print the page)


if __name__ == '__main__':
    unittest.main()
