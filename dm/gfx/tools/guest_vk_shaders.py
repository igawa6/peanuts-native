"""Prepare Android guest Vulkan replacements from a local DM_VK_CAPTURE."""

from concurrent.futures import ThreadPoolExecutor
import hashlib
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory

from vk_android_spv import (DEC_BLOCK, OP_ACCESS_CHAIN, OP_IN_BOUNDS_ACCESS_CHAIN,
                            OP_MEMBER_DECORATE, OP_TYPE_ARRAY, SC_UNIFORM, Module)


OP_CONSTANT_NULL, OP_SPEC_CONSTANT = 46, 50
DEC_ROW_MAJOR, DEC_COL_MAJOR, DEC_MATRIX_STRIDE = 4, 5, 7


def prepare(data):
    """Return optimizer input for modules with a dynamic uniform-buffer descriptor."""
    module = Module(data)
    descriptors = set()
    for var, (ptr, storage) in module.vars.items():
        if storage != SC_UNIFORM:
            continue
        _, ty = module.pointee(ptr)
        if module.op(ty) == OP_TYPE_ARRAY and DEC_BLOCK in module.decos.get(module.types[ty][2], {}):
            descriptors.add(var)
    if not descriptors:
        return None
    constants = module.consts.keys() | {
        ins[2] for ins in module.ins if ins[0] & 0xffff in (OP_CONSTANT_NULL, OP_SPEC_CONSTANT)
    }
    if not any(ins[0] & 0xffff in (OP_ACCESS_CHAIN, OP_IN_BOUNDS_ACCESS_CHAIN) and
               len(ins) >= 5 and ins[3] in descriptors and ins[4] not in constants
               for ins in module.ins):
        return None

    # Legacy GX captures omit the projection's major order. Match the source
    # driver's column-major default while preserving any explicit layout.
    decorations = [(i, (ins[1], ins[2]), ins[3]) for i, ins in enumerate(module.ins)
                   if ins[0] & 0xffff == OP_MEMBER_DECORATE]
    explicit = {member for _, member, dec in decorations if dec in (DEC_ROW_MAJOR, DEC_COL_MAJOR)}
    for i, member, dec in reversed(decorations):
        if dec == DEC_MATRIX_STRIDE and member not in explicit:
            module.ins.insert(i + 1, [(4 << 16) | OP_MEMBER_DECORATE, *member, DEC_COL_MAJOR])
    return module.data()


def build(capture, pack, jobs):
    """Put compiled replacements beside the pack, keyed by the original module."""
    sources = sorted(capture.glob('*.spv'))
    if not sources:
        raise ValueError(f'no captured SPIR-V modules in {capture}')
    out = pack / 'guest-shaders'
    out.mkdir(parents=True, exist_ok=True)

    def lower(path):
        try:
            original = path.read_bytes()
            prepared = prepare(original)
            if prepared is None:
                return 0
            key = hashlib.sha256(original).hexdigest()[:16]
            with TemporaryDirectory(dir=pack) as tmp:
                replacement = Path(tmp) / 'replacement.spv'
                subprocess.run(['spirv-opt', '--target-env=vulkan1.1',
                                '--replace-desc-array-access-using-var-index',
                                '--eliminate-dead-code-aggressive', '--preserve-interface',
                                '--preserve-bindings', '-o', replacement, '-'],
                               input=prepared, check=True, capture_output=True, timeout=30)
                subprocess.run(['spirv-val', '--target-env', 'vulkan1.1', replacement],
                               check=True, capture_output=True, timeout=30)
                replacement.replace(out / f'{key}.spv')
            return 1
        except subprocess.CalledProcessError as e:
            raise ValueError(f'{path.name}: {e.stderr.decode(errors="replace").strip()}') from e
        except (OSError, ValueError, subprocess.TimeoutExpired) as e:
            raise ValueError(f'{path.name}: {e}') from e

    with ThreadPoolExecutor(max_workers=jobs) as workers:
        return sum(workers.map(lower, sources))
