"""Exercise first-use failures in the Vulkan 2D depth placeholder."""
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[3]


class DepthPlaceholder(unittest.TestCase):
    @unittest.skipUnless(shutil.which("cc"), "C compiler required")
    def test_recovers_after_image_and_view_failures(self):
        src = (ROOT / "dm/gfx/vk_android/vka_tex.c").read_text()
        start = src.index("static VkImageView g_depth_placeholder;")
        end = src.index("// A shader's binding names the shape", start)
        fixture = r"""
        #include <assert.h>
        #include <pthread.h>
        #include <stdint.h>
        #include "dm/gfx/nvn/include/nvn.h"
        #include "dm/gfx/nvn/nvn_tex.h"
        #include "dm/third_party/vulkan-headers/include/vulkan/vulkan_core.h"

        typedef struct { nvn_texdesc d; nvn_texlayout L; uint64_t serial; } tex_t;
        typedef struct { uint32_t smap_n; } vka_img;
        #define VKA_SMAP_IM vka_img
        #include "dm/gfx/vk_android/vka_smap.h"

        static pthread_mutex_t g_tmu = PTHREAD_MUTEX_INITIALIZER;
        static vksm images;
        static vka_img image;
        static int creates, views, holds;
        static void map_del(uint64_t serial) {
            vksm_del(&images, serial);
        }
        void nvn_tex_layout(const nvn_texdesc *d, nvn_texlayout *l) {
            assert(d->target == NVN_TEXTURE_TARGET_2D && d->format == NVN_FORMAT_DEPTH16);
            assert(d->width == 1 && d->height == 1 && d->depth == 1 && d->levels == 1);
            (void)l;
        }
        static uint64_t nvn_new_serial(void) {
            static uint64_t serial;
            return ++serial;
        }
        static vka_img *vka_tex_get(const tex_t *t, VkCommandBuffer cb) {
            assert(cb);
            smap_ent *cached = vksm_get(&images, t->serial);
            if (cached) return cached->im;
            vka_img *im = ++creates == 1 ? NULL : &image;
            assert(vksm_put(&images, t->serial, im));
            return im;
        }
        static vka_img *vka_tex_ref(vka_img *im) {
            assert(im == &image);
            holds++;
            return im;
        }
        static VkImageView vka_view(vka_img *im, VkFormat fmt, VkImageViewType type,
                VkImageAspectFlags aspect, uint32_t level, uint32_t levels,
                uint32_t layer, uint32_t layers, const VkComponentMapping *swizzle) {
            assert(im == &image && fmt == VK_FORMAT_D16_UNORM);
            assert(type == VK_IMAGE_VIEW_TYPE_2D && aspect == VK_IMAGE_ASPECT_DEPTH_BIT);
            assert(level == 0 && levels == 1 && layer == 0 && layers == 1 && !swizzle);
            return ++views == 1 ? VK_NULL_HANDLE : (VkImageView)(uintptr_t)1;
        }
        """
        main = r"""
        int main(void) {
            VkCommandBuffer cb = (VkCommandBuffer)(uintptr_t)1;
            depth_placeholder_init(cb);
            assert(!g_depth_placeholder && creates == 1 && views == 0);
            depth_placeholder_init(cb);
            assert(!g_depth_placeholder && creates == 2 && views == 1 && holds == 1);
            depth_placeholder_init(cb);
            assert(g_depth_placeholder && creates == 2 && views == 2 && holds == 1);
            depth_placeholder_init(cb);
            assert(creates == 2 && views == 2 && holds == 1 && images.live == 1);
            free(images.e);
            return 0;
        }
        """
        with tempfile.TemporaryDirectory() as tmp:
            source = Path(tmp) / "test.c"
            exe = Path(tmp) / "test"
            source.write_text(fixture + src[start:end] + main)
            build = subprocess.run(
                ["cc", "-std=c11", "-pthread", "-I", str(ROOT),
                 "-I", str(ROOT / "dm/third_party/vulkan-headers/include"), str(source), "-o", str(exe)],
                capture_output=True, text=True, timeout=15,
            )
            self.assertEqual(build.returncode, 0, build.stderr)
            result = subprocess.run([str(exe)], capture_output=True, text=True, timeout=5)
            self.assertEqual(result.returncode, 0, result.stderr)


if __name__ == "__main__":
    unittest.main()
