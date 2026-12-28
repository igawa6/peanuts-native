"""The non-finite texels of a float texture uploaded from guest storage go in as 0 on the Android replay
(engine/gfx/vk_android/vka_tex_upload.c finite_fix, run as it is in the production file, without a Vulkan device). Splatoon 3's Side Order reflection cube array
(R11G11B10F) came in from storage holding older bytes with NaN texels at a few face edges, which the game's blending kept and its mip chain spread. Reference: "Float textures uploaded with NaN from stale
storage" in peanuts-docs/reference/rendering.md."""
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

REPO = Path(__file__).resolve().parents[2]
SOURCE = REPO / 'engine/gfx/vk_android/vka_tex_upload.c'
PRELUDE = r'''
#include <assert.h>
#include <math.h>
#include <stdint.h>
#include <stdio.h>
#include <string.h>
#include "nvn.h"
'''
MAIN = r'''
static uint32_t rgb(uint32_t r, uint32_t g, uint32_t b) { return (r & 0x7ff) | (g & 0x7ff) << 11 | (b & 0x3ff) << 22; }
static uint64_t fix32(uint32_t fmt, uint32_t *v, size_t n) { return finite_fix(fmt, (uint8_t *)v, n * 4); }

int main(void) {
    // R11G11B10F: R and G are 5-bit exponent and 6-bit mantissa, B a 5-bit exponent and 5-bit mantissa; exponent 31 is infinity (mantissa 0) or NaN
    uint32_t px[8] = {
        rgb(0x3c0, 0x3c0, 0x1e0),            // 1.0 in every channel: kept
        rgb(0x7c1, 0x3c0, 0x1e0),            // R NaN
        rgb(0x3c0, 0x7c0, 0x1e0),            // G infinity
        rgb(0x3c0, 0x3c0, 0x3e1),            // B NaN
        rgb(0x7ff, 0x7ff, 0x3ff),            // all NaN
        rgb(0x7bf, 0x7bf, 0x3df),            // the largest finite values: kept
        0,                                    // zero: kept
        rgb(0x001, 0x001, 0x001),            // denormals: kept
    };
    uint32_t want[8] = {px[0], rgb(0, 0x3c0, 0x1e0), rgb(0x3c0, 0, 0x1e0), rgb(0x3c0, 0x3c0, 0), 0, px[5], 0, px[7]};
    assert(fix32(NVN_FORMAT_R11G11B10F, px, 8) == 4);
    for (int i = 0; i < 8; i++) assert(px[i] == want[i]);
    assert(fix32(NVN_FORMAT_R11G11B10F, px, 8) == 0);   // a second pass finds nothing

    // 16-bit floats: exponent 0x1f is infinity or NaN, the whole half goes to 0
    uint16_t h[6] = {0x3c00, 0x7c00, 0xfc00, 0x7e00, 0x7bff, 0x8001};
    assert(finite_fix(NVN_FORMAT_RGBA16F, (uint8_t *)h, sizeof h) == 3);
    assert(h[0] == 0x3c00 && h[1] == 0 && h[2] == 0 && h[3] == 0 && h[4] == 0x7bff && h[5] == 0x8001);
    uint16_t h2[2] = {0x7c01, 0x4000};
    assert(finite_fix(NVN_FORMAT_R16F, (uint8_t *)h2, sizeof h2) == 1 && h2[0] == 0 && h2[1] == 0x4000);

    // 32-bit floats
    float f[5] = {1.0f, INFINITY, -INFINITY, NAN, 3.4e38f};
    assert(finite_fix(NVN_FORMAT_RGBA32F, (uint8_t *)f, sizeof f) == 3);
    assert(f[0] == 1.0f && f[1] == 0 && f[2] == 0 && f[3] == 0 && f[4] == 3.4e38f);

    // Formats that are not float are left as they are, whatever their bits
    uint32_t u[2] = {0xffffffffu, 0x7fc00000u};
    assert(fix32(NVN_FORMAT_RGBA8, u, 2) == 0 && u[0] == 0xffffffffu && u[1] == 0x7fc00000u);
    assert(fix32(NVN_FORMAT_R32UI, u, 2) == 0 && u[1] == 0x7fc00000u);
    // A tail shorter than one texel is not read
    uint8_t tail[3] = {0xff, 0xff, 0xff};
    assert(finite_fix(NVN_FORMAT_R11G11B10F, tail, sizeof tail) == 0 && tail[0] == 0xff);
    printf("ok\n");
    return 0;
}
'''


def production_function(source):
    """finite_fix as the production file has it"""
    start = source.index('static uint64_t finite_fix(uint32_t fmt, uint8_t *p, size_t n)')
    end = source.index('static int finite_on(uint32_t fmt)')
    return source[start:end]


class UploadFinite(unittest.TestCase):
    def test_non_finite_texels_become_zero(self):
        cc = shutil.which('cc')
        if not cc:
            self.skipTest('needs a C compiler')
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp)
            (path / 'finite.c').write_text(PRELUDE + production_function(SOURCE.read_text()) + MAIN)
            build = subprocess.run([cc, '-std=c11', '-O1', '-Wall', '-Werror', '-fsanitize=undefined', '-fno-sanitize-recover=all',
                                    '-I', str(REPO / 'engine/gfx/nvn/include'), str(path / 'finite.c'), '-o', str(path / 'finite'), '-lm'],
                                   capture_output=True, text=True)
            self.assertEqual(build.returncode, 0, build.stderr)
            run = subprocess.run([str(path / 'finite')], capture_output=True, text=True)
            self.assertEqual(run.returncode, 0, run.stdout + run.stderr)

    def test_both_upload_paths_take_it(self):
        # the serial path (upload_) and the parallel one (upload_mt) run finite_fix on each piece before its copy into the image, behind finite_on (DM_VK_UPLOAD_FINITE)
        source = SOURCE.read_text()
        start = source.index('static int upload_mt(vka_img *im')
        mt = source[start:source.index('\n}\n', start)]
        self.assertIn('int fin = finite_on(d->format)', mt)
        self.assertIn('nf += finite_fix(d->format, q->s.ptr, q->pitch * q->by * q->z)', mt)
        start = source.index('static void upload_(vka_img *im, const tex_t *t, VkCommandBuffer cb, uint64_t *nbytes) {')
        serial = source[start:source.index('\n}\n', start)]
        self.assertIn('if (finite_on(d->format)) { uint64_t nf = finite_fix(d->format, s.ptr, piece);', serial)
        self.assertIn('VKA_ENV("DM_VK_UPLOAD_FINITE", 1)', source)


if __name__ == '__main__':
    unittest.main()
