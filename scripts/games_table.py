#!/usr/bin/env python3
"""The games table in games/README.md ("Games"): one row per profile, written from each game's own files, so a new game never edits the shared
README and two new-game pull requests never meet in it.

A row's cells come from:
- Game: the profile's name (game.tsv `name`), linked to the game's note; the note's `name=` replaces it;
- Title ID: the profile folder's name;
- Build: the display versions of game.tsv's `build` rows, in file order, the base game's (`v0`) marked "(base)" and a build without a display
  version shown by its version number; the note's `build=` replaces it;
- SDK, Engine: the note's `sdk=` and `engine=`, which every note has;
- Graphics: `NVN`, or the note's `graphics=`; the note's `comment=` adds an HTML comment after it.
A link in a field to a section of the note is written as in the note, `[text](#section)`; the table links it to the note.

Those fields are one line of the game's note (games/<title ID>/README.md), under its title, never shown:

    <!-- games table row: sdk=11.4.3 | engine=Vanillaware's engine -->

The rows are sorted by name as players read it (accents and case ignored, as on the Supported games page), then by title ID. The script writes
the table between its markers in games/README.md; the text around it is written by hand.

    python3 scripts/games_table.py                     # write the table
    python3 scripts/games_table.py --adopt             # first: a note without its row line gets one from the game's hand-written row in the
                                                       # table (a pull request from before this script, merged with its row), then write the table
    python3 scripts/games_table.py --check             # exit 1 when the table differs from what this script writes, or a note has no good row line
    python3 scripts/games_table.py --check-pr <base>   # a pull request's check (scripts/pr_checks.sh, pr_ready.py): every note has a good row line,
                                                       # and the table is the one at the merge-base with <base> (not edited) or the one this script writes

A pull request that adds or changes a game leaves the table alone: a maintainer runs this script on dev (.github/workflows/tables.yml says when it is
behind). Standard library only.
"""
from pathlib import Path
import re
import subprocess
import sys
import unicodedata

ROOT = Path(__file__).resolve().parents[1]
README = 'games/README.md'
BEGIN = ('<!-- games table: written by scripts/games_table.py from each game\'s game.tsv and the "games table row" line of its note; '
         'do not edit it, change the note or the profile -->')
END = '<!-- end of games table -->'
HEAD = ['| Game | Title ID | Build | SDK | Engine | Graphics |', '|---|---|---|---|---|---|']
LINE = re.compile(r'^<!-- games table row: (.*) -->[ \t]*$', re.M)
FIELDS = ('name', 'build', 'sdk', 'engine', 'graphics', 'comment')
REQUIRED = ('sdk', 'engine')
TITLE = re.compile(r'[0-9A-F]{16}')


def note_fields(text):
    """The games table row line of a note as ({field: value}, None), or (None, what is wrong with it)"""
    found = LINE.findall(text)
    if not found:
        return None, 'no "<!-- games table row: sdk=<version> | engine=<engine> -->" line'
    if len(found) > 1:
        return None, f'{len(found)} "games table row" lines; a note has one'
    out = {}
    for cell in found[0].split(' | '):
        key, eq, value = cell.partition('=')
        key, value = key.strip(), value.strip()
        if not eq or key not in FIELDS:
            return None, f'"{cell.strip()}" in its games table row line: each field is <name>=<value>, the names {", ".join(FIELDS)}'
        if key in out:
            return None, f'{key} twice in its games table row line'
        if not value or '|' in value or '-->' in value:
            return None, f'{key} in its games table row line: a value is not empty and has no "|" or "-->"'
        out[key] = value
    missing = [k for k in REQUIRED if k not in out]
    if missing:
        return None, f'no {" and no ".join(missing)} in its games table row line'
    return out, None


def profile(path):
    """game.tsv's name and build rows: (name, [(version, display)])"""
    name, builds = None, []
    for line in path.read_text(encoding='utf-8').splitlines():
        if not line or line.startswith('#'):
            continue
        c = line.split('\t')
        if c[0] == 'name' and len(c) > 1 and name is None:
            name = c[1].strip()
        elif c[0] == 'build' and len(c) > 1:
            builds.append((c[1].strip(), c[2].strip() if len(c) > 2 else ''))
    return name, builds


def build_cell(builds):
    """The Build cell from the build rows: display versions in file order, the base game's marked"""
    out = []
    for version, shown in builds:
        cell = shown if shown and shown != '?' else version
        out.append(f'{cell} (base)' if version == 'v0' else cell)
    return ', '.join(out)


def sort_key(name):
    return unicodedata.normalize('NFKD', name).encode('ascii', 'ignore').decode().casefold()


def rows(root=ROOT):
    """(the table's lines, [problems]); a profile with a problem has no row"""
    games, problems = [], []
    for tsv in sorted((root / 'games').glob('*/game.tsv')):
        tid = tsv.parent.name
        if not TITLE.fullmatch(tid):
            continue
        note = tsv.parent / 'README.md'
        if not note.is_file():
            problems.append(f'games/{tid}: no note (README.md)')
            continue
        fields, why = note_fields(note.read_text(encoding='utf-8'))
        if why:
            problems.append(f'games/{tid}/README.md: {why}')
            continue
        name, builds = profile(tsv)
        name = fields.get('name', name)
        build = fields.get('build', build_cell(builds))
        if not name or not build:
            problems.append(f'games/{tid}: no {"name" if not name else "build"} row in game.tsv and no {"name" if not name else "build"}= in its note\'s games table row line')
            continue
        graphics = fields.get('graphics', 'NVN') + (f' <!-- {fields["comment"]} -->' if 'comment' in fields else '')
        cells = [f'[{name}]({tid}/README.md)', f'`{tid}`', build, fields['sdk'], fields['engine'], graphics]
        cells[2:] = [c.replace('](#', f']({tid}/README.md#') for c in cells[2:]]   # a link to a section of the note, from the table's folder
        games.append((sort_key(name), tid, '| ' + ' | '.join(cells) + ' |'))
    games.sort()
    return HEAD + [g[2] for g in games] + [''], problems   # a blank line ends the table before the end marker


