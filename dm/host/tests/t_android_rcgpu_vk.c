// PEANUTS: DM_VK_RC_GPU's predicate pass (dm/gfx/vk_android/selftest/rcpred.comp, SPV_RCPRED_COMP) and conditional rendering on a desktop Vulkan device (make
// android-rcgpu-vk; not part of `run`: it needs a GPU with VK_EXT_conditional_rendering and buffer device addresses, and skips without one).
// Each case, in one command buffer and in this order: the counters are written by GPU work (vkCmdFillBuffer) after the CPU wrote other values, the predicate pass reads
// them through their device addresses, and a dispatch under conditional rendering on its word writes a marker. The marker must be there exactly when NVN's comparison
// of the GPU-time values (vka_rc_pred) draws, so the predicate sees the GPU's writes in queue order and not what memory held when the commands were recorded
#define VK_NO_PROTOTYPES
#include <vulkan/vulkan_core.h>
#include "../../gfx/vk_android/vka_rcgpu.h"
#include "../../gfx/vk_android/vka_selftest_spv.h"
#include <dlfcn.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#define FNS(X) X(vkCreateDevice) X(vkGetPhysicalDeviceFeatures2) X(vkEnumerateDeviceExtensionProperties) X(vkGetPhysicalDeviceQueueFamilyProperties) \
    X(vkGetPhysicalDeviceMemoryProperties) X(vkEnumeratePhysicalDevices) X(vkGetDeviceProcAddr) X(vkDestroyInstance)
#define DFNS(X) X(vkGetDeviceQueue) X(vkCreateBuffer) X(vkGetBufferMemoryRequirements) X(vkAllocateMemory) X(vkBindBufferMemory) X(vkMapMemory) \
    X(vkGetBufferDeviceAddress) X(vkCreatePipelineLayout) X(vkCreateShaderModule) X(vkCreateComputePipelines) X(vkCreateCommandPool) X(vkAllocateCommandBuffers) \
    X(vkBeginCommandBuffer) X(vkEndCommandBuffer) X(vkCmdBindPipeline) X(vkCmdPushConstants) X(vkCmdDispatch) X(vkCmdPipelineBarrier) X(vkCmdFillBuffer) \
    X(vkCmdBeginConditionalRenderingEXT) X(vkCmdEndConditionalRenderingEXT) X(vkQueueSubmit) X(vkQueueWaitIdle) X(vkDestroyDevice)
#define DECL(f) static PFN_##f f;
FNS(DECL) DFNS(DECL)
static VkDevice dev; static VkPhysicalDevice pd;

static int mem_type(uint32_t bits, VkMemoryPropertyFlags want) {
    VkPhysicalDeviceMemoryProperties mp; vkGetPhysicalDeviceMemoryProperties(pd, &mp);
    for (uint32_t i = 0; i < mp.memoryTypeCount; i++) if ((bits >> i & 1) && (mp.memoryTypes[i].propertyFlags & want) == want) return (int)i;
    return -1;
}
static VkBuffer mkbuf(VkDeviceSize n, VkBufferUsageFlags use, void **map, VkDeviceAddress *bda) {
    VkBuffer b; VkDeviceMemory m; VkMemoryRequirements mr;
    VkBufferCreateInfo bi = {VK_STRUCTURE_TYPE_BUFFER_CREATE_INFO, .size = n, .usage = use | VK_BUFFER_USAGE_SHADER_DEVICE_ADDRESS_BIT | VK_BUFFER_USAGE_STORAGE_BUFFER_BIT | VK_BUFFER_USAGE_TRANSFER_DST_BIT};
    if (vkCreateBuffer(dev, &bi, NULL, &b)) return VK_NULL_HANDLE;
    vkGetBufferMemoryRequirements(dev, b, &mr);
    int t = mem_type(mr.memoryTypeBits, VK_MEMORY_PROPERTY_HOST_VISIBLE_BIT | VK_MEMORY_PROPERTY_HOST_COHERENT_BIT);
    VkMemoryAllocateFlagsInfo fi = {VK_STRUCTURE_TYPE_MEMORY_ALLOCATE_FLAGS_INFO, .flags = VK_MEMORY_ALLOCATE_DEVICE_ADDRESS_BIT};
    VkMemoryAllocateInfo ai = {VK_STRUCTURE_TYPE_MEMORY_ALLOCATE_INFO, .pNext = &fi, .allocationSize = mr.size, .memoryTypeIndex = (uint32_t)t};
    if (t < 0 || vkAllocateMemory(dev, &ai, NULL, &m) || vkBindBufferMemory(dev, b, m, 0) || vkMapMemory(dev, m, 0, VK_WHOLE_SIZE, 0, map)) return VK_NULL_HANDLE;
    VkBufferDeviceAddressInfo di = {VK_STRUCTURE_TYPE_BUFFER_DEVICE_ADDRESS_INFO, .buffer = b}; *bda = vkGetBufferDeviceAddress(dev, &di);
    memset(*map, 0, n);
    return b;
}
static void barrier(VkCommandBuffer cb, VkPipelineStageFlags s, VkAccessFlags sa, VkPipelineStageFlags d, VkAccessFlags da) {
    VkMemoryBarrier mb = {VK_STRUCTURE_TYPE_MEMORY_BARRIER, .srcAccessMask = sa, .dstAccessMask = da};
    vkCmdPipelineBarrier(cb, s, d, 0, 1, &mb, 0, NULL, 0, NULL);
}
static void pass(VkCommandBuffer cb, VkPipelineLayout lay, VkPipeline pipe, uint32_t flags, uint64_t a, uint64_t b, uint64_t ka, uint64_t kb, uint64_t out) {
    uint32_t pc[12] = {0};
    memcpy(pc + 0, &a, 8); memcpy(pc + 2, &b, 8); memcpy(pc + 4, &ka, 8); memcpy(pc + 6, &kb, 8); memcpy(pc + 8, &out, 8); pc[10] = flags;
    vkCmdBindPipeline(cb, VK_PIPELINE_BIND_POINT_COMPUTE, pipe);
    vkCmdPushConstants(cb, lay, VK_SHADER_STAGE_COMPUTE_BIT, 0, sizeof pc, pc);
    vkCmdDispatch(cb, 1, 1, 1);
}

