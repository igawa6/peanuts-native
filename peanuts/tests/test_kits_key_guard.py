"""kits-key.yml: a pull request that changes the kits' signing key fails and is closed, unless igawa6 or davdxpx opened it."""
import os
import shutil
import subprocess
import tempfile
import textwrap
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
KEY = 'peanuts/kits/signing-key.pub'
with open(os.path.join(ROOT, '.github', 'workflows', 'kits-key.yml'), encoding='utf-8') as f:
    YML = f.read()
SCRIPT = textwrap.dedent(YML.split('        run: |\n', 1)[1])
BASH = shutil.which('bash')   # the full path: Windows would start WSL's bash for the bare name
GH = '#!/bin/sh\ncase "$1" in api) cat "$NAMES" ;; *) echo "$*" >> "$CALLS" ;; esac\n'


@unittest.skipUnless(BASH, 'needs bash')
class KeyGuard(unittest.TestCase):
    def run_guard(self, author, names, event='pull_request_target', files=None):
        d = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, d, ignore_errors=True)
        for name, text in (('gh', GH), ('names', ''.join(n + '\n' for n in names)), ('calls', ''), ('guard.sh', SCRIPT)):
            with open(os.path.join(d, name), 'w', encoding='utf-8', newline='\n') as f:
                f.write(text)
        os.chmod(os.path.join(d, 'gh'), 0o755)
        env = dict(os.environ, AUTHOR=author, FILES=str(len(names) if files is None else files), EVENT=event, REPO='o/r', PR='7', GH_TOKEN='x',
                   NAMES='names', CALLS='calls')
        r = subprocess.run([BASH, '-c', 'export PATH="$PWD:$PATH"; . ./guard.sh'], cwd=d, env=env, capture_output=True, text=True)
        with open(os.path.join(d, 'calls'), encoding='utf-8') as f:
            return r.returncode, f.read()

    def test_owners(self):
        for who in ('igawa6', 'davdxpx'):
            self.assertEqual(self.run_guard(who, [KEY]), (0, ''), who)

    def test_contributor(self):
        for name in (KEY, KEY.upper(), '.github/workflows/kits-key.yml', '.github/CODEOWNERS'):
            code, calls = self.run_guard('someone', ['README.md', name])
            self.assertEqual(code, 1, name)
            self.assertTrue(calls.startswith('pr close 7 --repo o/r'), (name, calls))

    def test_other_files(self):
        self.assertEqual(self.run_guard('someone', ['README.md', 'peanuts/kits/history.tsv', KEY + '.md', 'x/' + KEY]), (0, ''))

    def test_lookalike_login(self):
        for who in ('igawa66', 'xdavdxpx', 'davdxpx-bot', ''):
            self.assertEqual(self.run_guard(who, [KEY])[0], 1, who)

    def test_fork_token_cannot_close(self):
        self.assertEqual(self.run_guard('someone', [KEY], event='pull_request'), (1, ''))

    def test_too_many_files(self):
        self.assertEqual(self.run_guard('someone', ['README.md'], files=3001), (1, ''))

    def test_nothing_of_the_pull_request_runs(self):
        self.assertNotIn('uses:', YML, 'no checkout: pull_request_target has a token that may write')
        self.assertNotIn('${{', SCRIPT, 'values reach the script as environment variables only')
        self.assertIn('permissions: {}', YML)


if __name__ == '__main__':
    unittest.main()
