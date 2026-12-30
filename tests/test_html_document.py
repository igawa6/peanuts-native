#!/usr/bin/env python3
"""The game's own HTML pages for a start (HtmlDocument.java) and a mod's manual_html (ModImporter, ModStore), on the JVM: app/src/jvmtest's HtmlDocumentJvmTest; and what
the pages find of the console's browser (assets/offline-page.js), in Node with a stand-in for the page. No game data. Skipped without a JDK, or without Node."""
import json
import re
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
JAVA, TEST = REPO / 'app/src/main/java/dev/peanuts', REPO / 'app/src/jvmtest/java/dev/peanuts'
STUB = """package dev.peanuts.app;
public final class BuildConfig {
    public static final String NX_PROFILES = "", NX_DMSH_VK_CHAIN = "", NX_DMSH_VK_ABI = "", NX_DMSH_VK_ABI_COMPAT = "";
}
"""


@unittest.skipUnless(shutil.which('javac') and shutil.which('java'), 'no JDK')
class HtmlDocumentJvm(unittest.TestCase):
    def test_jvm(self):
        with tempfile.TemporaryDirectory() as t:
            t = Path(t)
            (t / 'stub/dev/peanuts/app').mkdir(parents=True); (t / 'stub/dev/peanuts/app/BuildConfig.java').write_text(STUB, encoding='utf-8')
            r = subprocess.run(['javac', '-encoding', 'UTF-8', '-nowarn', '-d', str(t / 'classes'), '-sourcepath', f'{t / "stub"}:{REPO / "app/src/main/java"}',
                                str(JAVA / 'app/HtmlDocument.java'), str(TEST / 'app/HtmlDocumentJvmTest.java')], capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stderr[-3000:])
            r = subprocess.run(['java', '-cp', str(t / 'classes'), 'dev.peanuts.app.HtmlDocumentJvmTest', str(t / 'work')], capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr[-3000:])


# A page as far as offline-page.js uses one: elements that keep their children, the addresses the page goes to
PAGE = """
const fs = require('fs'), vm = require('vm');
let went = [], links = [];
const el = () => ({kids: [], style: {}, attrs: {}, on: {}, text: '', get textContent() { return this.text + this.kids.map(k => k.textContent).join(''); }, set textContent(v) { this.text = v; this.kids = []; },
  appendChild(k) { this.kids.push(k); return k; }, setAttribute(k, v) { this.attrs[k] = v; }, addEventListener(t, f) { this.on[t] = f; }});
const root = el(), on = {};
const g = {addEventListener: (t, f) => (on[t] = on[t] || []).push(f), dispatchEvent: e => (on[e.type] || []).forEach(f => f(e)), scrollBy: (x, y) => went.push('scroll ' + y), Math, Object, Array,
  document: {body: el(), documentElement: root, createElement: el, createTextNode: t => ({textContent: t}), querySelectorAll: () => links}};
g.window = g; Object.defineProperty(g, 'location', {value: {set href(v) { went.push(v); }}});
vm.createContext(g); vm.runInContext(fs.readFileSync(process.argv[1], 'utf8'), g);
const bar = () => { const b = root.kids.find(k => k.id === '__pnbar'); return b ? b.kids.map(k => k.textContent).join(' ') : ''; };
const link = () => ({clicks: 0, click() { this.clicks++; }, closest: () => null, offsetParent: {}, style: {}, classList: {toggle() {}}, focus() {}, scrollIntoView() {}});
const out = {};
"""


@unittest.skipUnless(shutil.which('node'), 'no Node')
class OfflinePageJs(unittest.TestCase):
    def run_js(self, body):
        r = subprocess.run(['node', '-e', PAGE + body + '\nconsole.log(JSON.stringify(out));', str(REPO / 'app/src/main/assets/offline-page.js')], capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stderr[-3000:])
        return json.loads(r.stdout)

    def test_a_page_with_a_footer(self):   # Ni no Kuni's agreement
        o = self.run_js("""let n = 0; g.nx.footer.setAssign('A', 'Accept', () => n++); g.dispatchEvent({type: 'load'}); out.bar = bar();
            g.__pn.key('A'); out.accepted = n; g.__pn.move(1); g.__pn.key('B'); g.nx.endApplet(); out.went = went;""")
        self.assertEqual((o['bar'], o['accepted']), ('BBack AAccept', 1))
        self.assertEqual(o['went'], ['scroll 150', 'https://end.peanuts.invalid/back', 'https://end.peanuts.invalid/applet'])

    def test_a_page_of_links(self):   # Ni no Kuni's save list
        o = self.run_js("""links = [link(), link()]; g.dispatchEvent({type: 'load'}); out.bar = bar(); g.__pn.move(1); g.__pn.move(1); g.__pn.key('A'); g.__pn.move(-1); g.__pn.key('A');
            out.clicks = links.map(l => l.clicks);""")
        self.assertEqual((o['bar'], o['clicks']), ('BBack AOK', [1, 1]))


