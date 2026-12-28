#!/usr/bin/env python3
# the shaders a companion changes (peanuts-docs/development/android/SHADERS.md "Shaders a companion changes"). A companion may write into a shader's code while the game
# runs: Kirby's Return to Dream Land Deluxe's paints Kirby, whose colours are constants in his pixel shaders. Eden compiles such a shader again; here every shader is
# translated before the game runs, a changed one has a key no library has, and its draws were left out. So the package says what it writes (CHANGES below), and this
# tool makes those shaders from the player's own game files and translates them as mod_shaders.py does a mod's, into a library of the companion's own, which the host
# searches after the game's and the mods' (PN_COMPANION_SHLIB, vka_shader.c). The app runs it before a start, once per companion and library version
# (dev.peanuts.companion.CompanionShaders, PackService MSG_MOD_SHADERS).
#
# Usage: companion_shaders.py <companion's folder> <the game's RomFS> <the game's library (dmsh_vk.lib), or - for none> <output folder>
#        companion_shaders.py --list <the game's RomFS> <a file in it, or a source of the game's shader_map.tsv> [<folder>]   its shaders; with a folder, <key>.code and <key>.ctl of each
#        companion_shaders.py --check <companion's folder> <the game's RomFS>       the keys the companion's changes give, no translator needed
#   The last two are for a companion's author (peanuts-docs/development/changing-shaders.md). The RomFS as shader_split.py takes it (a folder, <file>.nup, a direct
#   dump's). The environment, the work folder and the output are mod_shaders.py's; "none" is the answer when the game's files hold none of the shaders the package
#   names (another version of the game).
import contextlib
import json
import os
import re
import shutil
import struct
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import mod_shaders as ms   # noqa: E402

# The package's file: {"format": 1, "shaders": [{"file": the RomFS file that holds the shader, "shader": its key (shader_split.py skey), "words": [[offset in the code
# area, mask], ...], "changes": [[value, ...], ...]}]}. Masks and values are 64-bit hex strings: a change gives each instruction word (word & ~mask) | value, so the
# package carries only the companion's own bits. One row of values is one look the shader can have
CHANGES = 'dualscreen/shader_changes.json'
MAX_SHADERS, MAX_WORDS, MAX_CHANGES = 256, 512, 8192   # what a package may ask for (Kirby's: 12 shaders of at most 33 words, 264 changes)


def read_changes(path):
    """→ [(file, key, [(offset, mask)], [[value]])], checked"""
    def bad(why): raise SystemExit(f'[RED] companion shaders: {CHANGES}: {why}')
    try:
        doc = json.loads(Path(path).read_text(encoding='utf-8'))
        if doc.get('format') != 1: bad(f'format {doc.get("format")!r}, this app reads 1')
        out = []
        for s in doc['shaders']:
            file, key = s['file'], s['shader']
            if not re.fullmatch('[0-9a-f]{16}', key): bad(f'shader {key!r} is no key of 16 hex digits')
            if not file or file.startswith('/') or '\\' in file or '..' in file.split('/'): bad(f'shader {key}: {file!r} is no path in the RomFS')
            words = [(int(at), int(mask, 16)) for at, mask in s['words']]
            rows = [[int(v, 16) for v in row] for row in s['changes']]
            if not words or len(words) > MAX_WORDS or any(at < 0 or at % 8 or not 0 < m < 1 << 64 for at, m in words) or len({at for at, _ in words}) != len(words):
                bad(f'shader {key}: 1 to {MAX_WORDS} words, each a multiple of 8 once, with a mask of 64 bits')
            for row in rows:
                if len(row) != len(words) or any(v & ~m for v, (_, m) in zip(row, words)): bad(f'shader {key}: a change has {len(row)} values for {len(words)} words, or bits outside a mask')
            out.append((file, key, words, rows))
        if not out or len(out) > MAX_SHADERS or sum(len(r) for *_, r in out) > MAX_CHANGES: bad(f'{len(out)} shaders with {sum(len(r) for *_, r in out)} changes (at most {MAX_SHADERS} and {MAX_CHANGES})')
        return out
    except (OSError, ValueError, KeyError, TypeError, AttributeError) as e: bad(f'{type(e).__name__}: {e}')


def changed(code, words, row):
    b = bytearray(code)
    for (at, mask), v in zip(words, row):
        w, = struct.unpack_from('<Q', b, at)
        struct.pack_into('<Q', b, at, w & ~mask | v)
    return bytes(b)


def scan(romfs, files):
    """shader_split.py's scan of these files of the game (or sources of its shader_map.tsv), as its build's: archives and Unity's second pass too. → (shader_split,
    {key: its entry}, the pairs of keys, the RomFS files)"""
    os.environ.update(DM_SPLIT_SELECTED='0', PN_REUSE='0')   # every shader's code, and no kept results: those are the game's build's
    sys.path[:0] = [str(ms.TOOLS), str(ms.REPO / 'packer')]
    import shader_split as S, unityfs
    romfs = S.nup.default_romfs(romfs)
    every, common, mains = ms.romfs_files(S, romfs), None, [p for p in [re.sub('romfs/?$', 'exefs/main', romfs)] if p != romfs and S.os.path.isfile(p)]
    if mains:
        try: common = unityfs.common_strings(S.nso_image(mains[0]))
        except ValueError: pass   # not a Unity game
    rels = {r for _, r in every}; want = {S.source_file(f.lstrip('/'), rels) for f in files} - {None}
    if S.os.path.isfile(S.GAME.table('shader_map.tsv')): big, todo = S.scan_jobs(every, want, mains)   # of an archive the members that hold the map's shaders
    else: big, todo = ([j for j in jobs if j[1] in want] for jobs in S.scan_jobs(every, mains=mains))
    workers = int(os.environ.get('J', '1')) if len(big) + len(todo) > 8 else 1   # a few files are read sooner than a phone starts workers
    t = S.split_tables([], big, todo, [], workers, common, S.zs_dicts(romfs), None)
    return S, t['keys'], {tuple(ln.split('\t')[:2]) for n in ('pairs', 'pso') for ln in t[n].splitlines() if not ln.startswith('#')}, want


