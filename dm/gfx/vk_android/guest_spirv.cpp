// Repair legacy guest SPIR-V before the Android driver sees it.
#include <cstdlib>
#include <cstring>
#include <unordered_map>
#include <unordered_set>
#include <vector>

#include <spirv-tools/optimizer.hpp>
#include <spirv/unified1/spirv.h>

namespace {
std::vector<uint32_t> repair_array_strides(const uint32_t *words, size_t count) {
    std::vector<size_t> members;
    for (size_t i = 5; i < count;) {
        const size_t n = words[i] >> 16;
        if (!n || n > count - i) return {};
        if ((words[i] & 0xffff) == SpvOpMemberDecorate && n == 5 && words[i + 3] == SpvDecorationArrayStride)
            members.push_back(i);
        i += n;
    }
    if (members.empty()) return {};

    std::unordered_set<uint32_t> arrays;
    std::unordered_map<uint32_t, size_t> structs;
    std::unordered_map<uint32_t, uint32_t> strides;
    for (size_t i = 5; i < count;) {
        const uint32_t *op = words + i;
        const size_t n = op[0] >> 16;
        switch (op[0] & 0xffff) {
        case SpvOpTypeArray:
        case SpvOpTypeRuntimeArray:
            if (n >= 3) arrays.insert(op[1]);
            break;
        case SpvOpTypeStruct:
            if (n >= 2) structs.emplace(op[1], i);
            break;
        case SpvOpDecorate:
            if (n == 4 && op[2] == SpvDecorationArrayStride) strides.emplace(op[1], op[3]);
            break;
        }
        i += n;
    }

    // Legacy GX puts a byte stride on a struct member. Vulkan reads it from
    // the array type, which can be shared by several members.
    std::vector<uint32_t> output;
    output.reserve(count);
    size_t copied = 0;
    for (size_t i : members) {
        const auto structure = structs.find(words[i + 1]);
        const uint32_t member = words[i + 2];
        if (structure == structs.end() || member >= (words[structure->second] >> 16) - 2)
            return {};
        const uint32_t array = words[structure->second + 2 + member];
        const uint32_t stride = words[i + 4];
        if (!arrays.count(array)) return {};
        const auto [entry, added] = strides.emplace(array, stride);
        if (entry->second != stride) return {};
        output.insert(output.end(), words + copied, words + i);
        if (added)
            output.insert(output.end(), {(4u << 16) | SpvOpDecorate, array, SpvDecorationArrayStride, stride});
        copied = i + 5;
    }
    output.insert(output.end(), words + copied, words + count);
    return output;
}

bool needs_lowering(const uint32_t *words, size_t count) {
    if (count < 5 || words[0] != SpvMagicNumber) return false;
    std::unordered_set<uint32_t> blocks, arrays, pointers, buffers, constants;
    for (size_t i = 5; i < count;) {
        const uint32_t *op = words + i;
        const size_t n = op[0] >> 16;
        if (!n || n > count - i) return false;
        switch (op[0] & 0xffff) {
        case SpvOpCapability:
            if (n >= 2 && (op[1] == SpvCapabilityUniformBufferArrayDynamicIndexing ||
                           op[1] == SpvCapabilityUniformBufferArrayNonUniformIndexing))
                return false;
            break;
        case SpvOpDecorate:
            if (n >= 3 && op[2] == SpvDecorationBlock) blocks.insert(op[1]);
            break;
        case SpvOpTypeArray:
            if (n >= 4 && blocks.count(op[2])) arrays.insert(op[1]);
            break;
        case SpvOpTypePointer:
            if (n >= 4 && op[2] == SpvStorageClassUniform && arrays.count(op[3])) pointers.insert(op[1]);
            break;
        case SpvOpVariable:
            if (n >= 4 && pointers.count(op[1])) buffers.insert(op[2]);
            break;
        case SpvOpConstant:
        case SpvOpConstantNull:
        case SpvOpSpecConstant:
        case SpvOpSpecConstantOp:
            if (n >= 3) constants.insert(op[2]);
            break;
        case SpvOpAccessChain:
        case SpvOpInBoundsAccessChain:
            if (n >= 5 && buffers.count(op[3]) && !constants.count(op[4])) return true;
            break;
        }
        i += n;
    }
    return false;
}

std::vector<uint32_t> repair_matrix_order(const uint32_t *words, size_t count) {
    std::vector<size_t> matrix_strides, member_groups;
    std::unordered_set<uint64_t> explicit_order;
    std::unordered_set<uint32_t> order_groups;
    for (size_t i = 5; i < count;) {
        const uint32_t *op = words + i;
        const size_t n = op[0] >> 16;
        if (!n || n > count - i) return {};
        switch (op[0] & 0xffff) {
        case SpvOpMemberDecorate:
            if (n >= 4 && (op[3] == SpvDecorationRowMajor || op[3] == SpvDecorationColMajor))
                explicit_order.insert(uint64_t(op[1]) << 32 | op[2]);
            if (n == 5 && op[3] == SpvDecorationMatrixStride) matrix_strides.push_back(i);
            break;
        case SpvOpDecorate:
            if (n == 3 && (op[2] == SpvDecorationRowMajor || op[2] == SpvDecorationColMajor))
                order_groups.insert(op[1]);
            break;
        case SpvOpGroupMemberDecorate:
            if (n >= 4) member_groups.push_back(i);
            break;
        }
        i += n;
    }
    if (matrix_strides.empty()) return {};
    for (size_t i : member_groups) {
        if (!order_groups.count(words[i + 1])) continue;
        const size_t end = i + (words[i] >> 16);
        for (size_t j = i + 2; j + 1 < end; j += 2)
            explicit_order.insert(uint64_t(words[j]) << 32 | words[j + 1]);
    }

    std::vector<uint32_t> output;
    size_t copied = 0;
    for (size_t i : matrix_strides) {
        if (!explicit_order.insert(uint64_t(words[i + 1]) << 32 | words[i + 2]).second) continue;
        if (output.empty()) output.reserve(count + 4 * matrix_strides.size());
        // GX relied on the original driver's column-major default.
        output.insert(output.end(), words + copied, words + i + 5);
        output.insert(output.end(), {(4u << 16) | SpvOpMemberDecorate, words[i + 1], words[i + 2], SpvDecorationColMajor});
        copied = i + 5;
    }
    if (!output.empty()) output.insert(output.end(), words + copied, words + count);
    return output;
}
}  // namespace

