"""The repository's own Markdown stays navigable: every relative link and #anchor resolves (GitHub's heading anchors), every game profile has its note
(dm/games/<id>/README.md) and a row in the games table of dm/games/README.md, the symptom index (docs/agents/symptoms.md) is the one dm/tools/docs_symptoms.py writes from
docs/reference, the patch index (docs/agents/game-patches.md) is the one dm/tools/docs_patches.py writes from the patch files, host tables and profiles, and the entry points stay short: AGENTS.md at most 1,500 words, each numbered guide in docs/agents at most 6,000 (a new finding goes into a game note or a
reference, not into these). Third-party trees are left out. No game files needed."""
import ast
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch
from urllib.parse import unquote

REPO = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO / 'dm/tools'))
import docs_symptoms   # noqa: E402
import docs_patches   # noqa: E402
sys.path.insert(0, str(REPO / 'peanuts/scripts'))   # PEANUTS: upstream docs may link to what Peanuts does not carry (peanuts/scripts/dropped.py, the Switch 2 profiles)
import dropped   # noqa: E402   PEANUTS

SKIP = ('third_party', 'node_modules')
AGENTS_WORDS, GUIDE_WORDS = 1500, 6000


def md_files(root=REPO):
    # tracked and new (not ignored) Markdown files; without git, a walk of the tree
    try:
        out = subprocess.run(['git', 'ls-files', '-co', '--exclude-standard', '*.md'], cwd=root, capture_output=True, text=True, encoding='utf-8', check=True).stdout.split('\n')
        files = [root / p for p in out if p]
    except (OSError, subprocess.CalledProcessError):
        files = [p for p in root.rglob('*.md') if '.git' not in p.relative_to(root).parts]
    return sorted(p for p in files if p.is_file() and not any(s in p.relative_to(root).parts for s in SKIP))


def git_symlinks(root=REPO):   # the files git records as symlinks (mode 120000), as paths under root; none without git
    try: out = subprocess.run(['git', 'ls-files', '-s', '-z'], cwd=root, capture_output=True, check=True).stdout.decode('utf-8', 'replace')
    except (OSError, subprocess.CalledProcessError): return frozenset()
    return frozenset(root / e.split('\t', 1)[1] for e in out.split('\0') if e.startswith('120000 '))


def read(path, symlinks):
    """a Markdown file's text. A file git records as a symlink is read through the link even where the checkout holds the link's target path as plain text
    (Git for Windows' default, core.symlinks false), so its links are checked from the symlink's own folder on every platform, as on Linux and in the tools that
    read the link (the root CLAUDE.md)"""
    for _ in range(40):   # a chain of links; a cycle stops at the limit, as the OS's ELOOP does
        if path not in symlinks or path.is_symlink(): break
        path = Path(os.path.normpath(path.parent / path.read_text(encoding='utf-8').strip()))   # normpath, not resolve: a real link further on is the OS's to follow
        if not path.exists(): return ''   # a dangling link: Linux skips it (md_files keeps files only), so no links to check here either
    return path.read_text(encoding='utf-8', errors='replace')


ANCHORS = {}


def anchors(path, symlinks=frozenset()):   # the anchors GitHub gives the headings of a Markdown file (repeated headings get -1, -2, …)
    if path not in ANCHORS:
        seen, out, fence = {}, set(), False
        for line in read(path, symlinks).split('\n'):
            if line.startswith('```'): fence = not fence
            if fence: continue
            m = re.match(r'#{1,6}\s+(.*?)\s*#*$', line)
            if not m: continue
            s = docs_symptoms.slug(m.group(1)); n = seen.get(s, 0); seen[s] = n + 1
            out.add(s if n == 0 else f'{s}-{n}')
        ANCHORS[path] = out
    return ANCHORS[path]


def links(path, symlinks=frozenset()):   # (line number, target) of every inline link outside code
    text = re.sub(r'```.*?```', lambda m: '\n' * m.group(0).count('\n'), read(path, symlinks), flags=re.S)
    for n, line in enumerate(text.split('\n'), 1):
        line = re.sub(r'`[^`]*`', '', line)
        for m in re.finditer(r'\]\(([^)\s]+)(?:\s+"[^"]*")?\)', line):
            yield n, m.group(1).strip('<>')


