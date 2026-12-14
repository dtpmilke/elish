#include <vulkan/vulkan_core.h>

#include <array>
#include <charconv>
#include <chrono>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <stdexcept>
#include <string_view>
#include <vector>

#include "vertex_spirv.h"
#include "fragment_spirv.h"

namespace {
constexpr uint32_t width = 64;
constexpr uint32_t height = 64;
constexpr VkDeviceSize imageBytes = width * height * 4;
constexpr VkFormat format = VK_FORMAT_R8G8B8A8_UNORM;
constexpr VkImageSubresourceRange colorRange{VK_IMAGE_ASPECT_COLOR_BIT, 0, 1, 0, 1};

void check(VkResult result, const char* operation)
{
    if (result != VK_SUCCESS) {
        std::fprintf(stderr, "%s returned VkResult %d\n", operation, result);
        throw std::runtime_error(operation);
    }
}

struct Resources {
    VkInstance instance{};
    VkDevice device{};
    VkImage image{};
    VkDeviceMemory imageMemory{};
    VkImageView view{};
    VkBuffer readback{};
    VkDeviceMemory readbackMemory{};
    VkPipelineLayout layout{};
    VkShaderModule vertex{};
    VkShaderModule fragment{};
    VkPipeline pipeline{};
    VkCommandPool pool{};
    VkFence fence{};
    void* mapped{};