class Page(unittest.TestCase):
    PAGE = (JAVA / 'app/OfflinePage.java').read_text(encoding='utf-8')

    def test_where_the_script_goes(self):   # after a byte order mark and the document type: before them the page would be laid out as one without a type
        start = re.compile(json.loads(re.search(r'START = Pattern\.compile\(("[^"]*")', self.PAGE).group(1)), re.I)   # a Java string of these characters reads as JSON's
        for page, at in (('<!DOCTYPE html>\n<meta>', 15), ('\u00ef\u00bb\u00bf<!DOCTYPE html>\n<meta>', 18), ('\r\n <!doctype html PUBLIC "x">\n', 29), ('<html><head>', 0), ('\u00ef\u00bb\u00bf<html>', 3)):
            with self.subTest(page[:12]): self.assertEqual(start.match(page).end(), at)

    def test_the_game_outlives_the_pages_process(self):   # unanswered, Android ends the whole app when the WebView's own process dies
        gone = re.search(r'public boolean onRenderProcessGone\(.*?\n        }\n', self.PAGE, re.S).group(0)
        self.assertIn('finish(r, BACK)', gone); self.assertIn('return true;', gone)
        self.assertLess(gone.index('r.web = null'), gone.index('finish('))   # close() must not touch a WebView whose process is gone

    def test_back_ends_a_page_without_our_script(self):   # an empty 404, a picture, a script that hangs: the game waits in ask() until the page ends
        back = re.search(r'private void back\(\) {.*?\n        }\n', self.PAGE, re.S).group(0)
        self.assertIn('finish(r, BACK)', back); self.assertIn('UI.postDelayed(end, 2000)', back)
        self.assertIn('if ("B".equals(b)) back();', self.PAGE)
        script = json.loads(re.search(r'evaluateJavascript\(("[^"]*")', back).group(1))
        if not shutil.which('node'): self.skipTest('no Node')
        for page, answer in (('undefined', '0'), ("{key: k => { if (k !== 'B') throw k; }}", '1')):   # what WebView gives the callback
            r = subprocess.run(['node', '-e', f'globalThis.window = globalThis; window.__pn = {page}; console.log(JSON.stringify(eval({json.dumps(script)})))'], capture_output=True, text=True)
            with self.subTest(page): self.assertEqual(r.stdout.strip(), answer, r.stderr)
        self.assertIn('if (!"1".equals(v)) end.run()', back)

    def test_x_and_y_reach_the_page(self):   # the footer draws them for a page that gives them a job
        self.assertIn('InGamePanel.button(screen, e.getDeviceId(), k)', self.PAGE)
        names = re.search(r'SWITCH = \{([^}]*)}', (JAVA / 'app/PadMap.java').read_text(encoding='utf-8')).group(1).replace('"', '').split(', ')
        self.assertEqual((names[2], names[3]), ('X', 'Y')); self.assertIn('return t == 2 ? "X" : t == 3 ? "Y" : null;', self.PAGE)

    def test_a_game_file_without_pages_is_told(self):
        self.assertIn('if (root == null) UI.post(OfflinePage::noDocument);', self.PAGE)

    def test_the_page_can_ask_nothing_outside_the_document(self):
        policy = re.search(r'POLICY = "([^"]*)"', self.PAGE).group(1).split()
        self.assertEqual(policy[:2], ['default-src', "'self'"])
        self.assertFalse([x for x in policy[2:] if x not in ('data:', 'blob:', "'unsafe-inline'", "'unsafe-eval'")])
        self.assertIn('Map.of("Content-Security-Policy", POLICY)', self.PAGE)

class OnlyForAGameThatNeedsThem(unittest.TestCase):
    def test_the_host_answers_as_before_without_the_switch(self):   # BioShock Infinite waits for exit reason 4
        c = (REPO / 'engine/host/hle_offline.c').read_text(encoding='utf-8'); c = c[c.index('HLE_FORCE_BIG("_ZN2nn3web19ShowOfflineHtmlPage'):]
        self.assertRegex(c, r'getenv\("DM_HTML_PAGES"\);\n    if \(on && atoi\(on\)')
        self.assertRegex(c, r'\n    if \(rv\) \*\(uint32_t \*\)rv = 4;')
        self.assertIsNone(re.search(r'ShowOfflineHtmlPage.*DM_HTML_PAGES=1|"DM_HTML_PAGES=', (JAVA / 'app/GameActivity.java').read_text(encoding='utf-8')))   # the launcher never turns it on by itself


if __name__ == '__main__': unittest.main()