def broken_links(root=REPO):   # every relative link or #anchor in root's Markdown that does not resolve, as "<file>:<line>: <target> (why)"
    bad, symlinks = [], git_symlinks(root)
    for p in md_files(root):
        for n, t in links(p, symlinks):
            if re.match(r'[a-z][a-z0-9+.-]*:', t, re.I): continue   # http:, https:, mailto:
            file, _, anchor = t.partition('#')
            dest = (p.parent / unquote(file)).resolve() if file else p
            where = f'{p.relative_to(root).as_posix()}:{n}: {t}'
            if not dest.exists() and dropped.dropped(dest): continue   # PEANUTS: a link into a dropped Switch 2 profile or hook (upstream's note, left as it is)
            if not dest.exists(): bad.append(f'{where} (no such file)'); continue
            if anchor and dest.suffix == '.md' and unquote(anchor).lower() not in anchors(dest, symlinks): bad.append(f'{where} (no such heading)')
    return bad


def git(root, *args, **kw):   # git in a test's own folder: a GIT_DIR or GIT_WORK_TREE of the caller's must not send it to the real repository
    env = {k: v for k, v in os.environ.items() if not k.startswith('GIT_')}
    return subprocess.run(['git', '-c', 'core.hooksPath=/dev/null', *args], cwd=root, env=env, capture_output=True, check=True, **kw)


class Links(unittest.TestCase):
    def test_relative_links_and_anchors_resolve(self):
        bad = broken_links()
        self.assertEqual(bad, [], '\n'.join(bad))

    def test_a_symlinks_links_are_checked_from_its_own_folder(self):
        # the root CLAUDE.md is a symlink to peanuts/docs/AGENTS.md: a link that is right from peanuts/docs points out of the repository from the root. Linux
        # checks out the symlink, Git for Windows a text file with the target's path; both must report it
        for mode in ('false', 'true'):
            with self.subTest(**{'core.symlinks': mode}), tempfile.TemporaryDirectory() as folder:
                root = Path(folder) / 'repo'
                (root / 'docs').mkdir(parents=True)
                (root / 'README.md').write_text('# Home\n', encoding='utf-8')
                (root / 'docs/AGENTS.md').write_text('# Agents\n\nSee [the home page](../README.md) and [this page](#agents).\n', encoding='utf-8')
                git(root, 'init', '-q')
                git(root, 'add', 'README.md', 'docs/AGENTS.md')
                blob = git(root, 'hash-object', '-w', '--stdin', input=b'docs/AGENTS.md').stdout.decode().strip()
                git(root, 'update-index', '--add', '--cacheinfo', f'120000,{blob},CLAUDE.md')
                try: git(root, '-c', f'core.symlinks={mode}', 'checkout', '--', 'CLAUDE.md')
                except subprocess.CalledProcessError: self.skipTest('no symlinks here (Windows without Developer Mode)')
                if mode == 'true' and not (root / 'CLAUDE.md').is_symlink(): self.skipTest('git made no symlink here')
                self.assertEqual(broken_links(root), ['CLAUDE.md:3: ../README.md (no such file)'])
                (root / 'docs/AGENTS.md').write_text('# Agents\n\nSee `../README.md` and [this page](#agents).\n', encoding='utf-8')   # a code path, as the fix in AGENTS.md
                ANCHORS.clear()
                self.assertEqual(broken_links(root), [])


class GameNotes(unittest.TestCase):
    def test_every_profile_has_a_note_and_a_row(self):
        games = REPO / 'dm/games'
        profiles = sorted(d.name for d in games.iterdir() if (d / 'game.tsv').is_file())
        rows = set(re.findall(r'^\| \[[^\]]+\]\(([0-9A-F]{16})/README\.md\) \| `([0-9A-F]{16})`', (games / 'README.md').read_text(encoding='utf-8'), re.M))
        self.assertTrue(profiles)
        for g in profiles:
            self.assertTrue((games / g / 'README.md').is_file(), f'dm/games/{g} has no README.md (its game note)')
            self.assertIn((g, g), rows, f'dm/games/{g} has no row in the games table of dm/games/README.md')
        for g, _ in rows:
            if dropped.dropped_title(g): continue   # PEANUTS: upstream's table keeps its Switch 2 rows; Peanuts does not carry those profiles
            self.assertIn(g, profiles, f'the games table lists {g}, which has no profile')


class SymptomIndex(unittest.TestCase):
    def test_index_is_current(self):
        self.assertEqual(docs_symptoms.OUT.read_text(encoding='utf-8'), docs_symptoms.index(), 'docs/agents/symptoms.md is out of date: run dm/tools/docs_symptoms.py')


class PatchIndex(unittest.TestCase):
    def test_index_is_current(self):
        self.assertEqual(docs_patches.OUT.read_text(encoding='utf-8'), docs_patches.page(), 'docs/agents/game-patches.md is out of date: run dm/tools/docs_patches.py')


