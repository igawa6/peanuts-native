"""PEANUTS(upstream-candidate): Run the production packed-depth readback on a Vulkan driver, without game data.

VKA_TEST_LIBRARY selects libvulkan (or MoltenVK). The generated C fixture can also
be compiled with the NDK and run on Android. It executes the embedded shader and
the actual copy_ds function, including padded rows, layers, mips and row chunks.
"""
from pathlib import Path
import os
import shutil
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[3]


def fixture():
    source = (ROOT / 'dm/gfx/vk_android/vka_exec.c').read_text()
    code = source[source.index('static VkPipeline g_dsp_pipe;'):source.index('static VkImageAspectFlags copy_aspect(')]
    return PRE + code + CASES


PRE = r'''
#include <assert.h>
#include <dlfcn.h>
#include <math.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#define VK_NO_PROTOTYPES
#include <vulkan/vulkan_core.h>
#include "dm/gfx/vk_android/vka_depthpack_spv.h"
#define VKFUNCS(X) \
 X(CreateInstance) X(EnumeratePhysicalDevices) X(GetPhysicalDeviceProperties) X(GetPhysicalDeviceMemoryProperties) \
 X(GetPhysicalDeviceQueueFamilyProperties) X(GetPhysicalDeviceFormatProperties) X(GetPhysicalDeviceImageFormatProperties) X(CreateDevice) X(GetDeviceQueue) \
 X(CreateBuffer) X(GetBufferMemoryRequirements) X(AllocateMemory) X(BindBufferMemory) X(MapMemory) \
 X(CreateImage) X(GetImageMemoryRequirements) X(BindImageMemory) X(CreateCommandPool) X(AllocateCommandBuffers) \
 X(BeginCommandBuffer) X(EndCommandBuffer) X(QueueSubmit) X(QueueWaitIdle) X(ResetCommandPool) \
 X(CreateDescriptorSetLayout) X(DestroyDescriptorSetLayout) X(CreatePipelineLayout) X(DestroyPipelineLayout) \
 X(CreateShaderModule) X(DestroyShaderModule) X(CreateComputePipelines) X(CmdCopyImageToBuffer) X(CmdCopyBufferToImage) \
 X(CmdPipelineBarrier) X(CmdBindPipeline) X(CmdPushDescriptorSetKHR) X(CmdPushConstants) X(CmdDispatch) X(CmdCopyBuffer)
#define FIELD(n) PFN_vk##n vk##n;
static struct { VKFUNCS(FIELD) } vk;
#undef FIELD
static struct { VkDevice dev; VkPhysicalDeviceProperties props; int push_desc; } V;
static VkPhysicalDeviceMemoryProperties mem;
static VkCommandBuffer g_cb;
static unsigned invalidated, chunks;
typedef struct { VkBuffer buf; uint8_t *ptr; VkDeviceSize off; } vka_span;
typedef struct { struct { int format; } d; struct { VkFormat vk; unsigned bpb; } f; VkImage img; } vka_img;
typedef struct { struct { int xoffset, yoffset, zoffset, width, height, depth; } r; } p_copy_b2t;
#define VRED_ONCE(...) do { fprintf(stderr, __VA_ARGS__); abort(); } while (0)
#define VLOG(...) ((void)0)
#define OK(x) do { VkResult r_ = (x); if (r_) { fprintf(stderr, "line %d: %s = %d\n", __LINE__, #x, r_); abort(); } } while (0)
static unsigned type(uint32_t bits, VkFlags flags) {
    for (unsigned i = 0; i < mem.memoryTypeCount; i++) if ((bits & (1u << i)) && (mem.memoryTypes[i].propertyFlags & flags) == flags) return i;
    abort();
}
static vka_span buffer(size_t n) {
    vka_span s = {0};
    VkBufferCreateInfo bi = {VK_STRUCTURE_TYPE_BUFFER_CREATE_INFO, .size = n, .usage = VK_BUFFER_USAGE_STORAGE_BUFFER_BIT | VK_BUFFER_USAGE_TRANSFER_SRC_BIT | VK_BUFFER_USAGE_TRANSFER_DST_BIT};
    OK(vk.vkCreateBuffer(V.dev, &bi, NULL, &s.buf));
    VkMemoryRequirements mr; vk.vkGetBufferMemoryRequirements(V.dev, s.buf, &mr);
    VkMemoryAllocateInfo ai = {VK_STRUCTURE_TYPE_MEMORY_ALLOCATE_INFO, .allocationSize = mr.size, .memoryTypeIndex = type(mr.memoryTypeBits, VK_MEMORY_PROPERTY_HOST_VISIBLE_BIT | VK_MEMORY_PROPERTY_HOST_COHERENT_BIT)};
    VkDeviceMemory m; OK(vk.vkAllocateMemory(V.dev, &ai, NULL, &m)); OK(vk.vkBindBufferMemory(V.dev, s.buf, m, 0));
    OK(vk.vkMapMemory(V.dev, m, 0, n, 0, (void **)&s.ptr)); memset(s.ptr, 0xCD, n); return s;
}
static int vka_scratch(VkDeviceSize n, VkDeviceSize a, vka_span *s) {
    *s = buffer(n + 2 * a); s->off = a; s->ptr += a; chunks++; return 1;
}
static void vka_barrier(VkCommandBuffer cb) {
    VkMemoryBarrier b = {VK_STRUCTURE_TYPE_MEMORY_BARRIER, .srcAccessMask = VK_ACCESS_MEMORY_WRITE_BIT, .dstAccessMask = VK_ACCESS_MEMORY_READ_BIT | VK_ACCESS_MEMORY_WRITE_BIT};
    vk.vkCmdPipelineBarrier(cb, VK_PIPELINE_STAGE_ALL_COMMANDS_BIT, VK_PIPELINE_STAGE_ALL_COMMANDS_BIT, 0, 1, &b, 0, NULL, 0, NULL);
}
static void vka_dyn_invalidate(void) { invalidated++; }
'''