    ~Resources()
    {
        if (device) {
            if (mapped) vkUnmapMemory(device, readbackMemory);
            if (fence) vkDestroyFence(device, fence, nullptr);
            if (pool) vkDestroyCommandPool(device, pool, nullptr);
            if (pipeline) vkDestroyPipeline(device, pipeline, nullptr);
            if (fragment) vkDestroyShaderModule(device, fragment, nullptr);
            if (vertex) vkDestroyShaderModule(device, vertex, nullptr);
            if (layout) vkDestroyPipelineLayout(device, layout, nullptr);
            if (readback) vkDestroyBuffer(device, readback, nullptr);
            if (readbackMemory) vkFreeMemory(device, readbackMemory, nullptr);
            if (view) vkDestroyImageView(device, view, nullptr);
            if (image) vkDestroyImage(device, image, nullptr);
            if (imageMemory) vkFreeMemory(device, imageMemory, nullptr);
            vkDestroyDevice(device, nullptr);
        }
        if (instance) vkDestroyInstance(instance, nullptr);
    }
};

struct DeviceInfo {
    VkPhysicalDevice physical{};
    VkPhysicalDeviceProperties properties{};
    VkDriverId driver{};
};

bool isA650Turnip(const DeviceInfo& device)
{
    const auto& properties = device.properties;
    return device.driver == VK_DRIVER_ID_MESA_TURNIP &&
           properties.deviceType == VK_PHYSICAL_DEVICE_TYPE_INTEGRATED_GPU &&
           properties.vendorID == 0x5143 &&
           (properties.deviceID & 0xffffff00u) == 0x06050000u;
}

void printDevice(const DeviceInfo& device)
{
    const auto& properties = device.properties;
    std::printf("GPU %04x:%08x driverID=%u type=%u API=%u.%u.%u %s%s\n",
                properties.vendorID, properties.deviceID, static_cast<unsigned>(device.driver),
                static_cast<unsigned>(properties.deviceType), VK_API_VERSION_MAJOR(properties.apiVersion),
                VK_API_VERSION_MINOR(properties.apiVersion), VK_API_VERSION_PATCH(properties.apiVersion),
                properties.deviceName, isA650Turnip(device) ? " [A650 Turnip]" : "");
}

std::vector<DeviceInfo> enumerate(VkInstance instance)
{
    uint32_t count = 0;
    check(vkEnumeratePhysicalDevices(instance, &count, nullptr), "enumerate device count");
    std::vector<VkPhysicalDevice> devices(count);
    if (count) check(vkEnumeratePhysicalDevices(instance, &count, devices.data()), "enumerate devices");

    std::vector<DeviceInfo> result;
    for (uint32_t index = 0; index < count; ++index) {
        const VkPhysicalDevice physical = devices[index];
        VkPhysicalDeviceProperties properties{};
        vkGetPhysicalDeviceProperties(physical, &properties);
        VkPhysicalDeviceDriverProperties driver{.sType = VK_STRUCTURE_TYPE_PHYSICAL_DEVICE_DRIVER_PROPERTIES};
        if (properties.apiVersion >= VK_API_VERSION_1_2) {
            VkPhysicalDeviceProperties2 details{.sType = VK_STRUCTURE_TYPE_PHYSICAL_DEVICE_PROPERTIES_2, .pNext = &driver};
            vkGetPhysicalDeviceProperties2(physical, &details);
        }
        result.push_back({physical, properties, driver.driverID});
    }
    return result;
}

uint32_t graphicsQueue(VkPhysicalDevice physical)
{
    uint32_t count = 0;
    vkGetPhysicalDeviceQueueFamilyProperties(physical, &count, nullptr);
    std::vector<VkQueueFamilyProperties> families(count);
    vkGetPhysicalDeviceQueueFamilyProperties(physical, &count, families.data());
    for (uint32_t index = 0; index < count; ++index) {
        if (families[index].queueCount && (families[index].queueFlags & VK_QUEUE_GRAPHICS_BIT)) return index;
    }
    throw std::runtime_error("No graphics queue");
}

uint32_t memoryType(const VkPhysicalDeviceMemoryProperties& memory, uint32_t types,
                    VkMemoryPropertyFlags required)
{
    for (uint32_t index = 0; index < memory.memoryTypeCount; ++index) {
        if ((types & (1u << index)) && (memory.memoryTypes[index].propertyFlags & required) == required) return index;
    }
    throw std::runtime_error("No compatible memory type");
}

void createTargets(Resources& r, VkPhysicalDevice physical)
{
    VkPhysicalDeviceMemoryProperties memory{};
    vkGetPhysicalDeviceMemoryProperties(physical, &memory);

    const VkImageCreateInfo imageInfo{
        .sType = VK_STRUCTURE_TYPE_IMAGE_CREATE_INFO, .imageType = VK_IMAGE_TYPE_2D, .format = format,
        .extent = {width, height, 1}, .mipLevels = 1, .arrayLayers = 1, .samples = VK_SAMPLE_COUNT_1_BIT,
        .tiling = VK_IMAGE_TILING_OPTIMAL, .usage = VK_IMAGE_USAGE_COLOR_ATTACHMENT_BIT | VK_IMAGE_USAGE_TRANSFER_SRC_BIT,
        .sharingMode = VK_SHARING_MODE_EXCLUSIVE, .initialLayout = VK_IMAGE_LAYOUT_UNDEFINED
    };
    VkImageFormatProperties imageSupport{};
    check(vkGetPhysicalDeviceImageFormatProperties(physical, format, imageInfo.imageType, imageInfo.tiling,
                                                 imageInfo.usage, 0, &imageSupport), "query color image support");
    check(vkCreateImage(r.device, &imageInfo, nullptr, &r.image), "create color image");
    VkMemoryRequirements requirements{};
    vkGetImageMemoryRequirements(r.device, r.image, &requirements);
    VkMemoryAllocateInfo allocation{.sType = VK_STRUCTURE_TYPE_MEMORY_ALLOCATE_INFO,
                                    .allocationSize = requirements.size,
                                    .memoryTypeIndex = memoryType(memory, requirements.memoryTypeBits,
                                                                  VK_MEMORY_PROPERTY_DEVICE_LOCAL_BIT)};
    check(vkAllocateMemory(r.device, &allocation, nullptr, &r.imageMemory), "allocate color image memory");
    check(vkBindImageMemory(r.device, r.image, r.imageMemory, 0), "bind color image memory");
    const VkImageViewCreateInfo viewInfo{.sType = VK_STRUCTURE_TYPE_IMAGE_VIEW_CREATE_INFO, .image = r.image,
                                         .viewType = VK_IMAGE_VIEW_TYPE_2D, .format = format, .subresourceRange = colorRange};
    check(vkCreateImageView(r.device, &viewInfo, nullptr, &r.view), "create color image view");

    const VkBufferCreateInfo bufferInfo{.sType = VK_STRUCTURE_TYPE_BUFFER_CREATE_INFO, .size = imageBytes,
                                        .usage = VK_BUFFER_USAGE_TRANSFER_DST_BIT, .sharingMode = VK_SHARING_MODE_EXCLUSIVE};
    check(vkCreateBuffer(r.device, &bufferInfo, nullptr, &r.readback), "create readback buffer");
    vkGetBufferMemoryRequirements(r.device, r.readback, &requirements);
    allocation.allocationSize = requirements.size;
    allocation.memoryTypeIndex = memoryType(memory, requirements.memoryTypeBits, VK_MEMORY_PROPERTY_HOST_VISIBLE_BIT);
    check(vkAllocateMemory(r.device, &allocation, nullptr, &r.readbackMemory), "allocate readback memory");
    check(vkBindBufferMemory(r.device, r.readback, r.readbackMemory, 0), "bind readback memory");
}

template<size_t bytes>
void shader(VkDevice device, const unsigned char (&code)[bytes], VkShaderModule& module)
{
    static_assert(bytes % sizeof(uint32_t) == 0);
    std::array<uint32_t, bytes / sizeof(uint32_t)> words{};
    std::memcpy(words.data(), code, bytes);
    const VkShaderModuleCreateInfo info{.sType = VK_STRUCTURE_TYPE_SHADER_MODULE_CREATE_INFO,
                                        .codeSize = bytes, .pCode = words.data()};
    check(vkCreateShaderModule(device, &info, nullptr, &module), "create SPIR-V shader module");
}

void createPipeline(Resources& r)
{
    shader(r.device, vertexSpirv, r.vertex);
    shader(r.device, fragmentSpirv, r.fragment);
    const VkPipelineLayoutCreateInfo layoutInfo{.sType = VK_STRUCTURE_TYPE_PIPELINE_LAYOUT_CREATE_INFO};
    check(vkCreatePipelineLayout(r.device, &layoutInfo, nullptr, &r.layout), "create pipeline layout");
    const VkPipelineShaderStageCreateInfo stages[]{
        {.sType = VK_STRUCTURE_TYPE_PIPELINE_SHADER_STAGE_CREATE_INFO, .stage = VK_SHADER_STAGE_VERTEX_BIT,
         .module = r.vertex, .pName = "VSMain"},
        {.sType = VK_STRUCTURE_TYPE_PIPELINE_SHADER_STAGE_CREATE_INFO, .stage = VK_SHADER_STAGE_FRAGMENT_BIT,
         .module = r.fragment, .pName = "PSMain"}
    };
    const VkPipelineVertexInputStateCreateInfo vertexInput{.sType = VK_STRUCTURE_TYPE_PIPELINE_VERTEX_INPUT_STATE_CREATE_INFO};
    const VkPipelineInputAssemblyStateCreateInfo assembly{.sType = VK_STRUCTURE_TYPE_PIPELINE_INPUT_ASSEMBLY_STATE_CREATE_INFO,
                                                          .topology = VK_PRIMITIVE_TOPOLOGY_TRIANGLE_LIST};
    const VkViewport viewport{0, 0, width, height, 0, 1};
    const VkRect2D rect{{0, 0}, {width, height}};
    const VkPipelineViewportStateCreateInfo viewportState{.sType = VK_STRUCTURE_TYPE_PIPELINE_VIEWPORT_STATE_CREATE_INFO,
                                                          .viewportCount = 1, .pViewports = &viewport,
                                                          .scissorCount = 1, .pScissors = &rect};
    const VkPipelineRasterizationStateCreateInfo raster{.sType = VK_STRUCTURE_TYPE_PIPELINE_RASTERIZATION_STATE_CREATE_INFO,
                                                        .polygonMode = VK_POLYGON_MODE_FILL, .cullMode = VK_CULL_MODE_NONE,
                                                        .frontFace = VK_FRONT_FACE_COUNTER_CLOCKWISE, .lineWidth = 1};
    const VkPipelineMultisampleStateCreateInfo samples{.sType = VK_STRUCTURE_TYPE_PIPELINE_MULTISAMPLE_STATE_CREATE_INFO,
                                                       .rasterizationSamples = VK_SAMPLE_COUNT_1_BIT};
    const VkPipelineColorBlendAttachmentState blendAttachment{
        .colorWriteMask = VK_COLOR_COMPONENT_R_BIT | VK_COLOR_COMPONENT_G_BIT |
                          VK_COLOR_COMPONENT_B_BIT | VK_COLOR_COMPONENT_A_BIT
    };
    const VkPipelineColorBlendStateCreateInfo blend{.sType = VK_STRUCTURE_TYPE_PIPELINE_COLOR_BLEND_STATE_CREATE_INFO,
                                                     .attachmentCount = 1, .pAttachments = &blendAttachment};
    const VkPipelineRenderingCreateInfo rendering{.sType = VK_STRUCTURE_TYPE_PIPELINE_RENDERING_CREATE_INFO,
                                                   .colorAttachmentCount = 1, .pColorAttachmentFormats = &format};
    const VkGraphicsPipelineCreateInfo pipeline{.sType = VK_STRUCTURE_TYPE_GRAPHICS_PIPELINE_CREATE_INFO, .pNext = &rendering,
        .stageCount = 2, .pStages = stages, .pVertexInputState = &vertexInput, .pInputAssemblyState = &assembly,
        .pViewportState = &viewportState, .pRasterizationState = &raster, .pMultisampleState = &samples,
        .pColorBlendState = &blend, .layout = r.layout, .basePipelineIndex = -1};
    check(vkCreateGraphicsPipelines(r.device, VK_NULL_HANDLE, 1, &pipeline, nullptr, &r.pipeline), "create graphics pipeline");
}

VkCommandBuffer record(Resources& r, uint32_t family)
{
    const VkCommandPoolCreateInfo poolInfo{.sType = VK_STRUCTURE_TYPE_COMMAND_POOL_CREATE_INFO, .queueFamilyIndex = family};
    check(vkCreateCommandPool(r.device, &poolInfo, nullptr, &r.pool), "create command pool");
    const VkCommandBufferAllocateInfo allocation{.sType = VK_STRUCTURE_TYPE_COMMAND_BUFFER_ALLOCATE_INFO,
        .commandPool = r.pool, .level = VK_COMMAND_BUFFER_LEVEL_PRIMARY, .commandBufferCount = 1};
    VkCommandBuffer cmd{};
    check(vkAllocateCommandBuffers(r.device, &allocation, &cmd), "allocate command buffer");
    const VkCommandBufferBeginInfo begin{.sType = VK_STRUCTURE_TYPE_COMMAND_BUFFER_BEGIN_INFO,
                                         .flags = VK_COMMAND_BUFFER_USAGE_ONE_TIME_SUBMIT_BIT};
    check(vkBeginCommandBuffer(cmd, &begin), "begin command buffer");
    VkImageMemoryBarrier transition{.sType = VK_STRUCTURE_TYPE_IMAGE_MEMORY_BARRIER,
        .dstAccessMask = VK_ACCESS_COLOR_ATTACHMENT_WRITE_BIT, .oldLayout = VK_IMAGE_LAYOUT_UNDEFINED,
        .newLayout = VK_IMAGE_LAYOUT_COLOR_ATTACHMENT_OPTIMAL,
        .srcQueueFamilyIndex = VK_QUEUE_FAMILY_IGNORED, .dstQueueFamilyIndex = VK_QUEUE_FAMILY_IGNORED,
        .image = r.image, .subresourceRange = colorRange};
    vkCmdPipelineBarrier(cmd, VK_PIPELINE_STAGE_TOP_OF_PIPE_BIT, VK_PIPELINE_STAGE_COLOR_ATTACHMENT_OUTPUT_BIT,
                         0, 0, nullptr, 0, nullptr, 1, &transition);

    VkRenderingAttachmentInfo color{.sType = VK_STRUCTURE_TYPE_RENDERING_ATTACHMENT_INFO, .imageView = r.view,
        .imageLayout = VK_IMAGE_LAYOUT_COLOR_ATTACHMENT_OPTIMAL, .loadOp = VK_ATTACHMENT_LOAD_OP_CLEAR,
        .storeOp = VK_ATTACHMENT_STORE_OP_STORE};
    color.clearValue.color.float32[2] = 1.f;
    color.clearValue.color.float32[3] = 1.f;
    const VkRenderingInfo rendering{.sType = VK_STRUCTURE_TYPE_RENDERING_INFO,
        .renderArea = {{0, 0}, {width, height}}, .layerCount = 1, .colorAttachmentCount = 1, .pColorAttachments = &color};
    vkCmdBeginRendering(cmd, &rendering);
    vkCmdBindPipeline(cmd, VK_PIPELINE_BIND_POINT_GRAPHICS, r.pipeline);
    vkCmdDraw(cmd, 3, 1, 0, 0);
    vkCmdEndRendering(cmd);

    transition.srcAccessMask = VK_ACCESS_COLOR_ATTACHMENT_WRITE_BIT;
    transition.dstAccessMask = VK_ACCESS_TRANSFER_READ_BIT;
    transition.oldLayout = VK_IMAGE_LAYOUT_COLOR_ATTACHMENT_OPTIMAL;
    transition.newLayout = VK_IMAGE_LAYOUT_TRANSFER_SRC_OPTIMAL;
    vkCmdPipelineBarrier(cmd, VK_PIPELINE_STAGE_COLOR_ATTACHMENT_OUTPUT_BIT, VK_PIPELINE_STAGE_TRANSFER_BIT,
                         0, 0, nullptr, 0, nullptr, 1, &transition);
    const VkBufferImageCopy copy{.imageSubresource = {VK_IMAGE_ASPECT_COLOR_BIT, 0, 0, 1},
                                  .imageExtent = {width, height, 1}};
    vkCmdCopyImageToBuffer(cmd, r.image, VK_IMAGE_LAYOUT_TRANSFER_SRC_OPTIMAL, r.readback, 1, &copy);
    const VkMemoryBarrier hostBarrier{.sType = VK_STRUCTURE_TYPE_MEMORY_BARRIER,
                                     .srcAccessMask = VK_ACCESS_TRANSFER_WRITE_BIT, .dstAccessMask = VK_ACCESS_HOST_READ_BIT};
    vkCmdPipelineBarrier(cmd, VK_PIPELINE_STAGE_TRANSFER_BIT, VK_PIPELINE_STAGE_HOST_BIT,
                         0, 1, &hostBarrier, 0, nullptr, 0, nullptr);
    check(vkEndCommandBuffer(cmd), "end command buffer");
    return cmd;
}

void verifyPixels(Resources& r)
{
    check(vkMapMemory(r.device, r.readbackMemory, 0, VK_WHOLE_SIZE, 0, &r.mapped), "map readback memory");
    const VkMappedMemoryRange range{.sType = VK_STRUCTURE_TYPE_MAPPED_MEMORY_RANGE,
                                    .memory = r.readbackMemory, .size = VK_WHOLE_SIZE};
    check(vkInvalidateMappedMemoryRanges(r.device, 1, &range), "invalidate readback memory");
    const auto* pixels = static_cast<const uint8_t*>(r.mapped);
    const uint8_t red[]{255, 0, 0, 255};
    const uint8_t blue[]{0, 0, 255, 255};
    unsigned drawn = 0;
    for (size_t index = 0; index < width * height; ++index) {
        const auto* pixel = pixels + index * 4;
        if (!std::memcmp(pixel, red, 4)) ++drawn;
        else if (std::memcmp(pixel, blue, 4)) throw std::runtime_error("Unexpected render target color");
    }
    if (drawn < 1100 || drawn > 1200 || std::memcmp(pixels, blue, 4) ||
        std::memcmp(pixels + ((height / 2) * width + width / 2) * 4, red, 4))
        throw std::runtime_error("Triangle coverage or sample pixels are wrong");
    std::printf("Pixels verified: %u triangle, %u clear\n", drawn, width * height - drawn);
}

void render(Resources& r, const DeviceInfo& info)
{
    if (info.properties.apiVersion < VK_API_VERSION_1_3) throw std::runtime_error("Vulkan 1.3 required");
    const uint32_t family = graphicsQueue(info.physical);
    VkPhysicalDeviceDynamicRenderingFeatures dynamic{.sType = VK_STRUCTURE_TYPE_PHYSICAL_DEVICE_DYNAMIC_RENDERING_FEATURES};
    VkPhysicalDeviceFeatures2 features{.sType = VK_STRUCTURE_TYPE_PHYSICAL_DEVICE_FEATURES_2, .pNext = &dynamic};
    vkGetPhysicalDeviceFeatures2(info.physical, &features);
    if (!dynamic.dynamicRendering) throw std::runtime_error("Dynamic rendering unavailable");

    const float priority = 1;
    const VkDeviceQueueCreateInfo queueInfo{.sType = VK_STRUCTURE_TYPE_DEVICE_QUEUE_CREATE_INFO,
        .queueFamilyIndex = family, .queueCount = 1, .pQueuePriorities = &priority};
    const VkDeviceCreateInfo deviceInfo{.sType = VK_STRUCTURE_TYPE_DEVICE_CREATE_INFO, .pNext = &dynamic,
                                        .queueCreateInfoCount = 1, .pQueueCreateInfos = &queueInfo};
    check(vkCreateDevice(info.physical, &deviceInfo, nullptr, &r.device), "create Vulkan device");
    VkQueue queue{};
    vkGetDeviceQueue(r.device, family, 0, &queue);
    createTargets(r, info.physical);
    createPipeline(r);
    const VkCommandBuffer cmd = record(r, family);
    const VkFenceCreateInfo fenceInfo{.sType = VK_STRUCTURE_TYPE_FENCE_CREATE_INFO};
    check(vkCreateFence(r.device, &fenceInfo, nullptr, &r.fence), "create fence");
    const VkSubmitInfo submit{.sType = VK_STRUCTURE_TYPE_SUBMIT_INFO, .commandBufferCount = 1, .pCommandBuffers = &cmd};

    std::printf("Submitting offscreen draw and readback on graphics queue %u\n", family);
    std::fflush(stdout);
    const auto start = std::chrono::steady_clock::now();
    check(vkQueueSubmit(queue, 1, &submit, r.fence), "submit graphics work");
    const VkResult waited = vkWaitForFences(r.device, 1, &r.fence, VK_TRUE, 5000000000ull);
    if (waited != VK_SUCCESS) {
        std::fprintf(stderr, "Fence wait returned VkResult %d; exiting with outstanding work\n", waited);
        std::fflush(nullptr);
        std::_Exit(1);
    }
    const std::chrono::duration<double, std::milli> elapsed = std::chrono::steady_clock::now() - start;
    std::printf("Vulkan fence signaled after %.3f ms (submit and wait)\n", elapsed.count());
    verifyPixels(r);
}

bool parseHex(std::string_view value, uint32_t& result)
{
    const auto parsed = std::from_chars(value.data(), value.data() + value.size(), result, 16);
    return parsed.ec == std::errc{} && parsed.ptr == value.data() + value.size();
}
}