int main(void) {
    void *lib = dlopen("libvulkan.so.1", RTLD_NOW);
    if (!lib) { printf("t_android_rcgpu_vk: skipped (no libvulkan)\n"); return 0; }
    PFN_vkGetInstanceProcAddr gipa = (PFN_vkGetInstanceProcAddr)dlsym(lib, "vkGetInstanceProcAddr");
    PFN_vkCreateInstance ci_ = (PFN_vkCreateInstance)gipa(NULL, "vkCreateInstance");
    VkApplicationInfo app = {VK_STRUCTURE_TYPE_APPLICATION_INFO, .apiVersion = VK_API_VERSION_1_2};
    VkInstanceCreateInfo ici = {VK_STRUCTURE_TYPE_INSTANCE_CREATE_INFO, .pApplicationInfo = &app}; VkInstance inst;
    if (!ci_ || ci_(&ici, NULL, &inst)) { printf("t_android_rcgpu_vk: skipped (no Vulkan 1.2 instance)\n"); return 0; }
#define LOADI(f) f = (PFN_##f)gipa(inst, #f);
    FNS(LOADI)
    uint32_t npd = 8; VkPhysicalDevice pds[8]; vkEnumeratePhysicalDevices(inst, &npd, pds);
    VkPhysicalDeviceConditionalRenderingFeaturesEXT fcr = {VK_STRUCTURE_TYPE_PHYSICAL_DEVICE_CONDITIONAL_RENDERING_FEATURES_EXT};
    VkPhysicalDeviceVulkan12Features f12 = {VK_STRUCTURE_TYPE_PHYSICAL_DEVICE_VULKAN_1_2_FEATURES, .pNext = &fcr};
    VkPhysicalDeviceFeatures2 f2 = {VK_STRUCTURE_TYPE_PHYSICAL_DEVICE_FEATURES_2, .pNext = &f12};
    uint32_t qf = 0; pd = VK_NULL_HANDLE;
    for (uint32_t i = 0; i < npd && !pd; i++) {
        uint32_t ne = 0; vkEnumerateDeviceExtensionProperties(pds[i], NULL, &ne, NULL);
        VkExtensionProperties *e = calloc(ne, sizeof *e); vkEnumerateDeviceExtensionProperties(pds[i], NULL, &ne, e); int has = 0;
        for (uint32_t k = 0; k < ne; k++) has |= !strcmp(e[k].extensionName, VK_EXT_CONDITIONAL_RENDERING_EXTENSION_NAME);
        free(e);
        vkGetPhysicalDeviceFeatures2(pds[i], &f2);
        if (!has || !fcr.conditionalRendering || !f12.bufferDeviceAddress) continue;
        uint32_t nq = 16; VkQueueFamilyProperties q[16]; vkGetPhysicalDeviceQueueFamilyProperties(pds[i], &nq, q);
        for (uint32_t k = 0; k < nq; k++) if (q[k].queueFlags & VK_QUEUE_COMPUTE_BIT) { qf = k; pd = pds[i]; break; }
    }
    if (!pd) { printf("t_android_rcgpu_vk: skipped (no device with conditional rendering and buffer device addresses)\n"); return 0; }
    VkPhysicalDeviceConditionalRenderingFeaturesEXT ecr = {VK_STRUCTURE_TYPE_PHYSICAL_DEVICE_CONDITIONAL_RENDERING_FEATURES_EXT, .conditionalRendering = VK_TRUE};
    VkPhysicalDeviceVulkan12Features e12 = {VK_STRUCTURE_TYPE_PHYSICAL_DEVICE_VULKAN_1_2_FEATURES, .pNext = &ecr, .bufferDeviceAddress = VK_TRUE};
    float prio = 1; VkDeviceQueueCreateInfo qci = {VK_STRUCTURE_TYPE_DEVICE_QUEUE_CREATE_INFO, .queueFamilyIndex = qf, .queueCount = 1, .pQueuePriorities = &prio};
    const char *ext = VK_EXT_CONDITIONAL_RENDERING_EXTENSION_NAME;
    VkDeviceCreateInfo dci = {VK_STRUCTURE_TYPE_DEVICE_CREATE_INFO, .pNext = &e12, .queueCreateInfoCount = 1, .pQueueCreateInfos = &qci, .enabledExtensionCount = 1, .ppEnabledExtensionNames = &ext};
    if (vkCreateDevice(pd, &dci, NULL, &dev)) { printf("FAIL: device\n"); return 1; }
#define LOADD(f) f = (PFN_##f)vkGetDeviceProcAddr(dev, #f);
    DFNS(LOADD)
    VkQueue q; vkGetDeviceQueue(dev, qf, 0, &q);

    VkPushConstantRange pcr = {VK_SHADER_STAGE_COMPUTE_BIT, 0, 48};
    VkPipelineLayoutCreateInfo li = {VK_STRUCTURE_TYPE_PIPELINE_LAYOUT_CREATE_INFO, .pushConstantRangeCount = 1, .pPushConstantRanges = &pcr}; VkPipelineLayout lay;
    VkShaderModuleCreateInfo mi = {VK_STRUCTURE_TYPE_SHADER_MODULE_CREATE_INFO, .codeSize = sizeof SPV_RCPRED_COMP, .pCode = SPV_RCPRED_COMP}; VkShaderModule m;
    VkPipeline pipe;
    if (vkCreatePipelineLayout(dev, &li, NULL, &lay) || vkCreateShaderModule(dev, &mi, NULL, &m)) { printf("FAIL: layout / module\n"); return 1; }
    VkComputePipelineCreateInfo cpi = {VK_STRUCTURE_TYPE_COMPUTE_PIPELINE_CREATE_INFO, .stage = {VK_STRUCTURE_TYPE_PIPELINE_SHADER_STAGE_CREATE_INFO, .stage = VK_SHADER_STAGE_COMPUTE_BIT, .module = m, .pName = "main"}, .layout = lay};
    if (vkCreateComputePipelines(dev, VK_NULL_HANDLE, 1, &cpi, NULL, &pipe)) { printf("FAIL: pipeline\n"); return 1; }

    enum { NC = 256 };
    void *gm, *pm, *rm; VkDeviceAddress ga, pa, ra;
    VkBuffer gb = mkbuf(NC * 32, 0, &gm, &ga), pb = mkbuf(NC * 4, VK_BUFFER_USAGE_CONDITIONAL_RENDERING_BIT_EXT, &pm, &pa), rb = mkbuf(NC * 4, 0, &rm, &ra);
    if (!gb || !pb || !rb) { printf("FAIL: buffers\n"); return 1; }
    (void)rb;
    VkCommandPoolCreateInfo cpci = {VK_STRUCTURE_TYPE_COMMAND_POOL_CREATE_INFO, .queueFamilyIndex = qf}; VkCommandPool pool; VkCommandBuffer cb;
    vkCreateCommandPool(dev, &cpci, NULL, &pool);
    VkCommandBufferAllocateInfo cai = {VK_STRUCTURE_TYPE_COMMAND_BUFFER_ALLOCATE_INFO, .commandPool = pool, .level = VK_COMMAND_BUFFER_LEVEL_PRIMARY, .commandBufferCount = 1};
    vkAllocateCommandBuffers(dev, &cai, &cb);
    VkCommandBufferBeginInfo bi = {VK_STRUCTURE_TYPE_COMMAND_BUFFER_BEGIN_INFO};
    vkBeginCommandBuffer(cb, &bi);
    static const uint32_t vals[] = {0, 1, 0xffff, 0xdeadbeef};
    uint32_t want[NC], flags[NC]; uint64_t *g = gm; int n = 0;
    for (uint32_t fl = 0; fl < 8; fl++)
        for (int i = 0; i < 4; i++) for (int j = 0; j < 4; j++) for (int w = 0; w < 2 && n < NC; w++, n++) {
            uint64_t cpu_a = 0x1111, cpu_b = 0x2222;   // what memory holds while the commands are recorded
            uint64_t gpu_a = vals[i] | (uint64_t)vals[i] << 32, gpu_b = vals[j] | (uint64_t)vals[j] << 32;   // what GPU work ahead of the condition writes (w = 1) or the CPU wrote (w = 0)
            g[4 * n] = w ? cpu_a : gpu_a; g[4 * n + 2] = w ? cpu_b : gpu_b;
            if (w) { vkCmdFillBuffer(cb, gb, 32 * (VkDeviceSize)n, 8, vals[i]); vkCmdFillBuffer(cb, gb, 32 * (VkDeviceSize)n + 16, 8, vals[j]); }
            barrier(cb, VK_PIPELINE_STAGE_ALL_COMMANDS_BIT, VK_ACCESS_MEMORY_WRITE_BIT, VK_PIPELINE_STAGE_ALL_COMMANDS_BIT, VK_ACCESS_MEMORY_READ_BIT | VK_ACCESS_MEMORY_WRITE_BIT);   // vka_barrier
            uint64_t ka = vals[(i + 1) % 4], kb = vals[(j + 2) % 4];   // the known sides' values (used where the side is not from memory)
            pass(cb, lay, pipe, fl, ga + 32 * (uint64_t)n, ga + 32 * (uint64_t)n + 16, ka, kb, pa + 4 * (uint64_t)n);
            barrier(cb, VK_PIPELINE_STAGE_COMPUTE_SHADER_BIT, VK_ACCESS_SHADER_WRITE_BIT, VK_PIPELINE_STAGE_CONDITIONAL_RENDERING_BIT_EXT, VK_ACCESS_CONDITIONAL_RENDERING_READ_BIT_EXT);
            VkConditionalRenderingBeginInfoEXT cr = {VK_STRUCTURE_TYPE_CONDITIONAL_RENDERING_BEGIN_INFO_EXT, .buffer = pb, .offset = 4 * (VkDeviceSize)n};
            vkCmdBeginConditionalRenderingEXT(cb, &cr);
            pass(cb, lay, pipe, 0, 0, 0, 7, 7, ra + 4 * (uint64_t)n);   // the "draw": flags 0 with equal known sides writes 1, if conditional rendering lets it run
            vkCmdEndConditionalRenderingEXT(cb);
            flags[n] = fl; want[n] = vka_rc_pred(fl, ka, kb, gpu_a, gpu_b);
        }
    vkEndCommandBuffer(cb);
    VkSubmitInfo si = {VK_STRUCTURE_TYPE_SUBMIT_INFO, .commandBufferCount = 1, .pCommandBuffers = &cb};
    if (vkQueueSubmit(q, 1, &si, VK_NULL_HANDLE) || vkQueueWaitIdle(q)) { printf("FAIL: submit\n"); return 1; }
    const uint32_t *pr = pm, *rr = rm; int fail = 0, drawn = 0;
    for (int k = 0; k < n; k++) {
        if (pr[k] != want[k] || rr[k] != want[k]) { if (fail++ < 8) printf("FAIL case %d flags %u: predicate %u marker %u, want %u\n", k, flags[k], pr[k], rr[k], want[k]); }
        drawn += rr[k] != 0;
    }
    vkDestroyDevice(dev, NULL); vkDestroyInstance(inst, NULL);
    if (fail) { printf("t_android_rcgpu_vk: %d of %d cases failed\n", fail, n); return 1; }
    printf("t_android_rcgpu_vk: ok (%d cases, %d drawn, half with the counters written by GPU work after recording)\n", n, drawn);
    return 0;
}