CASES = r'''
static void run(VkQueue q, VkCommandPool pool, int format, VkFormat actual, int is3d, int small, int limited, int padded) {
    VkFormatProperties fp; extern VkPhysicalDevice gpu; vk.vkGetPhysicalDeviceFormatProperties(gpu, actual, &fp);
    if (!(fp.optimalTilingFeatures & VK_FORMAT_FEATURE_DEPTH_STENCIL_ATTACHMENT_BIT)) { printf("skip unsupported format %u\n", actual); return; }
    unsigned w = 9, h = 7, layers = 3, bpp = format == 0x35 ? 4 : 8, n = w * h;
    vka_img im = {.d.format = format, .f = {actual, bpp}};
    VkImageCreateInfo ii = {VK_STRUCTURE_TYPE_IMAGE_CREATE_INFO, .imageType = is3d ? VK_IMAGE_TYPE_3D : VK_IMAGE_TYPE_2D, .format = actual,
        .extent = {w * 2, h * 2, is3d ? layers * 2 : 1}, .mipLevels = 2, .arrayLayers = is3d ? 1 : layers,
        .samples = VK_SAMPLE_COUNT_1_BIT, .tiling = VK_IMAGE_TILING_OPTIMAL, .usage = VK_IMAGE_USAGE_TRANSFER_SRC_BIT | VK_IMAGE_USAGE_TRANSFER_DST_BIT};
    VkImageFormatProperties ip;
    if (vk.vkGetPhysicalDeviceImageFormatProperties(gpu, actual, ii.imageType, ii.tiling, ii.usage, 0, &ip) == VK_ERROR_FORMAT_NOT_SUPPORTED) { printf("skip unsupported %uD format %u\n", is3d ? 3 : 2, actual); return; }
    OK(vk.vkCreateImage(V.dev, &ii, NULL, &im.img));
    VkMemoryRequirements mr; vk.vkGetImageMemoryRequirements(V.dev, im.img, &mr);
    VkMemoryAllocateInfo ai = {VK_STRUCTURE_TYPE_MEMORY_ALLOCATE_INFO, .allocationSize = mr.size, .memoryTypeIndex = type(mr.memoryTypeBits, 0)};
    VkDeviceMemory m; OK(vk.vkAllocateMemory(V.dev, &ai, NULL, &m)); OK(vk.vkBindImageMemory(V.dev, im.img, m, 0));
    VkCommandBufferBeginInfo bi = {VK_STRUCTURE_TYPE_COMMAND_BUFFER_BEGIN_INFO}; OK(vk.vkBeginCommandBuffer(g_cb, &bi));
    VkImageMemoryBarrier ib = {VK_STRUCTURE_TYPE_IMAGE_MEMORY_BARRIER, .dstAccessMask = VK_ACCESS_TRANSFER_WRITE_BIT,
        .oldLayout = VK_IMAGE_LAYOUT_UNDEFINED, .newLayout = VK_IMAGE_LAYOUT_GENERAL, .srcQueueFamilyIndex = VK_QUEUE_FAMILY_IGNORED, .dstQueueFamilyIndex = VK_QUEUE_FAMILY_IGNORED,
        .image = im.img, .subresourceRange = {VK_IMAGE_ASPECT_DEPTH_BIT | VK_IMAGE_ASPECT_STENCIL_BIT, 0, 2, 0, is3d ? 1 : layers}};
    vk.vkCmdPipelineBarrier(g_cb, VK_PIPELINE_STAGE_TOP_OF_PIPE_BIT, VK_PIPELINE_STAGE_TRANSFER_BIT, 0, 0, NULL, 0, NULL, 1, &ib);
    uint32_t depth[3][63]; uint8_t stencil[3][63];
    for (unsigned z = 0; z < layers; z++) {
        vka_span input = buffer(n * 5 + 4);
        for (unsigned i = 0; i < n; i++) {
            // Endpoints, near/far values and nonzero stencil; also non-uniform values catch pixel/layer/row swaps.
            unsigned v = (i + z) % 5; float f = v / 4.0f;
            depth[z][i] = v == 4 ? 0xffffff : v * 0x400000;
            stencil[z][i] = (i * 13 + z * 29) & 255;
            if (actual == VK_FORMAT_D24_UNORM_S8_UINT) memcpy(input.ptr + i * 4, &depth[z][i], 4);
            else memcpy(input.ptr + i * 4, &f, 4);
            input.ptr[n * 4 + i] = stencil[z][i];
        }
        VkBufferImageCopy rg[2] = {{0, 0, 0, {VK_IMAGE_ASPECT_DEPTH_BIT, 1, is3d ? 0 : z, 1}, {0, 0, is3d ? (int)z : 0}, {w, h, 1}}};
        rg[1] = rg[0]; rg[1].bufferOffset = n * 4; rg[1].imageSubresource.aspectMask = VK_IMAGE_ASPECT_STENCIL_BIT;
        vk.vkCmdCopyBufferToImage(g_cb, input.buf, im.img, VK_IMAGE_LAYOUT_GENERAL, 2, rg);
    }
    vka_barrier(g_cb);
    p_copy_b2t c = {.r = {1, 2, 1, small ? 1 : 7, small ? 1 : 4, 2}};
    size_t row = c.r.width * bpp + (padded ? 12 : 0), img = row * c.r.height + 20, size = 64 + 2 * img;
    vka_span out = buffer(size); uint8_t *expect = malloc(size); memset(expect, 0xCD, size);
    for (int z = 0; z < 2; z++) for (int y = 0; y < c.r.height; y++) for (int x = 0; x < c.r.width; x++) {
        unsigned i = (y + 2) * w + x + 1, s = stencil[z + 1][i];
        uint32_t d = depth[z + 1][i], words[2];
        if (bpp == 8) { float f = ((i + z + 1) % 5) / 4.0f; memcpy(words, &f, 4); words[1] = s; }
        else {
            if (actual == VK_FORMAT_D32_SFLOAT_S8_UINT) { float f = ((i + z + 1) % 5) / 4.0f; d = (uint32_t)nearbyintf(f * 16777215.0f); }
            // NVN's packed readback has depth in bits 31:8, stencil in bits 7:0; Vulkan's depth aspect has depth in bits 23:0.
            words[0] = (d << 8) | s;
        }
        memcpy(expect + 32 + z * img + y * row + x * bpp, words, bpp);
    }
    uint32_t real_range = V.props.limits.maxStorageBufferRange;
    uint32_t real_groups = V.props.limits.maxComputeWorkGroupCount[0];
    if (limited) { V.props.limits.maxStorageBufferRange = V.props.limits.optimalBufferCopyOffsetAlignment + 96; V.props.limits.maxComputeWorkGroupCount[0] = 1; }
    unsigned start = invalidated, old_chunks = chunks;
    copy_ds(&c, &im, 1, 0, out.buf, 32, row, img, 2, is3d);
    V.props.limits.maxStorageBufferRange = real_range; V.props.limits.maxComputeWorkGroupCount[0] = real_groups;
    assert(invalidated > start && invalidated - start == chunks - old_chunks);
    if (limited && !small) assert(chunks - old_chunks > 2);
    VkMemoryBarrier hb = {VK_STRUCTURE_TYPE_MEMORY_BARRIER, .srcAccessMask = VK_ACCESS_MEMORY_WRITE_BIT, .dstAccessMask = VK_ACCESS_HOST_READ_BIT};
    vk.vkCmdPipelineBarrier(g_cb, VK_PIPELINE_STAGE_ALL_COMMANDS_BIT, VK_PIPELINE_STAGE_HOST_BIT, 0, 1, &hb, 0, NULL, 0, NULL);
    OK(vk.vkEndCommandBuffer(g_cb));
    VkSubmitInfo si = {VK_STRUCTURE_TYPE_SUBMIT_INFO, .commandBufferCount = 1, .pCommandBuffers = &g_cb}; OK(vk.vkQueueSubmit(q, 1, &si, VK_NULL_HANDLE)); OK(vk.vkQueueWaitIdle(q));
    for (size_t i = 0; i < size; i++) if (out.ptr[i] != expect[i]) { fprintf(stderr, "mismatch fmt %#x actual %u 3d %d small %d limited %d byte %zu: %02x expected %02x\n", format, actual, is3d, small, limited, i, out.ptr[i], expect[i]); abort(); }
    free(expect); OK(vk.vkResetCommandPool(V.dev, pool, 0));
    printf("PASS format %#x Vulkan %u 3d=%d small=%d chunked=%d\n", format, actual, is3d, small, limited);
}
VkPhysicalDevice gpu;
int main(int argc, char **argv) {
    assert(argc == 2); void *lib = dlopen(argv[1], RTLD_NOW | RTLD_LOCAL); if (!lib) { fprintf(stderr, "%s\n", dlerror()); return 1; }
    PFN_vkGetInstanceProcAddr get = (PFN_vkGetInstanceProcAddr)dlsym(lib, "vkGetInstanceProcAddr"); assert(get);
    vk.vkCreateInstance = (PFN_vkCreateInstance)get(NULL, "vkCreateInstance"); assert(vk.vkCreateInstance);
    VkApplicationInfo app = {VK_STRUCTURE_TYPE_APPLICATION_INFO, .pApplicationName = "depthpack regression", .apiVersion = VK_API_VERSION_1_1};
    VkInstanceCreateInfo ci = {VK_STRUCTURE_TYPE_INSTANCE_CREATE_INFO, .pApplicationInfo = &app}; VkInstance instance; OK(vk.vkCreateInstance(&ci, NULL, &instance));
#define LOAD(n) if (!vk.vk##n) vk.vk##n = (PFN_vk##n)get(instance, "vk" #n); assert(vk.vk##n);
    VKFUNCS(LOAD)
#undef LOAD
    uint32_t count = 1; OK(vk.vkEnumeratePhysicalDevices(instance, &count, &gpu)); assert(count);
    vk.vkGetPhysicalDeviceProperties(gpu, &V.props); vk.vkGetPhysicalDeviceMemoryProperties(gpu, &mem); printf("GPU %s\n", V.props.deviceName);
    uint32_t nq = 0; vk.vkGetPhysicalDeviceQueueFamilyProperties(gpu, &nq, NULL); VkQueueFamilyProperties *qp = calloc(nq, sizeof *qp); vk.vkGetPhysicalDeviceQueueFamilyProperties(gpu, &nq, qp);
    unsigned qi; for (qi = 0; qi < nq; qi++) if ((qp[qi].queueFlags & (VK_QUEUE_GRAPHICS_BIT | VK_QUEUE_COMPUTE_BIT)) == (VK_QUEUE_GRAPHICS_BIT | VK_QUEUE_COMPUTE_BIT)) break; assert(qi < nq); free(qp);
    float priority = 1; VkDeviceQueueCreateInfo dqi = {VK_STRUCTURE_TYPE_DEVICE_QUEUE_CREATE_INFO, .queueFamilyIndex = qi, .queueCount = 1, .pQueuePriorities = &priority};
    const char *extensions[] = {VK_KHR_PUSH_DESCRIPTOR_EXTENSION_NAME};
    VkDeviceCreateInfo di = {VK_STRUCTURE_TYPE_DEVICE_CREATE_INFO, .queueCreateInfoCount = 1, .pQueueCreateInfos = &dqi, .enabledExtensionCount = 1, .ppEnabledExtensionNames = extensions}; OK(vk.vkCreateDevice(gpu, &di, NULL, &V.dev)); V.push_desc = 1;
    VkQueue q; vk.vkGetDeviceQueue(V.dev, qi, 0, &q);
    VkCommandPoolCreateInfo pi = {VK_STRUCTURE_TYPE_COMMAND_POOL_CREATE_INFO, .queueFamilyIndex = qi}; VkCommandPool pool; OK(vk.vkCreateCommandPool(V.dev, &pi, NULL, &pool));
    VkCommandBufferAllocateInfo ca = {VK_STRUCTURE_TYPE_COMMAND_BUFFER_ALLOCATE_INFO, .commandPool = pool, .level = VK_COMMAND_BUFFER_LEVEL_PRIMARY, .commandBufferCount = 1}; OK(vk.vkAllocateCommandBuffers(V.dev, &ca, &g_cb));
    for (int td = 0; td < 2; td++) for (int small = 0; small < 2; small++) for (int limited = 0; limited < 2; limited++) for (int padded = 0; padded < 2; padded++) {
        run(q, pool, 0x35, VK_FORMAT_D24_UNORM_S8_UINT, td, small, limited, padded);
        run(q, pool, 0x35, VK_FORMAT_D32_SFLOAT_S8_UINT, td, small, limited, padded);
        run(q, pool, 0x36, VK_FORMAT_D32_SFLOAT_S8_UINT, td, small, limited, padded);
    }
    puts("depth/stencil readback checks passed"); return 0;
}
'''


class DepthPack(unittest.TestCase):
    @unittest.skipUnless(shutil.which('cc') and os.environ.get('VKA_TEST_LIBRARY'), 'VKA_TEST_LIBRARY and a C compiler required')
    def test_gpu_readback(self):
        with tempfile.TemporaryDirectory() as td:
            src = Path(td) / 'readback.c'
            exe = Path(td) / 'readback'
            src.write_text(fixture())
            subprocess.run(['cc', '-std=gnu11', '-O1', '-g', '-I', str(ROOT), '-I', str(ROOT / 'dm/third_party/vulkan-headers/include'), str(src), '-o', str(exe), '-ldl', '-lm'], check=True)
            subprocess.run([str(exe), os.environ['VKA_TEST_LIBRARY']], check=True, timeout=60)


if __name__ == '__main__':
    unittest.main()