def region(text):
    """The lines between the markers, or None without both markers in order"""
    lines = text.split('\n')
    try:
        b = lines.index(BEGIN)
        e = lines.index(END, b + 1)
    except ValueError:
        return None
    return lines[b + 1:e]


def written(text, table):
    """games/README.md with the table between its markers"""
    lines = text.split('\n')
    b = lines.index(BEGIN)
    e = lines.index(END, b + 1)
    return '\n'.join(lines[:b + 1] + table + lines[e:])


ROW = re.compile(r'^\| \[(.+)\]\(([0-9A-F]{16})/README\.md\) \| `\2` \| (.*?)(?: \|(?: (<!-- .* -->))?)?$')   # a closing pipe, a comment after it, or neither


def adopt(root, text):
    """For a row written by hand (a pull request from before this script) whose game's note has no row line: write the line into the note from the
    row, so the next run keeps the row. [titles adopted]"""
    done = []
    for line in region(text) or []:
        m = ROW.match(line)
        if not m:
            continue
        name, tid, rest, tail = m.groups()
        tsv, note = root / 'games' / tid / 'game.tsv', root / 'games' / tid / 'README.md'
        if not tsv.is_file() or not note.is_file() or LINE.search(note.read_text(encoding='utf-8')):
            continue
        cells = [c.strip().replace(f']({tid}/README.md#', '](#') for c in rest.split(' | ')]
        if len(cells) != 4 or not all(cells[1:3]):
            print(f'games/{tid}: its hand-written row has not the Build, SDK, Engine and Graphics cells; write its note\'s row line by hand')
            continue
        build, sdk, engine, graphics = cells
        g = re.match(r'^(.*?)(?: <!-- (.*) -->)?$', graphics + (' ' + tail if tail else ''))
        profile_name, builds = profile(tsv)
        f = {'name': name if name != profile_name else None, 'build': build if build and build != build_cell(builds) else None, 'sdk': sdk,
             'engine': engine, 'graphics': g.group(1) if g.group(1) != 'NVN' else None, 'comment': g.group(2)}
        row = '<!-- games table row: ' + ' | '.join(f'{k}={f[k]}' for k in FIELDS if f[k]) + ' -->'
        lines = note.read_text(encoding='utf-8').split('\n')
        at = next((i + 1 for i, x in enumerate(lines) if x.startswith('# ')), 0)
        note.write_text('\n'.join(lines[:at] + [row] + lines[at:]), encoding='utf-8', newline='\n')
        done.append(tid)
    return done


def git_show(root, rev, path):
    r = subprocess.run(['git', 'show', f'{rev}:{path}'], cwd=root, capture_output=True, text=True, encoding='utf-8', errors='replace')
    return r.stdout if r.returncode == 0 else None


def main(argv, root=ROOT):
    path = root / README
    text = path.read_text(encoding='utf-8')
    if region(text) is None:
        print(f'{README}: no games table markers (the line "{BEGIN}", then "{END}")')
        return 1
    if '--adopt' in argv:
        for tid in adopt(root, text):
            print(f'games/{tid}/README.md: its games table row line written from its hand-written row')
    table, problems = rows(root)
    for p in problems:
        print(p)
    want = written(text, table)
    if '--check-pr' in argv:
        i = argv.index('--check-pr')
        if i + 1 >= len(argv):
            print('usage: games_table.py --check-pr <base ref>')
            return 2
        mb = subprocess.run(['git', 'merge-base', 'HEAD', argv[i + 1]], cwd=root, capture_output=True, text=True)
        if mb.returncode:
            print(f'no merge-base of HEAD and {argv[i + 1]}')
            return 2
        before = git_show(root, mb.stdout.strip(), README)
        old = region(before) if before is not None else None
        edited = old is not None and region(text) not in (old, table)
        if edited:
            print(f'{README}: the games table is edited by hand; it is written by scripts/games_table.py from each game\'s note and game.tsv. '
                  f'Take the change out (git checkout {mb.stdout.strip()[:12]} -- {README}, then keep your other edits of the file)')
        if not problems and not edited:
            print('games table: every note has its row line, the table is not edited by hand')
        return 1 if problems or edited else 0
    if '--check' in argv:
        stale = text != want
        if stale:
            print(f'{README}: the games table is out of date (run python3 scripts/games_table.py)')
        elif not problems:
            print('games table: up to date')
        return 1 if stale or problems else 0
    if text != want:
        path.write_text(want, encoding='utf-8', newline='\n')
    print(f'games table: {len(table) - len(HEAD) - 1} games; {"written" if text != want else "nothing written, up to date"}'
          + (f'; {len(problems)} profiles left out (above)' if problems else ''))
    return 1 if problems else 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
