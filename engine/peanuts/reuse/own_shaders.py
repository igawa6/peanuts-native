#!/usr/bin/env python3
# the shaders only the installed game version has (peanuts-docs/development/android/SHADERS.md "Shaders of a version the profile does not know"). A build made with Try
# anyway from a main build the profile does not list splits every file of that version, but the shaders step makes the profile's keys only, so a shader the update
# changed was found and never translated, and the host skipped its draws ("is not in the shader library"). This tool makes the rest: the split's keys that the
# profile's shader_map.tsv does not list, translated by vk_android_build.py in this process as mod_shaders.py does it, into a library of their own beside the
# game's, which the host opens by itself and searches first (vka_shader.c lib_find). The game's library, its inputs and all that compares them stay as they are.
#
# Usage: own_shaders.py <the job's split folder> <the game's library (dmsh_vk.lib)> <main NSO>...
#   DM_GAME and the shaders step's environment (J, XLATE, SPIRV_VAL, DMSH_VK_*). Writes dmsh_vk_own.lib beside the game's library; an earlier one goes first, so
#   there is none when the profile lists the main build, when nothing is to be added, or when the build failed. Exit 0, or the build's code when it failed.
import os
import shutil
import sys
import tempfile
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO / 'engine/peanuts/mods'))
import mod_shaders as M   # noqa: E402

OWN = 'dmsh_vk_own.lib'   # vka_shlib.h VKA_OWN_LIB_FILE, dev.peanuts.app.ShaderLibs.OWN
MAP, FACTS, *PAIRS = M.TABLES


def say(line): print(line, flush=True)


def listed(g, mains):
    """Whether the profile's shaders were made from every one of these main builds (the rule of shader_split.py profile_files): then there is nothing to add"""
    sys.path[:0] = [str(M.TOOLS)]
    import shader_split as S
    versions = set(g.words('shader_versions', ''))
    builds = [(b['main'], not versions or v in versions) for v, b in g.builds().items() if 'main' in b]
    return all((m, True) in builds and (m, False) not in builds for m in map(S.build_id, mains))


def rows(path):
    """The lines of a table without its comments, [] when there is no such table"""
    if not os.path.isfile(path): return []
    with open(path, encoding='utf-8') as f: return [ln.rstrip('\n') for ln in f if ln.strip() and not ln.startswith('#')]


def keys(path): return {c[3] for c in (ln.split('\t') for ln in rows(path)) if len(c) > 4 and c[0].endswith('.bin')}


def write_rows(path, lines): Path(path).write_text(''.join(ln + '\n' for ln in lines), encoding='utf-8', newline='\n')


def joint_profile(g, split, theirs, dest):
    """The game's profile for this build: the split's map (it says where the package holds each shader), the answers the profile has for its own shaders and the
    split's for the others, and the pairs of both. So a shader that is in both libraries has the same translation in both, except that a vertex shader made here is
    padded for the pixel shaders of both"""
    M.profile_copy(g.dir, split, dest)
    write_rows(dest / FACTS, sorted(rows(g.table(FACTS)) + [ln for ln in rows(split / FACTS) if ln.split('\t', 1)[0] not in theirs]))
    for n in PAIRS:
        both = dict.fromkeys(rows(g.table(n)) + rows(split / n))
        if both or (dest / n).exists(): write_rows(dest / n, both)
    return dest


def make(g, split, lib, work):
    """→ (the shaders to add, the library made of them or None, the build's exit code)"""
    theirs = keys(g.table(MAP)); new = keys(split / MAP) - theirs
    kept = split / 'pkg/selected.txt'   # a split that kept the code of a profile's selected shaders only (shader_seen.tsv): the others' records are empty
    if kept.is_file():
        have = {ln.split()[0] for ln in rows(kept)}
        if new - have: say(f'own shaders: {len(new - have):,} left out, the split kept no code of them (the profile selects its shaders)')
        new &= have
    if not new: return new, None, 0
    say(f'stage: preparing the shaders only this game version has ({len(new):,})')
    prof = joint_profile(g, split, theirs, work / 'profile' / g.id)
    built = work / 'out' / ('v-' + M.chain_version()) / M.LIB
    env = {'DM_GAME': str(prof), 'DMSH_VK_RESULTS': str(work / 'results'), 'DMSH_VK_REQUIRE_ALL': '0', 'DMSH_VK_DELTA_FROM': '', 'DMSH_VK_ABSENT_FILE': ''}
    def build(which): return M.run_build(['--target', 'vulkan', str(split / 'pkg'), str(work / 'out')] + sorted(which), env)
    code = build(new)
    if code == 0 and built.is_file():
        # a vertex shader the game's library has, drawn by this version with a new pixel shader that reads what it does not write: made again here, padded for the
        # pixel shaders of both (the results of the first run are kept). The host takes this one, as it searches this library first
        again = {v for v, _, _ in M.unpadded(str(lib), str(built), M.pairs_of(prof), new)}
        if again:
            say(f'own shaders: {len(again):,} vertex shaders of the game\'s library made again, for the inputs of new pixel shaders')
            code = build(new | again)
    return new, built if code == 0 and built.is_file() else None, code


def main(argv):
    if len(argv) < 3: raise SystemExit('usage: own_shaders.py <split folder> <game library> <main NSO>...')
    split, lib = Path(argv[0]), Path(argv[1])
    own, part = lib.with_name(OWN), lib.with_name(OWN + '.tmp')
    for f in (own, part): f.unlink(missing_ok=True)
    sys.path.insert(0, str(REPO / 'games'))
    import game
    g = game.load()
    if listed(g, argv[2:]): say('own shaders: none to add, the profile lists this game version'); return 0
    work = Path(os.environ.get('TMPDIR') or tempfile.gettempdir()) / f'own_shaders-{g.id}'   # one name: what a killed run left goes at the next
    shutil.rmtree(work, ignore_errors=True); work.mkdir(parents=True)
    try:
        new, built, code = make(g, split, lib, work)
        if code != 0: say(f'own shaders: none of the {len(new):,} shaders only this game version has were added: the build ended with code {code}'); return code
        if not new: say('own shaders: none to add'); return 0
        made = new & M.library_keys(str(built)) if built else set()
        if made:
            with open(built, 'rb') as a, open(part, 'wb') as b: shutil.copyfileobj(a, b, 1 << 20); b.flush(); os.fsync(b.fileno())
            os.replace(part, own)
        say(f'own shaders: {len(made):,} of the {len(new):,} shaders only this game version has are in {OWN}' + (f'; {len(new) - len(made):,} could not be made' if len(made) < len(new) else ''))
        return 0
    finally:
        part.unlink(missing_ok=True)
        shutil.rmtree(work, ignore_errors=True)


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
