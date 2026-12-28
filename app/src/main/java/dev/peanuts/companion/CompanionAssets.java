package dev.peanuts.companion;

import java.io.File;
import java.io.FileInputStream;
import java.io.FileOutputStream;
import java.io.IOException;
import java.io.InputStream;
import java.io.OutputStream;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.Enumeration;
import java.util.Locale;
import java.util.zip.ZipEntry;
import java.util.zip.ZipFile;

/**
 * Player-supplied companion art and data assets ("user:&lt;path&gt;" in the companion runtime).
 * <p>
 * The native companion runtime reads read-only player files from
 * {@code <filesDir>/peanuts-rt/dualscreen/user/<TITLEID_16_UPPER_HEX>/<path>}
 * ({@code engine/peanuts/peanuts.c} and {@code engine/peanuts/rt/mods/mod_user_source.h}):
 * up to 32 MiB per file, plain relative paths only (no {@code ..}, {@code .}, empty segments,
 * backslashes, colons, NULs, or symlinks escaping the title's folder).
 * <p>
 * Pure Java (no Android imports) so the JVM test suite can compile and exercise every rule directly.
 */
public final class CompanionAssets {
    /** Runtime per-file cap (engine/peanuts/rt/mods/mod_user_source.h UserSourceMaxFileSize). */
    public static final long MAX_FILE_BYTES = 32L << 20;
    /** Total extracted/copied cap per import (blocks zip bombs while leaving room for high-res art packs). */
    public static final long MAX_TOTAL_BYTES = 512L << 20;
    /** Maximum file count per import. */
    public static final int MAX_FILES = 20_000;

    private static final String INSTALLING_SUFFIX = ".installing";
    private static final String REPLACED_SUFFIX = ".replaced";
    private static final int BUF_SIZE = 8192;

    private CompanionAssets() {}

    /** Summary of the user assets currently installed for one game. */
    public static final class Stats {
        public final int files;
        public final long bytes;

        public Stats(int files, long bytes) {
            this.files = files;
            this.bytes = bytes;
        }
    }

    /** Normalizes a 16-hex-digit Switch title ID to uppercase, or returns null if invalid. */
    public static String normalizeTitleId(String titleId) {
        if (titleId == null) return null;
        String s = titleId.trim();
        if (s.startsWith("0x") || s.startsWith("0X")) s = s.substring(2);
        if (s.length() != 16) return null;
        for (int i = 0; i < 16; i++) {
            if (Character.digit(s.charAt(i), 16) < 0) return null;
        }
        return s.toUpperCase(Locale.ROOT);
    }

    /** Root directory for all games' user assets: {@code <filesDir>/peanuts-rt/dualscreen/user}. */
    public static File userRoot(File filesDir) {
        if (filesDir == null) return null;
        return new File(new File(new File(filesDir, "peanuts-rt"), "dualscreen"), "user");
    }

    /** Directory for one game's user assets: {@code <filesDir>/peanuts-rt/dualscreen/user/<TITLEID>}, or null if invalid. */
    public static File dirFor(File filesDir, String titleId) {
        String id = normalizeTitleId(titleId);
        if (filesDir == null || id == null) return null;
        return new File(userRoot(filesDir), id);
    }

