#!/usr/bin/env bash
# Linux Vulkan A/B. Requires the Vulkan and OpenSSL development packages,
# glslangValidator, and SPIRV-Tools and SPIRV-Headers (CLI and development files).
# Select one ICD with VK_DRIVER_FILES. The original must read wrong slots on
# that driver. This is reproducible with Intel Arc and Mesa llvmpipe.
set -euo pipefail

tests=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)
repo=$(cd -- "$tests/../../.." && pwd)
tmp=$(mktemp -d)
trap 'rm -rf -- "$tmp"' EXIT
mkdir -p "$tmp/include/android" "$tmp/include/asm" "$tmp/capture" "$tmp/runtime"
touch "$tmp/include/asm/sigcontext.h"
cat > "$tmp/include/android/native_window.h" <<'HEADER'
typedef struct ANativeWindow ANativeWindow;
void ANativeWindow_release(ANativeWindow *win);
HEADER
printf '#define DM_GAME_ID "test"\n' > "$tmp/include/game_profile.h"

glslangValidator -V --target-env vulkan1.1 "$tests/android_guest_transform.comp" -o "$tmp/capture/transform.spv"
PYTHONDONTWRITEBYTECODE=1 PYTHONPATH="$repo/dm/gfx/tools" python3 - "$tmp" <<'PY'
from pathlib import Path
import sys
from guest_vk_shaders import build

tmp = Path(sys.argv[1])
assert build(tmp / 'capture', tmp / 'pack', 8) == 1
PY

headers=()
if [[ -n ${SPIRV_HEADERS_INCLUDE:-} ]]; then
    headers+=("-I$SPIRV_HEADERS_INCLUDE")
fi
read -r -a spirv_flags <<< "$(pkg-config --cflags --libs SPIRV-Tools)"
c++ -O2 -std=c++17 -shared -fPIC -fvisibility=hidden "${headers[@]}" \
    "$repo/dm/gfx/vk_android/guest_spirv.cpp" "${spirv_flags[@]}" \
    -Wl,--exclude-libs,ALL -o "$tmp/runtime/libnx_guest_spirv.so"

# Legacy fragment push constants specify their array's stride on the member.
cat > "$tmp/array.spvasm" <<'SPIRV'
OpCapability Shader
OpMemoryModel Logical GLSL450
OpEntryPoint Fragment %1 "main" %2
OpExecutionMode %1 OriginUpperLeft
OpDecorate %2 Location 0
OpDecorate %3 Block
OpMemberDecorate %3 0 Offset 0
OpMemberDecorate %3 0 ArrayStride 4
%4 = OpTypeFloat 32
%5 = OpTypeInt 32 0
%6 = OpConstant %5 4
%7 = OpTypeArray %4 %6
%3 = OpTypeStruct %7
%8 = OpTypePointer PushConstant %3
%9 = OpVariable %8 PushConstant
%10 = OpTypePointer PushConstant %4
%11 = OpTypePointer Output %4
%2 = OpVariable %11 Output
%12 = OpConstant %5 0
%13 = OpConstant %5 2
%14 = OpTypeVoid
%15 = OpTypeFunction %14
%1 = OpFunction %14 None %15
%16 = OpLabel
%17 = OpAccessChain %10 %9 %12 %13
%18 = OpLoad %4 %17
OpStore %2 %18
OpReturn
OpFunctionEnd
SPIRV
spirv-as --target-env vulkan1.1 --preserve-numeric-ids "$tmp/array.spvasm" -o "$tmp/array.spv"
sed 's/OpMemberDecorate %3 0 ArrayStride/OpDecorate %7 ArrayStride/' "$tmp/array.spvasm" |
    spirv-as --target-env vulkan1.1 --preserve-numeric-ids -o "$tmp/array-explicit.spv" -
if spirv-val --target-env vulkan1.1 "$tmp/array.spv" > "$tmp/array-error" 2>&1; then
    echo 'Legacy member stride unexpectedly passed Vulkan validation.' >&2
    exit 1
fi
cat "$tmp/array-error"
rg -q 'ArrayStride cannot be applied to structure members' "$tmp/array-error"

