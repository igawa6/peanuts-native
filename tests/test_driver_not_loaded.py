"""A picked GPU driver that Android could not load is reported as such (engine/gfx/vk_android/vka_driver.c vka_driver_check; #2074, #2591). libadrenotools hands the
Vulkan loader out before any driver is loaded, and its hook opens the phone's own driver when the custom one fails, so the host took the custom driver for the one in use:
its name was in the readiness facts, in the log and in the pipeline cache's file name while the phone's own driver ran.

vka_driver.c and vka_readiness.c are built as they are, with a stand-in for the Vulkan loader: its driver is in the memory maps only once an instance was made, as on Android."""
from pathlib import Path
import os
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
VKA = ROOT / 'engine/gfx/vk_android'

VKA_H = r'''
#pragma once
#define VK_NO_PROTOTYPES 1
#include <vulkan/vulkan_core.h>
#include <dlfcn.h>
#include <pthread.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#define VLOG(...) (fprintf(stderr, "[vk] " __VA_ARGS__), fputc('\n', stderr))
#define VRED(...) (fprintf(stderr, "[RED] vk: " __VA_ARGS__), fputc('\n', stderr))
#define VKA_ENV(key, def) (getenv(key) ? atoi(getenv(key)) : (def))
#define VKA_PCACHE_GEN "-fp0"
#define DECL(f) PFN_##f f;
typedef struct {
    DECL(vkCreateBuffer) DECL(vkDestroyBuffer) DECL(vkGetBufferMemoryRequirements) DECL(vkBindBufferMemory) DECL(vkAllocateMemory) DECL(vkFreeMemory) DECL(vkMapMemory)
    DECL(vkUnmapMemory) DECL(vkMapMemory2KHR) DECL(vkUnmapMemory2KHR) DECL(vkGetMemoryFdKHR) DECL(vkGetPhysicalDeviceExternalBufferProperties)
} vka_fns;
void *vka_driver_open(void);
const char *vka_driver_tag(void);
const char *vka_driver_asked(void);
void vka_driver_check(void);
FILE *test_fopen(const char *path, const char *mode);
void *test_dlopen(const char *path, int mode);
void *test_dlsym(void *lib, const char *name);
#ifndef TEST_MAIN
#define fopen test_fopen
#define dlopen test_dlopen
#define dlsym test_dlsym
#endif
'''

MAIN = r'''
#define TEST_MAIN
#include "vka.h"
#include <fcntl.h>
#include <sys/mman.h>
int nxhost_vk_readiness(char *buf, int n);
static int made;   // an instance was made: the loader has its driver
FILE *test_fopen(const char *path, const char *mode) {
    const char *maps = getenv("TEST_MAPS");
    if (strcmp(path, "/proc/self/maps") || !maps) return fopen(path, mode[1] == 'e' ? "r" : mode);
    return fopen(made ? maps : "/dev/null", "r");
}
static int adreno, loader;
static void *open_libvulkan(int mode, int flags, const char *tmp, const char *hook, const char *dir, const char *name, const char *redirect, void **user) { return &loader; }
void *test_dlopen(const char *path, int mode) { return !strcmp(path, "libnxadreno.so") ? (void *)&adreno : !strcmp(path, "libvulkan.so") ? (void *)&loader : NULL; }

static VkResult create_instance(const VkInstanceCreateInfo *i, const VkAllocationCallbacks *a, VkInstance *o) {
    const char *so = getenv("TEST_LOAD");   // the driver, mapped for real
    if (so && !made) { int fd = open(so, O_RDONLY); if (fd < 0 || mmap(NULL, 4096, PROT_READ, MAP_PRIVATE, fd, 0) == MAP_FAILED) abort(); }
    made = 1; *o = (VkInstance)&loader; return VK_SUCCESS;
}
static void destroy_instance(VkInstance i, const VkAllocationCallbacks *a) {}
static VkResult devices(VkInstance i, uint32_t *n, VkPhysicalDevice *d) { *n = 1; if (d) *d = (VkPhysicalDevice)&loader; return VK_SUCCESS; }
static void properties(VkPhysicalDevice d, VkPhysicalDeviceProperties *p) {
    memset(p, 0, sizeof *p); p->apiVersion = VK_MAKE_API_VERSION(0, 1, 1, 128); p->vendorID = 0x5143; strcpy(p->deviceName, "Adreno (TM) 730");
}
static void memory(VkPhysicalDevice d, VkPhysicalDeviceMemoryProperties *p) { memset(p, 0, sizeof *p); }
static void families(VkPhysicalDevice d, uint32_t *n, VkQueueFamilyProperties *p) { *n = 0; }
static VkResult extensions(VkPhysicalDevice d, const char *l, uint32_t *n, VkExtensionProperties *p) { *n = 0; return VK_SUCCESS; }
static PFN_vkVoidFunction get(VkInstance i, const char *n) {
    static const struct { const char *n; PFN_vkVoidFunction f; } t[] = {
        {"vkCreateInstance", (PFN_vkVoidFunction)create_instance}, {"vkDestroyInstance", (PFN_vkVoidFunction)destroy_instance},
        {"vkEnumeratePhysicalDevices", (PFN_vkVoidFunction)devices}, {"vkGetPhysicalDeviceProperties", (PFN_vkVoidFunction)properties},
        {"vkGetPhysicalDeviceMemoryProperties", (PFN_vkVoidFunction)memory}, {"vkGetPhysicalDeviceQueueFamilyProperties", (PFN_vkVoidFunction)families},
        {"vkEnumerateDeviceExtensionProperties", (PFN_vkVoidFunction)extensions}};
    for (size_t k = 0; k < sizeof t / sizeof *t; k++) if (!strcmp(t[k].n, n)) return t[k].f;
    return NULL;
}
void *test_dlsym(void *lib, const char *n) { return !strcmp(n, "adrenotools_open_libvulkan") ? (void *)open_libvulkan : !strcmp(n, "vkGetInstanceProcAddr") ? (void *)get : NULL; }
int main(void) {
    static char b[16384];
    for (int i = 0; i < 2; i++) {   // the readiness check, then the replay in the same process
        if (nxhost_vk_readiness(b, sizeof b)) return 2;
        if (i == 0) fputs(b, stdout);
    }
    printf("tag=%s\n", vka_driver_tag() ? vka_driver_tag() : "");
    return 0;
}
'''