def make(romfs, changes, split_dir=None):
    """The package and tables of the named shaders and their changed copies into split_dir. → (the keys to translate: each shader found and what its changes make of it,
    those of them the game has not, [(shader, its row, the row's key)])"""
    S, found, file_pairs, _ = scan(romfs, {file for file, *_ in changes})
    out, looks, pairs = {}, [], set()
    for file, key, words, rows in changes:
        if key not in found:
            ms.say(f'companion shaders: {file} has no shader {key}: left out (another version of the game?)')
            continue
        where, st, ctl, code, _ = found[key]
        if st in ('ts', 'ms'): raise SystemExit(f'[RED] companion shaders: shader {key} is a {S.STAGE_NAME[st]} shader, which a companion cannot change here')
        if any(at + 8 > len(code) for at, _ in words): raise SystemExit(f'[RED] companion shaders: shader {key} has {len(code)} bytes of code, a word lies outside')
        out[key] = found[key]; copies = {key}
        for n, row in enumerate(rows):
            c = changed(code, words, row); k = S.skey(ctl, c); copies.add(k); looks.append((key, n, k))
            if k not in out: out[k] = found.get(k) or S.entry(f'{where}#change{n}', st, ctl, c, k)   # (or another shader of the game: it is one a companion may change back)
        pairs |= {tuple(k if x == key else x for x in p) for p in file_pairs if key in p for k in copies}   # paired as the shader it is a copy of
    keys = set(out)
    if split_dir:
        out.update({k: found[k] for p in pairs for k in p if k not in out})   # the partners
        t = S.split_tables([('/companion', out, pairs, None)], [], [], [], 1, None, None, None)
        S.write_outputs(t, os.path.join(split_dir, 'pkg'), *(os.path.join(split_dir, n) for n in ms.TABLES))
    return keys, keys - set(found), looks


def list_shaders(romfs, file, folder=None):
    with contextlib.redirect_stdout(sys.stderr): S, found, _, files = scan(romfs, {file})
    for f in files: print(f'file\t{f}')
    for key, (where, st, ctl, code, _) in sorted(found.items(), key=lambda i: i[1][0]):
        print(f'{key}\t{S.STAGE_NAME[st]}\t{len(code):#x}\t{where}')
        if folder:
            os.makedirs(folder, exist_ok=True)
            for ext, d in (('code', code), ('ctl', ctl)): Path(folder, f'{key}.{ext}').write_bytes(d)
    if not found: print(f'[RED] {file}: ' + ('no shader found in it' if files else 'no file of this RomFS'))
    return 0 if found else 1


def check(package, romfs):
    changes = read_changes(Path(package) / CHANGES)
    with contextlib.redirect_stdout(sys.stderr): keys, new, looks = make(romfs, changes)
    for file, key, words, rows in changes:
        print(f'{key}\t{file}\t' + (f'{len(words)} words, {len(rows)} changes' if key in keys else '[RED] not in the game\'s files'))
        for _, n, k in (x for x in looks if x[0] == key): print(f'  change {n}\t{k}' + ('' if k in new else '\tas the game has it' if k == key else '\tanother shader of the game'))
    lost = {key for _, key, *_ in changes} - keys
    print(f'companion shaders: {len(changes) - len(lost)} of {len(changes)} shaders found, {len(new)} changed copies to translate')
    return 1 if lost or all(k == key for key, _, k in looks) else 0


def main(argv):
    if argv[:1] == ['--list'] and len(argv) in (3, 4): return list_shaders(*argv[1:])
    if argv[:1] == ['--check'] and len(argv) == 3: return check(*argv[1:])
    if len(argv) != 4: raise SystemExit("usage: companion_shaders.py <companion's folder> <game RomFS> <game library or -> <output folder>, or --list or --check (see the file's head)")
    package, romfs, game_lib, out = argv
    changes = read_changes(Path(package) / CHANGES)
    sys.path.insert(0, str(ms.REPO / 'games'))
    import game
    g = game.load()
    lib_dir, work = ms.answer_dir(out), ms.work_dir()
    try:
        split_dir = work / 'split'
        keys, new, looks = make(romfs, changes, str(split_dir))
        ms.say(f'companion shaders: {len({k for k, *_ in looks}):,} of the {len(changes):,} shaders the companion changes are in the game\'s files, {len(new):,} changed copies to translate')
        if all(k == key for key, _, k in looks):
            (lib_dir / ms.NONE).write_text('the game\'s files hold no shader the companion changes\n', encoding='utf-8')
            return 0
        # the shaders themselves too: the host knows by this library which programs a companion may change (nvn_progwatch.h)
        code = ms.translate(g, split_dir, keys, out, work)
        if code != 0: return code
        for v, p, miss in ms.unpadded(game_lib, str(lib_dir / ms.LIB), ms.pairs_of(split_dir), new)[:20]:
            ms.say(f'[RED] companion shaders: pixel shader {p} reads locations {miss} that the game\'s vertex shader {v} does not write: they are undefined in its draws')
        return 0
    finally:
        shutil.rmtree(work, ignore_errors=True)


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