# A shader without descriptor array indexing can still omit matrix order.
cat > "$tmp/matrix.comp" <<'GLSL'
#version 450
layout(local_size_x = 1) in;
layout(push_constant, std430) uniform Matrices {
    mat4 implicit_columns;
    layout(row_major) mat4 explicit_rows;
} transform;
layout(set = 0, binding = 1, std430) buffer Output { vec4 position; };
void main() {
    position = transform.implicit_columns * transform.explicit_rows[2];
}
GLSL
glslangValidator -V --target-env vulkan1.1 "$tmp/matrix.comp" -o "$tmp/matrix.spv"
spirv-dis --raw-id "$tmp/matrix.spv" -o "$tmp/matrix.asm"
sed '/OpMemberDecorate .* 0 ColMajor/d' "$tmp/matrix.asm" |
    spirv-as --target-env vulkan1.1 --preserve-numeric-ids -o "$tmp/matrix-implicit.spv" -
if spirv-val --target-env vulkan1.1 "$tmp/matrix-implicit.spv" > "$tmp/matrix-error" 2>&1; then
    echo 'Implicit matrix order unexpectedly passed Vulkan validation.' >&2
    exit 1
fi
rg -q 'must be explicitly laid out with RowMajor or ColMajor' "$tmp/matrix-error"

# An explicit row-major decoration can also be applied through a group.
sed -E 's/(OpMemberDecorate) (%[0-9]+) 1 RowMajor/%1000 = OpDecorationGroup\nOpDecorate %1000 RowMajor\nOpGroupMemberDecorate %1000 \2 1/' "$tmp/matrix.asm" |
    spirv-as --target-env vulkan1.1 --preserve-numeric-ids -o "$tmp/matrix-grouped.spv" -
spirv-val --target-env vulkan1.1 "$tmp/matrix-grouped.spv"

python3 - "$tmp" <<'PY'
import ctypes as c
from pathlib import Path
import sys

tmp = Path(sys.argv[1])
word = c.c_uint32
lower = c.CDLL(str(tmp / 'runtime/libnx_guest_spirv.so')).nx_guest_spirv_lower
lower.argtypes = (c.POINTER(word), c.c_size_t, c.POINTER(c.POINTER(word)), c.POINTER(c.c_size_t))
free = c.CDLL(None).free
free.argtypes = (c.c_void_p,)

def repair(name):
    data = (tmp / name).read_bytes()
    words = (word * (len(data) // 4)).from_buffer_copy(data)
    replacement, size = c.POINTER(word)(), c.c_size_t()
    result = lower(words, len(words), c.byref(replacement), c.byref(size))
    try:
        return result, c.string_at(replacement, size.value * 4) if result == 1 else None
    finally:
        free(replacement)

assert repair('array-explicit.spv') == (0, None)
result, data = repair('array.spv')
assert result == 1, f'legacy array repair returned {result}'
assert data == (tmp / 'array-explicit.spv').read_bytes()
(tmp / 'array-repaired.spv').write_bytes(data)

assert repair('matrix.spv') == (0, None)
assert repair('matrix-grouped.spv') == (0, None)
result, data = repair('matrix-implicit.spv')
assert result == 1, f'implicit matrix repair returned {result}'
(tmp / 'matrix-repaired.spv').write_bytes(data)
PY
spirv-val --target-env vulkan1.1 "$tmp/array-repaired.spv"
echo 'Repaired fragment array validated and matches the explicit-layout control.'
spirv-val --target-env vulkan1.1 "$tmp/matrix-repaired.spv"
matrix_order() {
    spirv-dis --raw-id "$1" | rg 'OpMemberDecorate .* (ColMajor|RowMajor|MatrixStride)' | sort
}
diff -u <(matrix_order "$tmp/matrix.spv") <(matrix_order "$tmp/matrix-repaired.spv")
echo 'Repaired projection matrices validated and match the explicit layout.'

cc -O2 -std=gnu11 -ffunction-sections -fdata-sections -Wl,--gc-sections -pthread \
    -I "$tmp/include" -I "$repo/dm/gfx/vk_android" -I "$repo/dm/gfx/nvn/include" \
    -I "$repo/dm/third_party/vulkan-headers/include" "$tests/android_guest_transform.c" \
    -o "$tmp/transform" -lvulkan -lcrypto -ldl

shader="$tmp/capture/transform.spv"
unset LD_LIBRARY_PATH DM_GUEST_VK_SHADER_DIR DM_VK_CAPTURE
if timeout -k 2s 15s "$tmp/transform" "$shader" 'original shader'; then
    echo 'Original shader did not reproduce the descriptor selection fault on this driver.' >&2
    exit 1
else
    test "$?" -eq 2
fi
timeout -k 2s 15s env LD_LIBRARY_PATH="$tmp/runtime" "$tmp/transform" "$shader" 'runtime lowering'
timeout -k 2s 15s env DM_GUEST_VK_SHADER_DIR="$tmp/pack/guest-shaders" \
    "$tmp/transform" "$shader" 'packed shader'