@unittest.skipUnless(shutil.which('cc'), 'C compiler required')
class DriverNotLoaded(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory(prefix='peanuts-driver-')
        t = Path(cls.tmp.name).resolve()
        src = t / 'engine/gfx/vk_android'
        src.mkdir(parents=True)
        (t / 'engine/peanuts').mkdir()
        for f in ('vka_driver.c', 'vka_readiness.c', 'vka_fd_alias.h'):
            shutil.copy(VKA / f, src)
        shutil.copy(ROOT / 'engine/peanuts/peanuts_memory_probe.h', t / 'engine/peanuts')
        (src / 'vka.h').write_text(VKA_H)
        (src / 'main.c').write_text(MAIN)
        if sys.platform == 'darwin':   # major() and minor() are elsewhere there
            (t / 'inc/sys').mkdir(parents=True)
            (t / 'inc/sys/sysmacros.h').write_text('#pragma once\n#include <sys/types.h>\n')
        cls.exe = t / 'driver'
        r = subprocess.run(['cc', '-std=gnu11', '-D_GNU_SOURCE', '-g', '-w', '-fsanitize=address,undefined', '-I' + str(t / 'inc'), '-I' + str(ROOT / 'third_party/vulkan-headers/include'),
                            *(str(src / f) for f in ('main.c', 'vka_driver.c', 'vka_readiness.c')), '-o', str(cls.exe), '-ldl' if sys.platform != 'darwin' else '-lpthread', '-lpthread'],
                           capture_output=True, text=True)
        assert r.returncode == 0, r.stderr
        cls.dir = t / 'gpu_drivers/Turnip T31v1'
        cls.dir.mkdir(parents=True)
        cls.so = cls.dir / 'vulkan.purple.so'
        cls.so.write_bytes(b'\x7fELF' + bytes(8188))
        (cls.dir / 'meta.json').write_text('{"name": "T31v1", "libraryName": "vulkan.purple.so"}')
        (t / 'gpu_drivers/empty').mkdir()

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def run_check(self, maps=None, driver=None, **env):
        """The facts of the check and the log; maps: /proc/self/maps once the loader has its driver, None for one that cannot be read"""
        f = Path(self.tmp.name) / 'maps'
        f.unlink(missing_ok=True)
        if maps is not None:
            f.write_text(maps)
        e = {k: v for k, v in os.environ.items() if not k.startswith(('DM_', 'TEST_'))}
        r = subprocess.run([str(self.exe)], env={**e, 'DM_VK_DRIVER': str(self.dir) if driver is None else driver, 'DM_VK_HOOKDIR': '/hooks', 'TEST_MAPS': str(f), **env},
                           capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stderr)
        return dict(x.split('=', 1) for x in r.stdout.splitlines()), r.stderr

    def line(self, path, dev=None, ino=None):
        st = self.so.stat()
        dev = st.st_dev if dev is None else dev
        return f'7a1c000000-7a1c200000 r-xp 00010000 {os.major(dev):02x}:{os.minor(dev):02x} {st.st_ino if ino is None else ino}                    {path}\n'

    OTHERS = ('12c00000-32c00000 rw-p 00000000 00:00 0                                  [anon:dalvik-main space]\n'
              '7a10000000-7a10200000 r-xp 00000000 fd:05 2201                           /vendor/lib64/hw/vulkan.adreno.so\n'
              '7a10200000-7a10201000 rw-p 00000000 00:00 0 \n')

    def assert_runs(self, facts, log, name='Turnip_T31v1'):
        self.assertEqual((facts['driver.custom'], facts['tag']), (name, name))
        self.assertNotIn('[RED]', log)

    def assert_not_loaded(self, facts, log, name='Turnip_T31v1'):
        self.assertEqual((facts['driver.custom'], facts['tag']), ('', ''), 'the phone\'s own driver ran, not ' + name)
        self.assertEqual(facts['driver.requested'], name)
        self.assertEqual(facts['gpu.name'], 'Adreno (TM) 730')
        self.assertRegex(log, r'(?m)^\[RED\] vk: DM_VK_DRIVER.*: the system driver is used$')

    def test_not_loaded(self):
        facts, log = self.run_check(self.OTHERS)
        self.assert_not_loaded(facts, log)
        self.assertEqual(log.count('vulkan.purple.so did not load'), 2, 'said by the check before the game\'s log is open, and again by the replay')

    def test_not_loaded_near_misses(self):   # a file of the same name elsewhere, a longer name, the same inode number on another device
        st = self.so.stat()
        self.assert_not_loaded(*self.run_check(self.OTHERS + self.line('/vendor/lib64/hw/vulkan.purple.so', ino=st.st_ino + 1)))
        self.assert_not_loaded(*self.run_check(self.OTHERS + self.line(f'{self.so}.old', ino=st.st_ino + 1)))
        self.assert_not_loaded(*self.run_check(self.OTHERS + self.line('/vendor/lib64/libc++.so', dev=os.makedev(os.major(st.st_dev) + 1, os.minor(st.st_dev)))))

    def test_loaded(self):
        self.assert_runs(*self.run_check(self.OTHERS + self.line(self.so)))
        self.assert_runs(*self.run_check(self.OTHERS + self.line('/data_mirror/data_ce/null/0/another/name.so')))   # by device and inode, whatever the path reads
        other = {'dev': os.makedev(0, 77), 'ino': 5}   # a file system whose maps show another device: by folder and file name
        self.assert_runs(*self.run_check(self.OTHERS + self.line('/data/data/app/files/gpu_drivers/Turnip T31v1/vulkan.purple.so', **other)))
        self.assert_runs(*self.run_check(self.OTHERS + self.line('/data/data/app/files/gpu_drivers/Turnip T31v1/vulkan.purple.so (deleted)', **other)))

    def test_maps_not_readable(self):   # nothing is known: as before
        self.assert_runs(*self.run_check(None))
        self.assert_runs(*self.run_check(''))

    def test_named_as_a_library(self):
        self.assert_runs(*self.run_check(self.line(self.so), driver=str(self.so)))
        self.assert_not_loaded(*self.run_check(self.OTHERS, driver=str(self.so)))
        self.assert_not_loaded(*self.run_check(self.OTHERS, driver=str(self.dir) + '/'))

    def test_never_opened(self):   # no meta.json: said when it is opened, and the check knows what was asked for
        self.assert_not_loaded(*self.run_check(self.OTHERS, driver=str(self.dir.parent / 'empty')), name='empty')

    def test_system(self):
        for d in ('system', ''):
            facts, log = self.run_check(self.OTHERS, driver=d)
            self.assertEqual((facts['driver.custom'], facts['driver.requested'], facts['tag'], log), ('', '', '', ''))

    @unittest.skipUnless(sys.platform.startswith('linux'), '/proc/self/maps')
    def test_real_maps(self):   # the kernel's own file, with the library mapped and without
        e = {k: v for k, v in os.environ.items() if not k.startswith(('DM_', 'TEST_'))} | {'DM_VK_DRIVER': str(self.dir), 'DM_VK_HOOKDIR': '/hooks'}
        for load, name in ((str(self.so), 'Turnip_T31v1'), (None, '')):
            r = subprocess.run([str(self.exe)], env={**e, **({'TEST_LOAD': load} if load else {})}, capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stderr)
            self.assertIn(f'driver.custom={name}\n', r.stdout)

    def test_callers(self):   # the replay asks before it refuses a Vulkan 1.1 device, a guest Vulkan game once its instance is made
        dev = (VKA / 'vka_dev.c').read_text()
        at = [dev.index(s) for s in ('vk.vkEnumeratePhysicalDevices(V.inst', 'vka_driver_check();', 'device %s is Vulkan %u.%u: the replay needs 1.3', 'vka_driver_tag() ?')]
        self.assertEqual(at, sorted(at))
        guest = (VKA / 'vka_guest.c').read_text()
        body = guest[guest.index('static VkResult create(const VkInstanceCreateInfo'):]
        self.assertIn('if (r == VK_SUCCESS) vka_driver_check();', body[:body.index('\n}\n')])


if __name__ == '__main__':
    unittest.main()
