"""JVM unit tests for NSP Direct Stage 2 Java classes:
dev.peanuts.build.NspDirect, dev.nxnative.android.DumpLayout, RomfsCheck, and Pack.

Compiles with javac -Xlint:all -Werror and runs under java with no Android SDK dependency.
"""
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
MAIN = REPO / 'android/app/src/main/java'
UP = MAIN / 'dev/nxnative/android'
BUILD = MAIN / 'dev/peanuts/build'

BUILD_CONFIG_STUB = r'''package dev.nxnative.android;
public final class BuildConfig {
    public static final String NX_PROFILES = "0100AAAA0000B000\tDirect Test Game\t100\tdeadbeef0000\t131072 main=11112222333344445555666677778888";
    public static final String NX_DMSH_VK_CHAIN = "6607c8d19abc";
    public static final String NX_DMSH_VK_ABI = "01b52a48538b";
    public static final String NX_DMSH_VK_ABI_COMPAT = "";
}
'''

RUNNER = r'''package dev.nxnative.android;

import dev.peanuts.build.NspDirect;

import java.io.File;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;
import java.util.Map;
import java.util.Set;

public final class NspDirectJvmTest {
    private static int checks = 0;

    private static void check(boolean cond, String msg) {
        checks++;
        if (!cond) throw new AssertionError("FAIL: " + msg);
    }

    private static byte[] makeNpdm(long tid) {
        byte[] b = new byte[0x98];
        b[0] = 'M'; b[1] = 'E'; b[2] = 'T'; b[3] = 'A';
        b[0x70] = (byte) 0x80;
        b[0x74] = 0x18;
        b[0x80] = 'A'; b[0x81] = 'C'; b[0x82] = 'I'; b[0x83] = '0';
        for (int i = 0; i < 8; i++) b[0x90 + i] = (byte) ((tid >>> (8 * i)) & 0xff);
        return b;
    }

    private static byte[] makeNso(String buildHex32) {
        byte[] b = new byte[0x60];
        b[0] = 'N'; b[1] = 'S'; b[2] = 'O'; b[3] = '0';
        for (int i = 0; i < 16; i++) {
            b[0x40 + i] = (byte) Integer.parseInt(buildHex32.substring(i * 2, i * 2 + 2), 16);
        }
        return b;
    }

    public static void main(String[] args) throws Exception {
        File root = new File(args[0]);
        File home = new File(root, "GameHome");
        File direct = new File(home, "direct");
        File exefs = new File(direct, "updates/131072/exefs");
        check(exefs.mkdirs(), "mkdirs exefs");
        Files.write(new File(exefs, "main").toPath(), makeNso("11112222333344445555666677778888"));
        Files.write(new File(exefs, "main.npdm").toPath(), makeNpdm(0x0100AAAA0000B000L));

        File baseNsp = new File(root, "game_base.nsp");
        File updNsp = new File(root, "game_upd.nsp");
        File dlcNsp = new File(root, "game_dlc1.nsp");
        File nszFile = new File(root, "game.nsz");
        Files.write(baseNsp.toPath(), new byte[] {'P', 'F', 'S', '0'});
        Files.write(updNsp.toPath(), new byte[] {'P', 'F', 'S', '0'});
        Files.write(dlcNsp.toPath(), new byte[] {'P', 'F', 'S', '0'});
        Files.write(nszFile.toPath(), new byte[] {'P', 'F', 'S', '0'});

        String manifest = "format\t1\n"
                + "title_id\t0100AAAA0000B000\n"
                + "version\t131072\n"
                + "base\t" + baseNsp.getAbsolutePath() + "\n"
                + "update\t" + updNsp.getAbsolutePath() + "\n"
                + "aoc\t1\t0100AAAA0000C001\t" + dlcNsp.getAbsolutePath() + "\n";
        Files.write(new File(direct, NspDirect.MANIFEST).toPath(), manifest.getBytes(StandardCharsets.UTF_8));

        // 1. NspDirect helpers
        check(NspDirect.isDirect(direct), "isDirect true");
        check(!NspDirect.isDirect(home), "isDirect false on parent");
        check(NspDirect.gameHome(direct).equals(home), "gameHome of direct/ is parent");
        check(NspDirect.filesExist(direct), "filesExist true");
        check(NspDirect.missingFiles(direct).isEmpty(), "missingFiles empty");
        String wantSpec = "nsp:" + baseNsp.getAbsolutePath() + "|" + updNsp.getAbsolutePath();
        check(NspDirect.romfsSpec(direct).equals(wantSpec), "romfsSpec matches");
        check(NspDirect.toNativeSpec(NspDirect.pythonRomfsPath(direct)).equals(wantSpec), "toNativeSpec romfs");
        check(NspDirect.toNativeSpec(NspDirect.pythonAocPaths(direct).get(0)).equals("nsp:" + dlcNsp.getAbsolutePath() + "|aoc/1"), "toNativeSpec aoc/1");

        // canDirect accepts NSP/XCI and refuses NSZ/XCZ and pipe paths
        check(NspDirect.canDirect(Arrays.asList(baseNsp, updNsp, dlcNsp)), "canDirect true for NSPs");
        check(!NspDirect.canDirect(Arrays.asList(baseNsp, nszFile)), "canDirect false for NSZ");
        check(!NspDirect.canDirect(List.of(new File(root, "bad|name.nsp"))), "canDirect false for pipe");

        // upToDate + referencedFiles (Free up space safety)
        check(NspDirect.upToDate(direct, Arrays.asList(baseNsp, updNsp, dlcNsp)), "upToDate true for same inputs");
        check(!NspDirect.upToDate(direct, Arrays.asList(baseNsp, updNsp)), "upToDate false when DLC list changed");
        Set<String> refs = NspDirect.referencedFiles(direct);
        check(refs.contains(NspDirect.canon(baseNsp)) && refs.contains(NspDirect.canon(updNsp)) && refs.contains(NspDirect.canon(dlcNsp)),
                "referencedFiles protects base, update, and DLC");

        // 2. DumpLayout integration
        check(DumpLayout.versions(direct).equals(List.of(131072L)), "DumpLayout.versions finds 131072");
        check(DumpLayout.hasRomfs(direct, 131072L), "DumpLayout.hasRomfs true");
        check(DumpLayout.preparable(direct), "DumpLayout.preparable true");
        check(DumpLayout.path(direct, 131072L, "romfs").equals(NspDirect.pythonRomfsPath(direct)), "DumpLayout.path romfs");
        check(DumpLayout.path(direct, 131072L, "romfs/a/b.txt").equals(NspDirect.pythonRomfsPath(direct) + "/a/b.txt"), "DumpLayout.path romfs/sub");

        DumpLayout.Found found = DumpLayout.find(direct);
        check(found.error == null, "DumpLayout.find ok: " + found.error);
        check("0100AAAA0000B000".equals(found.titleId), "DumpLayout.find titleId");
        check(found.version == 131072L, "DumpLayout.find version");
        check(found.dlc == 1, "DumpLayout.find dlc count");

        List<DumpLayout.Item> items = DumpLayout.contents(direct, Profile.of("0100AAAA0000B000"));
        check(items.size() == 3, "DumpLayout.contents lists base, update, dlc");

        // 3. RomfsCheck via DumpLayout.Direct -> NspDirect.readRomfsFile (using test Reader hook)
        NspDirect.setReaderForTest((spec, rel, max) -> {
            if (spec.equals(wantSpec) && "System/RegionLangMask.txt".equals(rel)) {
                return "l1\nl2\nl3\n11112222333344445555666677778888\n".getBytes(StandardCharsets.UTF_8);
            }
            return null;
        });
        try {
            String line4 = RomfsCheck.line(DumpLayout.path(direct, 131072L, "romfs"), "System/RegionLangMask.txt", 4);
            check("11112222333344445555666677778888".equals(line4), "RomfsCheck.line reads direct NSP RomFS via hook");
            boolean missingThrew = false;
            try { RomfsCheck.line(wantSpec, "no/such/file.txt", 1); } catch (IOException e) { missingThrew = true; }
            check(missingThrew, "RomfsCheck.line throws IOException on missing file");
        } finally {
            NspDirect.setReaderForTest(null);
        }

        // 4. Pack.romfsPath and Pack.aocLinks
        File packDir = new File(root, "pack");
        check(packDir.mkdirs(), "mkdirs pack");
        Files.write(new File(packDir, "main.patched.bin").toPath(), new byte[] {1, 2, 3, 4});
        String packTsv = "format\t1\n"
                + "target\tandroid\n"
                + "title_id\t0100AAAA0000B000\n"
                + "name\tDirect Test Game\n"
                + "version\t131072\n"
                + "romfs\tnsp-direct.tsv:romfs\n"
                + "aoc\t1\tnsp-direct.tsv:aoc/1\n"
                + "modules\tmain\n"
                + "build\tmain=11112222333344445555666677778888\n";
        Files.write(new File(packDir, "pack.tsv").toPath(), packTsv.getBytes(StandardCharsets.UTF_8));
        Pack pack = Pack.read(packDir);
        check(pack.romfsPath(direct).equals(wantSpec), "Pack.romfsPath returns nsp:<base>|<update>");
        List<String> skipped = new ArrayList<>();
        Map<String, String> links = pack.aocLinks(direct, skipped);
        check(skipped.isEmpty(), "Pack.aocLinks no skipped");
        check(dlcNsp.getAbsolutePath().equals(links.get("1.nsp")), "Pack.aocLinks maps 1.nsp -> dlcNsp");

        // 5. Missing source file behavior (DLC missing -> skipped; update missing -> DumpLayout.find & Pack.romfsPath fail clearly)
        check(dlcNsp.delete(), "delete dlcNsp");
        List<String> skipped2 = new ArrayList<>();
        Map<String, String> links2 = pack.aocLinks(direct, skipped2);
        check(links2.isEmpty() && skipped2.size() == 1, "Pack.aocLinks skips missing DLC cleanly");

        check(updNsp.delete(), "delete updNsp");
        check(!DumpLayout.hasRomfs(direct, 131072L), "DumpLayout.hasRomfs false when update missing");
        DumpLayout.Found badFound = DumpLayout.find(direct);
        check(badFound.error != null && badFound.error.contains("NSP/XCI"), "DumpLayout.find reports missing NSP/XCI: " + badFound.error);
        boolean romfsThrew = false;
        try { pack.romfsPath(direct); } catch (IOException e) { romfsThrew = e.getMessage().contains("missing NSP/XCI"); }
        check(romfsThrew, "Pack.romfsPath throws clear IOException on missing update NSP");

        System.out.println("ok " + checks);
    }
}
'''