int main(int argc, char** argv)
{
    const std::string_view mode = argc > 1 ? argv[1] : "--a650";
    const bool list = argc <= 2 && mode == "--list";
    const bool target = argc <= 2 && mode == "--a650";
    uint32_t vendor = 0, chip = 0;
    const bool hostCheck = argc == 4 && mode == "--host-check" && parseHex(argv[2], vendor) && parseHex(argv[3], chip);
    if (!list && !target && !hostCheck) {
        std::fprintf(stderr, "Usage: vulkan-triangle [--list | --a650 | --host-check vendorHex deviceHex]\n");
        return 2;
    }

    try {
        Resources r;
        const VkApplicationInfo application{.sType = VK_STRUCTURE_TYPE_APPLICATION_INFO,
            .pApplicationName = "Elish Vulkan triangle", .apiVersion = VK_API_VERSION_1_3};
        const VkInstanceCreateInfo instance{.sType = VK_STRUCTURE_TYPE_INSTANCE_CREATE_INFO, .pApplicationInfo = &application};
        check(vkCreateInstance(&instance, nullptr, &r.instance), "create Vulkan instance");
        const auto devices = enumerate(r.instance);
        const DeviceInfo* selected = nullptr;
        for (const auto& device : devices) {
            printDevice(device);
            if (list) continue;
            const auto& properties = device.properties;
            const bool match = target ? isA650Turnip(device) :
                properties.vendorID == vendor && properties.deviceID == chip &&
                (properties.deviceType == VK_PHYSICAL_DEVICE_TYPE_INTEGRATED_GPU ||
                 properties.deviceType == VK_PHYSICAL_DEVICE_TYPE_DISCRETE_GPU);
            if (match) {
                if (selected) throw std::runtime_error("Multiple matching adapters");
                selected = &device;
            }
        }
        if (list) return 0;
        if (!selected) {
            std::fprintf(stderr, "Required %s adapter missing; no queue submission\n", target ? "A650 Turnip" : "host hardware");
            return 3;
        }
        render(r, *selected);
        std::puts(target ? "PASS: A650 Turnip Vulkan draw and readback" : "PASS: host Vulkan draw and readback");
        return 0;
    } catch (const std::exception& failure) {
        std::fprintf(stderr, "FAIL: %s\n", failure.what());
        return 1;
    }
}