    /**
     * Validates and normalizes a relative path from a zip entry or source folder.
     * Returns {@code null} for harmless OS metadata files that should be skipped ({@code __MACOSX/...},
     * {@code .DS_Store}, {@code Thumbs.db}), or the clean forward-slash relative path.
     * Throws {@link IOException} for any unsafe or invalid path.
     * <p>
     * Container prefixes ({@code dualscreen/user/<TITLEID>/} or {@code <TITLEID>/}) are stripped so
     * packs zipped around the title folder work out of the box, while arbitrary folders (such as
     * {@code art/}) are preserved verbatim so {@code user:art/...} lookups keep matching.
     */
    public static String cleanRelativePath(String raw, String titleId) throws IOException {
        String id = normalizeTitleId(titleId);
        if (id == null) throw new IOException("Invalid title ID.");
        if (raw == null || raw.isEmpty()) throw new IOException("Empty entry path.");
        if (raw.indexOf('\0') >= 0 || raw.indexOf('\\') >= 0 || raw.indexOf(':') >= 0) {
            throw new IOException("Invalid characters in path: " + raw);
        }
        if (raw.startsWith("/")) {
            throw new IOException("Absolute paths are not allowed: " + raw);
        }
        String s = raw;
        while (s.endsWith("/")) s = s.substring(0, s.length() - 1);
        if (s.isEmpty()) return null;

        String[] parts = s.split("/", -1);
        for (String p : parts) {
            if (p.isEmpty() || ".".equals(p) || "..".equals(p)) {
                throw new IOException("Unsafe path segment in: " + raw);
            }
        }
        if (isOsJunk(parts)) return null;

        int start = 0;
        if (parts.length >= 4
                && "dualscreen".equalsIgnoreCase(parts[0])
                && "user".equalsIgnoreCase(parts[1])
                && id.equalsIgnoreCase(parts[2])) {
            start = 3;
        } else if (parts.length >= 2 && id.equalsIgnoreCase(parts[0])) {
            start = 1;
        }

        StringBuilder out = new StringBuilder();
        for (int i = start; i < parts.length; i++) {
            if (i > start) out.append('/');
            out.append(parts[i]);
        }
        return out.length() == 0 ? null : out.toString();
    }

    private static boolean isOsJunk(String[] parts) {
        if ("__MACOSX".equals(parts[0])) return true;
        String leaf = parts[parts.length - 1];
        return ".DS_Store".equals(leaf) || "Thumbs.db".equalsIgnoreCase(leaf) || leaf.startsWith("._");
    }

    /** Counts regular files and bytes currently installed in {@code dir} (0, 0 when missing). */
    public static Stats stats(File dir) {
        if (dir == null || !dir.isDirectory()) return new Stats(0, 0);
        int[] files = {0};
        long[] bytes = {0};
        countTree(dir, files, bytes);
        return new Stats(files[0], bytes[0]);
    }

    private static void countTree(File dir, int[] files, long[] bytes) {
        File[] list = dir.listFiles();
        if (list == null) return;
        for (File f : list) {
            if (Files.isSymbolicLink(f.toPath())) continue;
            if (f.isDirectory()) {
                countTree(f, files, bytes);
            } else if (f.isFile()) {
                files[0]++;
                bytes[0] += Math.max(0L, f.length());
            }
        }
    }

    /**
     * Extracts {@code zipFile} into a staging directory and atomically replaces the game's user assets folder.
     * Existing assets stay untouched if validation or extraction fails.
     */
    public static Stats installZip(File filesDir, String titleId, File zipFile) throws IOException {
        String id = requireTitleId(titleId);
        if (filesDir == null) throw new IOException("App storage is not available.");
        if (zipFile == null || !zipFile.isFile()) throw new IOException("The selected zip file could not be read.");
        if (!hasZipMagic(zipFile)) throw new IOException("This file is not a valid .zip archive.");

        File root = userRoot(filesDir);
        ensureDir(root);
        File target = new File(root, id);
        File staging = new File(root, id + INSTALLING_SUFFIX);
        deleteTree(staging);
        ensureDir(staging);

        int count = 0;
        long total = 0;
        boolean ok = false;
        try (ZipFile zf = new ZipFile(zipFile)) {
            Path stagingCanon = staging.getCanonicalFile().toPath();
            Enumeration<? extends ZipEntry> entries = zf.entries();
            byte[] buf = new byte[BUF_SIZE];
            while (entries.hasMoreElements()) {
                ZipEntry e = entries.nextElement();
                if (e.isDirectory()) continue;
                String rel = cleanRelativePath(e.getName(), id);
                if (rel == null) continue;
                count++;
                if (count > MAX_FILES) {
                    throw new IOException("Too many files in archive (limit is " + MAX_FILES + ").");
                }
                File outFile = safeChild(staging, stagingCanon, rel);
                ensureDir(outFile.getParentFile());
                long written;
                try (InputStream in = zf.getInputStream(e);
                     OutputStream out = new FileOutputStream(outFile)) {
                    written = copyBounded(in, out, buf, MAX_FILE_BYTES, MAX_TOTAL_BYTES - total, rel);
                }
                total += written;
            }
            if (count == 0) {
                throw new IOException("The zip has no usable art files.");
            }
            swapIntoPlace(staging, target, new File(root, id + REPLACED_SUFFIX));
            ok = true;
            return new Stats(count, total);
        } catch (IOException e) {
            throw e;
        } catch (RuntimeException e) {
            // ZipFile can throw IllegalArgumentException on non-UTF-8 entry names
            throw new IOException("The zip file is damaged or uses an unsupported filename encoding.", e);
        } finally {
            if (!ok) deleteTree(staging);
        }
    }