// The caller frees the replacement with free(). Count is in SPIR-V words.
extern "C" __attribute__((visibility("default")))
int nx_guest_spirv_lower(const uint32_t *words, size_t count, uint32_t **replacement, size_t *replacement_count) {
    if (count < 5 || words[0] != SpvMagicNumber) return 0;
    auto output = repair_array_strides(words, count);
    if (!output.empty()) {
        words = output.data();
        count = output.size();
    }
    if (auto matrix_layout = repair_matrix_order(words, count); !matrix_layout.empty()) {
        output.swap(matrix_layout);
        words = output.data();
        count = output.size();
    }
    if (needs_lowering(words, count)) {
        spvtools::Optimizer optimizer(words[1] <= 0x00010300u ? SPV_ENV_VULKAN_1_1 : SPV_ENV_VULKAN_1_3);
        optimizer.RegisterPass(spvtools::CreateReplaceDescArrayAccessUsingVarIndexPass());
        optimizer.RegisterPass(spvtools::CreateAggressiveDCEPass(true));
        spvtools::OptimizerOptions options;
        options.set_preserve_bindings(true);
        std::vector<uint32_t> lowered;
        if (!optimizer.Run(words, count, &lowered, options)) return -1;
        output.swap(lowered);
    }
    if (output.empty()) return 0;

    auto *result = static_cast<uint32_t *>(malloc(output.size() * sizeof(uint32_t)));
    if (!result) return -1;
    memcpy(result, output.data(), output.size() * sizeof(uint32_t));
    *replacement = result;
    *replacement_count = output.size();
    return 1;
}
