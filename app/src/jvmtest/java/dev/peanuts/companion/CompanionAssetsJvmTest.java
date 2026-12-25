package dev.peanuts.companion;

import java.io.File;
import java.io.FileOutputStream;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.util.zip.ZipEntry;
import java.util.zip.ZipOutputStream;

/**
 * JVM tests for {@link CompanionAssets} (no Android runtime needed; prints "ok ..." or throws).
 */
public final class CompanionAssetsJvmTest {
    private static final String TOTK = "0100F2C0115B6000";

    private static void check(boolean ok, String what) {
        if (!ok) throw new AssertionError(what);
    }

    private static void writeZip(File out, String[][] entries) throws IOException {
        try (ZipOutputStream zos = new ZipOutputStream(new FileOutputStream(out))) {
            for (String[] e : entries) {
                zos.putNextEntry(new ZipEntry(e[0]));
                if (e[1] != null) zos.write(e[1].getBytes(StandardCharsets.UTF_8));
                zos.closeEntry();
            }
        }
    }

    private static void expectFail(RunnableIO r, String what) {
        try {
            r.run();
        } catch (IOException expected) {
            return;
        }
        throw new AssertionError("expected IOException: " + what);
    }

    private interface RunnableIO {
        void run() throws IOException;
    }

    public static void main(String[] args) throws Exception {
        File work = args.length > 0 ? new File(args[0]) : Files.createTempDirectory("companion-assets-test").toFile();
        File filesDir = new File(work, "files");
        Files.createDirectories(filesDir.toPath());
        int checks = 0;

        // 1. Title ID normalization & exact engine path contract
        check(TOTK.equals(CompanionAssets.normalizeTitleId("0100f2c0115b6000")), "lowercase title id");
        check(TOTK.equals(CompanionAssets.normalizeTitleId(" 0x0100f2c0115b6000 ")), "0x title id");
        check(CompanionAssets.normalizeTitleId("1234") == null, "short title id");
        check(CompanionAssets.normalizeTitleId("0100F2C0115B600G") == null, "non-hex title id");
        check(CompanionAssets.normalizeTitleId(null) == null, "null title id");
        File expectedDir = new File(filesDir, "peanuts-rt/dualscreen/user/" + TOTK);
        check(expectedDir.equals(CompanionAssets.dirFor(filesDir, "0100f2c0115b6000")), "dirFor matches peanuts-rt/dualscreen/user/<TITLEID>");
        checks += 6;

        // 2. Preserves single top-level "art/" folder (must NOT strip art/) and skips OS junk
        File z1 = new File(work, "art-pack.zip");
        writeZip(z1, new String[][] {
            {"art/map.png", "PNGDATA"},
            {"art/icons/sword.png", "SWORD"},
            {"__MACOSX/art/._map.png", "JUNK"},
            {"art/.DS_Store", "JUNK"},
            {"Thumbs.db", "JUNK"}
        });
        CompanionAssets.Stats s1 = CompanionAssets.installZip(filesDir, "0100f2c0115b6000", z1);
        check(s1.files == 2, "expected 2 real files, got " + s1.files);
        check(new File(expectedDir, "art/map.png").isFile(), "art/map.png preserved");
        check(new File(expectedDir, "art/icons/sword.png").isFile(), "art/icons/sword.png preserved");
        check(!new File(expectedDir, "__MACOSX").exists(), "__MACOSX skipped");
        check(!new File(expectedDir, "art/.DS_Store").exists(), ".DS_Store skipped");
        check(!new File(expectedDir.getParentFile(), TOTK + ".installing").exists(), "no .installing leftover");
        check(!new File(expectedDir.getParentFile(), TOTK + ".replaced").exists(), "no .replaced leftover");
        checks += 7;

        // 3. Strips <TITLEID>/ and dualscreen/user/<TITLEID>/ container prefixes and replaces cleanly
        File z2 = new File(work, "prefixed.zip");
        writeZip(z2, new String[][] {
            {TOTK + "/art/new.png", "NEW1"},
            {"dualscreen/user/" + TOTK.toLowerCase() + "/art/other.png", "NEW2"}
        });
        CompanionAssets.Stats s2 = CompanionAssets.installZip(filesDir, TOTK, z2);
        check(s2.files == 2, "prefixed zip extracted 2 files");
        check(new File(expectedDir, "art/new.png").isFile(), "<TITLEID>/ prefix stripped");
        check(new File(expectedDir, "art/other.png").isFile(), "dualscreen/user/<TITLEID>/ prefix stripped");
        check(!new File(expectedDir, "art/map.png").exists(), "old art replaced cleanly");
        checks += 4;

        // 4. Rejects unsafe zips & garbage while keeping existing art intact
        File zTraversal = new File(work, "traversal.zip");
        writeZip(zTraversal, new String[][] {{"../escape.png", "BAD"}});
        expectFail(() -> CompanionAssets.installZip(filesDir, TOTK, zTraversal), "path traversal");

        File zBackslash = new File(work, "backslash.zip");
        writeZip(zBackslash, new String[][] {{"art\\bad.png", "BAD"}});
        expectFail(() -> CompanionAssets.installZip(filesDir, TOTK, zBackslash), "backslash");

        File zColon = new File(work, "colon.zip");
        writeZip(zColon, new String[][] {{"art:bad.png", "BAD"}});
        expectFail(() -> CompanionAssets.installZip(filesDir, TOTK, zColon), "colon");

        File zEmpty = new File(work, "empty.zip");
        writeZip(zEmpty, new String[][] {{"__MACOSX/._onlyjunk", "JUNK"}});
        expectFail(() -> CompanionAssets.installZip(filesDir, TOTK, zEmpty), "junk-only zip");

        File notZip = new File(work, "garbage.zip");
        Files.write(notZip.toPath(), "not a zip".getBytes(StandardCharsets.UTF_8));
        expectFail(() -> CompanionAssets.installZip(filesDir, TOTK, notZip), "non-zip garbage");

        check(new File(expectedDir, "art/new.png").isFile(), "existing art survives failed zip imports");
        check(!new File(expectedDir.getParentFile(), TOTK + ".installing").exists(), "no .installing after failures");
        checks += 7;

        // 5. Enforces 32 MiB per-file limit on actual decompressed bytes
        File zBig = new File(work, "too-big.zip");
        try (ZipOutputStream zos = new ZipOutputStream(new FileOutputStream(zBig))) {
            zos.putNextEntry(new ZipEntry("art/huge.bin"));
            byte[] chunk = new byte[1 << 20];
            for (int i = 0; i < 33; i++) zos.write(chunk);
            zos.closeEntry();
        }
        expectFail(() -> CompanionAssets.installZip(filesDir, TOTK, zBig), "33 MiB file exceeds 32 MiB cap");
        check(new File(expectedDir, "art/new.png").isFile(), "existing art survives oversized file refusal");
        checks += 2;

        // 6. Folder import: preserves art/, skips symlinks & OS junk, refuses self/empty
        File srcDir = new File(work, "src-folder");
        File srcArt = new File(srcDir, "art");
        Files.createDirectories(srcArt.toPath());
        Files.write(new File(srcArt, "icon.png").toPath(), "ICON".getBytes(StandardCharsets.UTF_8));
        Files.write(new File(srcArt, ".DS_Store").toPath(), "JUNK".getBytes(StandardCharsets.UTF_8));
        Files.createSymbolicLink(new File(srcArt, "link.png").toPath(), z1.toPath());
        CompanionAssets.Stats s3 = CompanionAssets.installFolder(filesDir, TOTK, srcDir);
        check(s3.files == 1, "folder import copied 1 regular file");
        check(new File(expectedDir, "art/icon.png").isFile(), "folder art/icon.png copied");
        check(!new File(expectedDir, "art/link.png").exists(), "symlink skipped");
        check(!new File(expectedDir, "art/.DS_Store").exists(), "folder .DS_Store skipped");

        expectFail(() -> CompanionAssets.installFolder(filesDir, TOTK, expectedDir), "self-copy refused");
        File emptyDir = new File(work, "empty-folder");
        Files.createDirectories(emptyDir.toPath());
        expectFail(() -> CompanionAssets.installFolder(filesDir, TOTK, emptyDir), "empty folder refused");
        check(new File(expectedDir, "art/icon.png").isFile(), "existing art survives failed folder import");
        checks += 7;

        // 7. Summary & clear
        check(CompanionAssets.summary(s3).startsWith("1 file ("), "singular summary");
        CompanionAssets.clear(filesDir, TOTK);
        check(!expectedDir.exists(), "cleared dir removed");
        CompanionAssets.Stats cleared = CompanionAssets.stats(expectedDir);
        check(cleared.files == 0 && cleared.bytes == 0, "cleared stats zero");
        check("None".equals(CompanionAssets.summary(cleared)), "empty summary is None");
        checks += 4;

        System.out.println("ok " + checks + " checks");
    }
}