@unittest.skipUnless(shutil.which('javac') and shutil.which('java'), 'no JDK')
class NspDirectJavaTests(unittest.TestCase):
    def test_jvm(self):
        with tempfile.TemporaryDirectory(prefix='nspdirect_jvm_') as tmp:
            root = Path(tmp)
            classes = root / 'classes'
            classes.mkdir()
            stub = root / 'BuildConfig.java'
            stub.write_text(BUILD_CONFIG_STUB, encoding='utf-8')
            runner = root / 'NspDirectJvmTest.java'
            runner.write_text(RUNNER, encoding='utf-8')
            srcs = [
                BUILD / 'Compressed.java',
                BUILD / 'NspDirect.java',
                *(UP / f'{n}.java' for n in ('Nup', 'Nsp', 'Zstd', 'Pack', 'DumpLayout', 'BuildCheck', 'RomfsCheck', 'Profile', 'ShaderLibs')),
                stub,
                runner,
            ]
            # NspDirect references Importer.CLASS; provide minimal Importer stub or compile Importer?
            # Importer.java imports org.json / dev.peanuts.importer.Native; pass a 3-line stub with CLASS only!
            imp_stub = root / 'Importer.java'
            imp_stub.write_text('package dev.peanuts.build;\nfinal class Importer { static final String CLASS = "dev.peanuts.importer.Native"; }\n', encoding='utf-8')
            srcs.append(imp_stub)

            c = subprocess.run(['javac', '-encoding', 'UTF-8', '-Xlint:all', '-Werror', '-d', str(classes), *map(str, srcs)],
                               capture_output=True, text=True)
            self.assertEqual(c.returncode, 0, c.stdout + c.stderr)

            run_dir = root / 'work'
            run_dir.mkdir()
            r = subprocess.run(['java', '-Dfile.encoding=UTF-8', '-cp', str(classes), 'dev.nxnative.android.NspDirectJvmTest', str(run_dir)],
                               capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            self.assertRegex(r.stdout.strip(), r'^ok \d+$')


if __name__ == '__main__':
    unittest.main()