class Length(unittest.TestCase):
    def test_entry_points_stay_short(self):
        words = lambda p: len(p.read_text(encoding='utf-8').split())
        self.assertLessEqual(words(REPO / 'AGENTS.md'), AGENTS_WORDS, 'AGENTS.md: put game facts in the game note, mechanisms in docs/reference')
        for p in sorted((REPO / 'docs/agents').glob('0*.md')):
            self.assertLessEqual(words(p), GUIDE_WORDS, f'{p.relative_to(REPO)}: put findings in docs/reference or the game notes')

    def test_agents_states_no_game_count(self):   # a count there was edited by most commits that touched the file, and conflicted between pull requests; the games table is the count
        count = re.search(r'\b(\d+|(?:twenty|thirty|forty|fifty|sixty|seventy|eighty|ninety|one hundred)(?:-\w+)?)\s+(?:\w+\s+)?games\b', (REPO / 'AGENTS.md').read_text(encoding='utf-8'), re.I)
        self.assertIsNone(count, f'AGENTS.md: {count and count.group(0)!r}: say "the games in the games table" instead of a number')


# The tools that write the generated docs and tables, and the checks of them that pr_checks.sh runs. Python's default text encoding is the locale's (cp1252 on a
# Western Windows, UTF-8 on Linux CI) until Python 3.15, so each read and write names UTF-8, and each write LF (the files are kept byte for byte: .gitattributes)
TEXT_TOOLS = ('dm/tools/docs_patches.py', 'dm/tools/docs_symptoms.py', 'dm/tools/env_switches.py', 'dm/tools/advanced_switches.py')
TEXT_TESTS = ('dm/tools/tests/test_docs.py', 'dm/tools/tests/test_env_switches.py', 'dm/tools/tests/test_advanced_settings.py')
CHECKS = (['dm/tools/docs_patches.py', '--check'], ['dm/tools/docs_symptoms.py', '--check'])   # the indexes this file checks; the slower checks are held by the first test


class TextEncoding(unittest.TestCase):
    def test_tools_name_their_encoding_and_line_ends(self):
        bad = []
        for rel in TEXT_TOOLS + TEXT_TESTS:
            for node in ast.walk(ast.parse((REPO / rel).read_text(encoding='utf-8'))):
                if not isinstance(node, ast.Call): continue
                name = node.func.attr if isinstance(node.func, ast.Attribute) else getattr(node.func, 'id', '')
                kw = {k.arg for k in node.keywords}
                pos = 0 if isinstance(node.func, ast.Attribute) else 1   # Path.open(mode) or open(file, mode)
                mode = next((k.value for k in node.keywords if k.arg == 'mode'), node.args[pos] if name == 'open' and len(node.args) > pos else None)
                binary = isinstance(mode, ast.Constant) and 'b' in str(mode.value)
                text = any(k.arg in ('text', 'universal_newlines') and not (isinstance(k.value, ast.Constant) and k.value.value is False) for k in node.keywords)
                if (name in ('read_text', 'write_text') or name == 'open' and not binary or text) and 'encoding' not in kw:
                    bad.append(f'{rel}:{node.lineno}: {name}() without encoding=')
                if name == 'write_text' and rel in TEXT_TOOLS and 'newline' not in kw:
                    bad.append(f"{rel}:{node.lineno}: write_text() without newline='\\n'")
        self.assertEqual(bad, [], '\n'.join(bad))

    def test_checks_give_the_same_verdict_without_utf8(self):
        # the locale's encoding as on Windows: cp1252 there, ASCII on Linux (the C locale, neither coerced to UTF-8 nor in UTF-8 mode)
        env = {**os.environ, 'PYTHONUTF8': '0', 'PYTHONCOERCECLOCALE': '0', 'LC_ALL': 'C', 'PYTHONIOENCODING': 'utf-8'}
        for args in CHECKS:
            with self.subTest(args[0]):
                r = subprocess.run([sys.executable, '-X', 'utf8=0', *args], cwd=REPO, env=env, capture_output=True)
                if r.returncode == 0: continue
                u = subprocess.run([sys.executable, '-X', 'utf8', *args], cwd=REPO, capture_output=True)   # failing in UTF-8 too is the check's own verdict
                self.assertNotEqual(u.returncode, 0, f'{" ".join(args)} fails only outside UTF-8:\n' + (r.stdout + r.stderr).decode('utf-8', 'replace')[-1500:])


if __name__ == '__main__':
    unittest.main()
