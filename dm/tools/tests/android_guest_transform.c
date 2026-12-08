// Dispatch the synthetic transform shader through the Android guest bridge.
#include <openssl/sha.h>
#include <vulkan/vulkan.h>
#define main swapchain_test_main
#include "android_guest_swapchain.c"
#undef main

void plat_sha256(const void *data, size_t size, uint8_t out[32]) {
    SHA256(data, size, out);
}

#define VK(s) .sType = VK_STRUCTURE_TYPE_##s
#define CHECK(call) do { VkResult result = (call); if (result != VK_SUCCESS) { \
    fprintf(stderr, "%s: %d\n", #call, result); exit(1); } } while (0)

int main(int argc, char **argv) {
    if (argc != 3) {
        fprintf(stderr, "usage: %s <shader.spv> <label>\n", argv[0]);
        return 1;
    }
    VkInstance instance;
    VkApplicationInfo app = { VK(APPLICATION_INFO), .apiVersion = VK_API_VERSION_1_2 };
    VkInstanceCreateInfo instance_info = { VK(INSTANCE_CREATE_INFO), .pApplicationInfo = &app };
    CHECK(vkCreateInstance(&instance_info, NULL, &instance));
    uint32_t count = 1;
    VkPhysicalDevice physical;
    CHECK(vkEnumeratePhysicalDevices(instance, &count, &physical));
    if (!count) return 1;
    VkPhysicalDeviceProperties props;
    vkGetPhysicalDeviceProperties(physical, &props);
    puts(props.deviceName);
    vkGetPhysicalDeviceQueueFamilyProperties(physical, &count, NULL);
    VkQueueFamilyProperties *families = calloc(count, sizeof *families);
    vkGetPhysicalDeviceQueueFamilyProperties(physical, &count, families);
    uint32_t family = 0;
    while (family < count && !(families[family].queueFlags & VK_QUEUE_COMPUTE_BIT)) ++family;
    free(families);
    if (family == count) return 1;
    const float priority = 1.0f;
    VkDeviceQueueCreateInfo queue_info = { VK(DEVICE_QUEUE_CREATE_INFO), .queueFamilyIndex = family,
        .queueCount = 1, .pQueuePriorities = &priority };
    VkPhysicalDeviceFeatures features = { .shaderUniformBufferArrayDynamicIndexing = VK_TRUE };
    VkDeviceCreateInfo device_info = { VK(DEVICE_CREATE_INFO),
        .pEnabledFeatures = &features, .queueCreateInfoCount = 1,
        .pQueueCreateInfos = &queue_info };
    VkDevice device;
    CHECK(vkCreateDevice(physical, &device_info, NULL, &device));
    VkQueue queue;
    vkGetDeviceQueue(device, family, 0, &queue);

    VkBuffer buffer;
    const VkDeviceSize width = 512;
    const VkDeviceSize align = props.limits.minUniformBufferOffsetAlignment;
    const VkDeviceSize step = ((width + align - 1) / align) * align;
    VkBufferCreateInfo buffer_info = { VK(BUFFER_CREATE_INFO), .size = step * 5,
        .usage = VK_BUFFER_USAGE_STORAGE_BUFFER_BIT | VK_BUFFER_USAGE_UNIFORM_BUFFER_BIT };
    CHECK(vkCreateBuffer(device, &buffer_info, NULL, &buffer));
    VkMemoryRequirements requirements;
    VkPhysicalDeviceMemoryProperties memory_props;
    vkGetBufferMemoryRequirements(device, buffer, &requirements);
    vkGetPhysicalDeviceMemoryProperties(physical, &memory_props);
    const VkMemoryPropertyFlags flags = VK_MEMORY_PROPERTY_HOST_VISIBLE_BIT | VK_MEMORY_PROPERTY_HOST_COHERENT_BIT;
    uint32_t memory_type = 0;
    while (memory_type < memory_props.memoryTypeCount &&
           (!(requirements.memoryTypeBits & (1u << memory_type)) ||
            (memory_props.memoryTypes[memory_type].propertyFlags & flags) != flags))
        ++memory_type;
    if (memory_type == memory_props.memoryTypeCount) return 1;
    VkMemoryAllocateInfo alloc = { VK(MEMORY_ALLOCATE_INFO), .allocationSize = requirements.size,
        .memoryTypeIndex = memory_type };
    VkDeviceMemory memory;
    void *mapped;
    CHECK(vkAllocateMemory(device, &alloc, NULL, &memory));
    CHECK(vkBindBufferMemory(device, buffer, memory, 0));
    CHECK(vkMapMemory(device, memory, 0, VK_WHOLE_SIZE, 0, &mapped));

    const VkDescriptorSetLayoutBinding bindings[] = {
        { .binding = 0, .descriptorType = VK_DESCRIPTOR_TYPE_STORAGE_BUFFER, .descriptorCount = 1,
          .stageFlags = VK_SHADER_STAGE_COMPUTE_BIT },
        { .binding = 1, .descriptorType = VK_DESCRIPTOR_TYPE_UNIFORM_BUFFER, .descriptorCount = 4,
          .stageFlags = VK_SHADER_STAGE_COMPUTE_BIT }
    };
    VkDescriptorSetLayoutCreateInfo set_info = { VK(DESCRIPTOR_SET_LAYOUT_CREATE_INFO),
        .bindingCount = 2, .pBindings = bindings };
    VkDescriptorSetLayout set_layout;
    CHECK(vkCreateDescriptorSetLayout(device, &set_info, NULL, &set_layout));
    VkPipelineLayoutCreateInfo layout_info = { VK(PIPELINE_LAYOUT_CREATE_INFO),
        .setLayoutCount = 1, .pSetLayouts = &set_layout };
    VkPipelineLayout layout;
    CHECK(vkCreatePipelineLayout(device, &layout_info, NULL, &layout));
    VkDescriptorPoolSize pool_sizes[] = { { VK_DESCRIPTOR_TYPE_STORAGE_BUFFER, 1 }, { VK_DESCRIPTOR_TYPE_UNIFORM_BUFFER, 4 } };
    VkDescriptorPoolCreateInfo pool_info = { VK(DESCRIPTOR_POOL_CREATE_INFO), .maxSets = 1,
        .poolSizeCount = 2, .pPoolSizes = pool_sizes };
    VkDescriptorPool pool;
    CHECK(vkCreateDescriptorPool(device, &pool_info, NULL, &pool));
    VkDescriptorSetAllocateInfo set_alloc = { VK(DESCRIPTOR_SET_ALLOCATE_INFO), .descriptorPool = pool,
        .descriptorSetCount = 1, .pSetLayouts = &set_layout };
    VkDescriptorSet set;
    CHECK(vkAllocateDescriptorSets(device, &set_alloc, &set));
    VkDescriptorBufferInfo descriptor = { .buffer = buffer, .range = width };
    VkDescriptorBufferInfo matrices[4];
    for (unsigned bank = 0; bank < 4; ++bank) {
        const VkDeviceSize offset = step * (bank + 1);
        matrices[bank] = (VkDescriptorBufferInfo){ .buffer = buffer, .offset = offset, .range = 256 };
        float *rows = (float *)((char *)mapped + offset);
        memset(rows, 0, 256);
        // Encode the descriptor slot and row in the translation component.
        for (unsigned row = 0; row < 16; ++row) rows[4 * row + 3] = 1000 * bank + row;
    }
    VkWriteDescriptorSet writes[] = {
        { VK(WRITE_DESCRIPTOR_SET), .dstSet = set, .descriptorCount = 1,
          .descriptorType = VK_DESCRIPTOR_TYPE_STORAGE_BUFFER, .pBufferInfo = &descriptor },
        { VK(WRITE_DESCRIPTOR_SET), .dstSet = set, .dstBinding = 1, .descriptorCount = 4,
          .descriptorType = VK_DESCRIPTOR_TYPE_UNIFORM_BUFFER, .pBufferInfo = matrices }
    };
    vkUpdateDescriptorSets(device, 2, writes, 0, NULL);

    VkCommandPoolCreateInfo commands_info = { VK(COMMAND_POOL_CREATE_INFO), .queueFamilyIndex = family };
    VkCommandPool commands;
    CHECK(vkCreateCommandPool(device, &commands_info, NULL, &commands));
    VkCommandBufferAllocateInfo command_alloc = { VK(COMMAND_BUFFER_ALLOCATE_INFO), .commandPool = commands,
        .level = VK_COMMAND_BUFFER_LEVEL_PRIMARY, .commandBufferCount = 1 };
    VkCommandBuffer command;
    CHECK(vkAllocateCommandBuffers(device, &command_alloc, &command));

    FILE *file = fopen(argv[1], "rb");
    uint32_t words[1024];
    if (!file) return 1;
    const size_t n = fread(words, 4, sizeof words / 4, file);
    fclose(file);
    VkShaderModuleCreateInfo shader_info = { VK(SHADER_MODULE_CREATE_INFO), .codeSize = n * 4, .pCode = words };
    VkShaderModule shader;
    fpreal_vkCreateShaderModule = vkCreateShaderModule;
    CHECK(fp_vkCreateShaderModule(device, &shader_info, NULL, &shader));
    VkComputePipelineCreateInfo pipeline_info = { VK(COMPUTE_PIPELINE_CREATE_INFO), .layout = layout,
        .stage = { VK(PIPELINE_SHADER_STAGE_CREATE_INFO), .stage = VK_SHADER_STAGE_COMPUTE_BIT,
                   .module = shader, .pName = "main" } };
    VkPipeline pipeline;
    CHECK(vkCreateComputePipelines(device, VK_NULL_HANDLE, 1, &pipeline_info, NULL, &pipeline));
    CHECK(vkResetCommandPool(device, commands, 0));
    memset(mapped, 0, width);
    VkCommandBufferBeginInfo begin = { VK(COMMAND_BUFFER_BEGIN_INFO), .flags = VK_COMMAND_BUFFER_USAGE_ONE_TIME_SUBMIT_BIT };
    CHECK(vkBeginCommandBuffer(command, &begin));
    vkCmdBindPipeline(command, VK_PIPELINE_BIND_POINT_COMPUTE, pipeline);
    vkCmdBindDescriptorSets(command, VK_PIPELINE_BIND_POINT_COMPUTE, layout, 0, 1, &set, 0, NULL);
    vkCmdDispatch(command, 1, 1, 1);
    VkMemoryBarrier barrier = { VK(MEMORY_BARRIER), .srcAccessMask = VK_ACCESS_SHADER_WRITE_BIT,
        .dstAccessMask = VK_ACCESS_HOST_READ_BIT };
    vkCmdPipelineBarrier(command, VK_PIPELINE_STAGE_COMPUTE_SHADER_BIT, VK_PIPELINE_STAGE_HOST_BIT,
        0, 1, &barrier, 0, NULL, 0, NULL);
    CHECK(vkEndCommandBuffer(command));
    VkSubmitInfo submit = { VK(SUBMIT_INFO), .commandBufferCount = 1, .pCommandBuffers = &command };
    CHECK(vkQueueSubmit(queue, 1, &submit, VK_NULL_HANDLE));
    CHECK(vkQueueWaitIdle(queue));
    const float *clip = mapped;
    unsigned wrong = 0;
    for (unsigned lane = 0; lane < 32; ++lane) {
        const float expected = 1000 * (lane % 4) + lane / 4;
        const float *actual = clip + lane * 4;
        wrong += actual[0] != expected || actual[1] != expected + 1 ||
                 actual[2] != expected + 2 || actual[3] != 1;
    }
    printf("%s: %u of 32 wrong, first four X values %.6g %.6g %.6g %.6g\n",
           argv[2], wrong, clip[0], clip[4], clip[8], clip[12]);
    vkDestroyPipeline(device, pipeline, NULL);
    vkDestroyShaderModule(device, shader, NULL);
    vkDestroyCommandPool(device, commands, NULL);
    vkDestroyDescriptorPool(device, pool, NULL);
    vkDestroyPipelineLayout(device, layout, NULL);
    vkDestroyDescriptorSetLayout(device, set_layout, NULL);
    vkDestroyBuffer(device, buffer, NULL);
    vkFreeMemory(device, memory, NULL);
    vkDestroyDevice(device, NULL);
    vkDestroyInstance(instance, NULL);
    return wrong ? 2 : 0;
}
