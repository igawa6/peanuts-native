"""Prepare Android guest Vulkan replacements from a local DM_VK_CAPTURE."""

from concurrent.futures import ThreadPoolExecutor
import hashlib
from pathlib import Path
import shutil
import subprocess
from tempfile import TemporaryDirectory, mkdtemp

from vk_android_spv import (DEC_BLOCK, OP_ACCESS_CHAIN, OP_IN_BOUNDS_ACCESS_CHAIN,
                            OP_DECORATE, OP_MEMBER_DECORATE, OP_TYPE_ARRAY,
                            OP_TYPE_RUNTIME_ARRAY, SC_UNIFORM, Module)


OP_CONSTANT_NULL, OP_SPEC_CONSTANT = 46, 50
OP_GROUP_MEMBER_DECORATE = 75
DEC_ROW_MAJOR, DEC_COL_MAJOR, DEC_ARRAY_STRIDE, DEC_MATRIX_STRIDE = 4, 5, 6, 7


def needs_descriptor_lowering(module):
    descriptors = set()
    for var, (ptr, storage) in module.vars.items():
        if storage != SC_UNIFORM:
            continue
        _, ty = module.pointee(ptr)
        if module.op(ty) == OP_TYPE_ARRAY and DEC_BLOCK in module.decos.get(module.types[ty][2], {}):
            descriptors.add(var)
    if not descriptors:
        return False
    constants = module.consts.keys() | {
        ins[2] for ins in module.ins if ins[0] & 0xffff in (OP_CONSTANT_NULL, OP_SPEC_CONSTANT)
    }
    return any(ins[0] & 0xffff in (OP_ACCESS_CHAIN, OP_IN_BOUNDS_ACCESS_CHAIN) and
               len(ins) >= 5 and ins[3] in descriptors and ins[4] not in constants
               for ins in module.ins)


def repair_block_layout(module):
    """Apply the legacy block layout used by the Android runtime helper."""
    orders = (DEC_ROW_MAJOR, DEC_COL_MAJOR)
    explicit = {tuple(ins[1:3]) for ins in module.ins
                if ins[0] & 0xffff == OP_MEMBER_DECORATE and ins[3] in orders}
    for ins in module.ins:
        if ins[0] & 0xffff == OP_GROUP_MEMBER_DECORATE and any(
                order in module.decos.get(ins[1], {}) for order in orders):
            explicit.update(zip(ins[2::2], ins[3::2]))

    strides = {target: decos[DEC_ARRAY_STRIDE][0] for target, decos in module.decos.items()
               if DEC_ARRAY_STRIDE in decos}
    repaired = []
    for ins in module.ins:
        if ins[0] & 0xffff != OP_MEMBER_DECORATE:
            repaired.append(ins)
            continue
        structure, member, decoration = ins[1:4]
        if decoration == DEC_ARRAY_STRIDE:
            # Vulkan takes the stride from the array type shared by the members.
            array = module.types[structure][2 + member]
            stride = ins[4]
            if module.op(array) not in (OP_TYPE_ARRAY, OP_TYPE_RUNTIME_ARRAY) or strides.get(array, stride) != stride:
                # A shared type can only have one stride. Leave the module
                # intact so a layout-only replacement is skipped.
                return False
            if array not in strides:
                repaired.append([(4 << 16) | OP_DECORATE, array, DEC_ARRAY_STRIDE, stride])
                strides[array] = stride
            continue
        repaired.append(ins)
        if decoration == DEC_MATRIX_STRIDE and (structure, member) not in explicit:
            # The source driver defaults to column-major order.
            repaired.append([(4 << 16) | OP_MEMBER_DECORATE, structure, member, DEC_COL_MAJOR])
            explicit.add((structure, member))
    if repaired == module.ins:
        return False
    module.ins = repaired
    return True


def build(capture, pack, jobs):
    """Put compiled replacements beside the pack, keyed by the original module."""
    sources = sorted(capture.glob('*.spv'))
    if not sources:
        raise ValueError(f'no captured SPIR-V modules in {capture}')
    out = pack / 'guest-shaders'
    pack.mkdir(parents=True, exist_ok=True)

    def lower(path):
        try:
            original = path.read_bytes()
            module = Module(original)
            repaired_layout = repair_block_layout(module)
            lower_descriptors = needs_descriptor_lowering(module)
            if not repaired_layout and not lower_descriptors:
                return 0
            key = hashlib.sha256(original).hexdigest()[:16]
            replacement = staging.parent / path.name
            if lower_descriptors:
                subprocess.run(['spirv-opt', '--target-env=vulkan1.1',
                                '--replace-desc-array-access-using-var-index',
                                '--eliminate-dead-code-aggressive', '--preserve-interface',
                                '--preserve-bindings', '-o', replacement, '-'],
                               input=module.data(), check=True, capture_output=True, timeout=30)
            else:
                replacement.write_bytes(module.data())
            subprocess.run(['spirv-val', '--target-env', 'vulkan1.1', replacement],
                           check=True, capture_output=True, timeout=30)
            replacement.replace(staging / f'{key}.spv')
            return 1
        except subprocess.CalledProcessError as e:
            raise ValueError(f'{path.name}: {e.stderr.decode(errors="replace").strip()}') from e
        except (OSError, ValueError, subprocess.TimeoutExpired) as e:
            raise ValueError(f'{path.name}: {e}') from e

    with TemporaryDirectory(dir=pack) as tmp:
        staging = Path(tmp) / out.name
        staging.mkdir()
        with ThreadPoolExecutor(max_workers=jobs) as workers:
            count = sum(workers.map(lower, sources))

        # Publish only the current capture's replacements. An obsolete file
        # can otherwise shadow the runtime path for the same original shader.
        if not out.exists():
            staging.replace(out)
            return count

        # Keep the old directory outside staging so it survives even if the
        # filesystem also refuses the rename that puts it back.
        backup = Path(mkdtemp(prefix='.guest-shaders-', dir=pack))
        previous = backup / out.name
        try:
            out.rename(previous)
        except OSError:
            backup.rmdir()
            raise
        try:
            staging.replace(out)
        except OSError:
            previous.rename(out)
            backup.rmdir()
            raise
        shutil.rmtree(backup)
    return count