    /**
     * Copies {@code sourceDir} into a staging directory and atomically replaces the game's user assets folder.
     * Symlinks are skipped, limits match {@link #installZip}, and existing assets stay untouched on failure.
     */
    public static Stats installFolder(File filesDir, String titleId, File sourceDir) throws IOException {
        String id = requireTitleId(titleId);
        if (filesDir == null) throw new IOException("App storage is not available.");
        if (sourceDir == null || !sourceDir.isDirectory()) throw new IOException("The selected folder could not be read.");

        File root = userRoot(filesDir);
        ensureDir(root);
        File target = new File(root, id);
        Path srcCanon = sourceDir.getCanonicalFile().toPath();
        Path dstCanon = target.getCanonicalFile().toPath();
        if (srcCanon.equals(dstCanon) || srcCanon.startsWith(dstCanon) || dstCanon.startsWith(srcCanon)) {
            throw new IOException("Pick a folder outside the app's companion art storage.");
        }

        File staging = new File(root, id + INSTALLING_SUFFIX);
        deleteTree(staging);
        ensureDir(staging);

        int[] count = {0};
        long[] total = {0};
        byte[] buf = new byte[BUF_SIZE];
        boolean ok = false;
        try {
            Path stagingCanon = staging.getCanonicalFile().toPath();
            copyDir(sourceDir, "", id, staging, stagingCanon, count, total, buf);
            if (count[0] == 0) {
                throw new IOException("The folder has no usable art files.");
            }
            swapIntoPlace(staging, target, new File(root, id + REPLACED_SUFFIX));
            ok = true;
            return new Stats(count[0], total[0]);
        } finally {
            if (!ok) deleteTree(staging);
        }
    }

    /** Removes all user assets for {@code titleId}, plus any leftover staging directories. */
    public static void clear(File filesDir, String titleId) throws IOException {
        String id = requireTitleId(titleId);
        if (filesDir == null) return;
        File root = userRoot(filesDir);
        deleteTree(new File(root, id));
        deleteTree(new File(root, id + INSTALLING_SUFFIX));
        deleteTree(new File(root, id + REPLACED_SUFFIX));
    }

    /** Human-readable subtitle for the UI row (for example, "None" or "12 files (3.4 MB)"). */
    public static String summary(Stats s) {
        if (s == null || s.files <= 0) return "None";
        String count = s.files == 1 ? "1 file" : s.files + " files";
        return count + " (" + formatBytes(s.bytes) + ")";
    }

    public static String formatBytes(long bytes) {
        if (bytes < 1024L) return bytes + " B";
        double kb = bytes / 1024.0;
        if (kb < 1024.0) return String.format(Locale.ROOT, "%.1f KB", kb);
        double mb = kb / 1024.0;
        if (mb < 1024.0) return String.format(Locale.ROOT, "%.1f MB", mb);
        return String.format(Locale.ROOT, "%.2f GB", mb / 1024.0);
    }

