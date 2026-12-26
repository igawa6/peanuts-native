"""check-publish.sh's base: upstream/android (the maintainer's clone), else upstream/main (a contributor's), else a message."""
import os
import shutil
import subprocess
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SCRIPT = os.path.join(ROOT, 'scripts', 'check-publish.sh')
# Every git and sh call here gets this environment: no GIT_* variable, so an inherited GIT_DIR or GIT_WORK_TREE (a hook, a tool) cannot point
# it at the real repository, and the test identity per call instead of `git config`, which would land in that repository's config.
GIT_ENV = {k: v for k, v in os.environ.items() if not k.startswith('GIT_')}
GIT_ENV.update(GIT_AUTHOR_NAME='Tester', GIT_AUTHOR_EMAIL='tester@example.org', GIT_COMMITTER_NAME='Tester', GIT_COMMITTER_EMAIL='tester@example.org')


@unittest.skipUnless(shutil.which('git') and shutil.which('sh'), 'needs git and sh')
class Base(unittest.TestCase):
    def setUp(self):
        self.repo = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.repo, ignore_errors=True)
        self.git('init', '-q')
        os.makedirs(os.path.join(self.repo, 'scripts'))
        shutil.copy(SCRIPT, os.path.join(self.repo, 'scripts', 'check-publish.sh'))
        self.commit('base.txt', 'upstream')
        self.base = self.git('rev-parse', 'HEAD')
        self.commit('mine.txt', 'a contributor')

    def git(self, *a):
        return subprocess.run(['git', *a], cwd=self.repo, env=GIT_ENV, check=True, capture_output=True, text=True).stdout.strip()

    def commit(self, name, text):
        with open(os.path.join(self.repo, name), 'w', encoding='utf-8') as f:
            f.write(text + '\n')
        self.git('add', '-A')
        self.git('commit', '-q', '-m', name)

    def check(self, since=None):
        command = ['sh', 'scripts/check-publish.sh']
        if since:
            command.append(since)
        return subprocess.run(command, cwd=self.repo, env=GIT_ENV, capture_output=True, text=True)

    def test_upstream_main(self):
        self.git('update-ref', 'refs/remotes/upstream/main', self.base)
        r = self.check()
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn(self.base, r.stdout)

    def test_upstream_android_first(self):
        self.git('update-ref', 'refs/remotes/upstream/main', 'HEAD')
        self.git('update-ref', 'refs/remotes/upstream/android', self.base)
        r = self.check()
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn(self.base, r.stdout)

    def test_neither(self):
        r = self.check()
        self.assertEqual(r.returncode, 1)
        self.assertIn('neither upstream/android nor upstream/main', r.stdout)

    def test_lowercase_android_users_package_is_not_a_macos_home(self):
        self.commit('source.java', 'package dev.peanuts.users; // /app/src/main/java/dev/peanuts/users/ProfileButton.java')
        r = self.check(self.base)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn('check-publish: clean', r.stdout)

    def test_macos_home_path_is_still_rejected(self):
        home_path = '/' + 'Users' + '/' + 'sample' + '/Documents'
        self.commit('source.java', 'Path home = "' + home_path + '";')
        r = self.check(self.base)
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
        self.assertIn('private data in changed files', r.stdout)

    def test_android_storage_alias_is_not_a_private_mount(self):
        self.commit('source.java', 'String root = "/mnt/sdcard/ROMs";')
        r = self.check(self.base)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def test_android_alias_does_not_hide_a_private_mount(self):
        local_mount = '/mnt/' + 'sd' + '/private'
        self.commit('source.java', 'String[] roots = {"/mnt/sdcard", "' + local_mount + '"};')
        r = self.check(self.base)
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
        self.assertIn('private data in changed files', r.stdout)


if __name__ == '__main__':
    unittest.main()