    private static void copyDir(File dir, String relPrefix, String id, File staging, Path stagingCanon,
                                int[] count, long[] total, byte[] buf) throws IOException {
        File[] list = dir.listFiles();
        if (list == null) return;
        for (File f : list) {
            if (Files.isSymbolicLink(f.toPath())) continue;
            String rawRel = relPrefix.isEmpty() ? f.getName() : relPrefix + "/" + f.getName();
            if (f.isDirectory()) {
                if ("__MACOSX".equals(f.getName())) continue;
                copyDir(f, rawRel, id, staging, stagingCanon, count, total, buf);
            } else if (f.isFile()) {
                String rel = cleanRelativePath(rawRel, id);
                if (rel == null) continue;
                count[0]++;
                if (count[0] > MAX_FILES) {
                    throw new IOException("Too many files in folder (limit is " + MAX_FILES + ").");
                }
                File outFile = safeChild(staging, stagingCanon, rel);
                ensureDir(outFile.getParentFile());
                long written;
                try (InputStream in = new FileInputStream(f);
                     OutputStream out = new FileOutputStream(outFile)) {
                    written = copyBounded(in, out, buf, MAX_FILE_BYTES, MAX_TOTAL_BYTES - total[0], rel);
                }
                total[0] += written;
            }
        }
    }

    private static long copyBounded(InputStream in, OutputStream out, byte[] buf,
                                    long maxFile, long maxRemaining, String rel) throws IOException {
        long written = 0;
        int n;
        while ((n = in.read(buf)) > 0) {
            written += n;
            if (written > maxFile) {
                throw new IOException("File exceeds the 32 MB per-file limit: " + rel);
            }
            if (written > maxRemaining) {
                throw new IOException("Total size exceeds the 512 MB limit.");
            }
            out.write(buf, 0, n);
        }
        return written;
    }

    private static File safeChild(File staging, Path stagingCanon, String rel) throws IOException {
        File out = new File(staging, rel);
        Path outCanon = out.getCanonicalFile().toPath();
        if (!outCanon.startsWith(stagingCanon) || outCanon.equals(stagingCanon)) {
            throw new IOException("Path escapes target directory: " + rel);
        }
        return out;
    }

    private static void swapIntoPlace(File staging, File target, File backup) throws IOException {
        deleteTree(backup);
        boolean hadTarget = target.exists();
        if (hadTarget && !target.renameTo(backup)) {
            throw new IOException("Could not replace existing art folder.");
        }
        if (!staging.renameTo(target)) {
            if (hadTarget) backup.renameTo(target);
            throw new IOException("Could not activate imported art folder.");
        }
        deleteTree(backup);
    }

    private static boolean hasZipMagic(File f) throws IOException {
        try (InputStream in = new FileInputStream(f)) {
            return in.read() == 'P' && in.read() == 'K';
        }
    }

    private static String requireTitleId(String titleId) throws IOException {
        String id = normalizeTitleId(titleId);
        if (id == null) throw new IOException("Invalid title ID.");
        return id;
    }

    private static void ensureDir(File dir) throws IOException {
        if (dir == null) throw new IOException("Missing directory.");
        if (dir.isDirectory()) return;
        if (!dir.mkdirs() && !dir.isDirectory()) {
            throw new IOException("Could not create directory: " + dir.getName());
        }
    }

    private static void deleteTree(File f) {
        if (f == null || !f.exists() && !Files.isSymbolicLink(f.toPath())) return;
        if (!Files.isSymbolicLink(f.toPath()) && f.isDirectory()) {
            File[] children = f.listFiles();
            if (children != null) {
                for (File c : children) deleteTree(c);
            }
        }
        f.delete();
    }
}
