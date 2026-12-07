package dev.peanuts.mods;

import java.io.File;
import java.io.IOException;
import java.util.ArrayList;
import java.util.List;

/** Vault's BL2 localization selector uses the existing, per-game RomFS and AOC overlays.
 * The player's translation ZIP stays outside the APK and the NUP. Never touch code mods,
 * cheats, saves, shader caches or the game's own files. */
public final class VaultTranslation {
    private VaultTranslation() {}
    public static final String TITLE = "010096F00FF22000";
    public static final String REV4_SHA = "4750d80871d81a52035b60fe1931e359b48373954ee68a1e28627f60589ed212";
    private static final String BASE = "WillowGame/CookedSwitch/Coalesced_INT.bin";
    private static final String DLC = "WillowGame/DLC/Switch/Anemone/Compat/Localization/INT/";
    private static boolean file(File root, String path) {
        File f = new File(root, path);
        return f.isFile() && f.length() > 0;
    }
    public static boolean base(ModStore.Mod m) { return file(m.romfs(), BASE); }
    public static boolean lilith(ModStore.Mod m) {
        File root = m.addOnRomfs(2);
        return file(root, DLC + "WillowGame.int")
            && file(root, DLC + "WillowMenu.int")
            && file(root, DLC + "Ake_Anemone_VO.int");
    }
    private static boolean only(File root, String path) {
        File[] kids = root.listFiles();
        if (kids == null) return false;
        for (File f : kids) {
            String n = f.getName();
            if (path.equals(n) && f.isFile()) continue;
            if (path.startsWith(n + "/") && f.isDirectory() && only(f, path.substring(n.length()+1))) continue;
            return false;
        }
        return true;
    }
    /** Only localization-only mods are managed; audit reports are not game SD files. */
    public static boolean legacy(ModStore.Mod m) {
        if (m.hasCode() || m.hasExefs() || m.hasExefsPatches() || m.hasNros() || m.hasCheats()
                || !base(m) || !only(m.romfs(), BASE)) return false;
        if (m.hasSdcard()) {
            File[] kids = m.sdcard().listFiles();
            if (kids == null) return false;
            for (File f : kids) if (!f.getName().equalsIgnoreCase("Auditoria") || !f.isDirectory()) return false;
        }
        for (int i : m.addOns()) {
            if (i != 2) return false;
            File cur = m.addOnRomfs(i);
            for (String part : DLC.split("/")) {
                File[] kids = cur.listFiles();
                if (kids == null || kids.length != 1 || !kids[0].getName().equals(part) || !kids[0].isDirectory()) return false;
                cur = kids[0];
            }
            File[] files = cur.listFiles();
            if (files == null) return false;
            for (File f : files) if (!f.isFile() || !f.getName().endsWith(".int")) return false;
        }
        return true;
    }
    /** Rev4-compatible layout and fixed font markup; a diagnostic/base-only pack is not selectable. */
    public static boolean candidate(ModStore.Mod m) {
        if (!legacy(m) || !lilith(m)) return false;
        File root = new File(m.addOnRomfs(2), DLC);
        String[] files = root.list();
        if (files == null || files.length < 182 || !file(root, "Subtitles.int")) return false;
        try {
            File menu = new File(root, "WillowMenu.int"), game = new File(root, "WillowGame.int");
            if (menu.length() > 2*1024*1024 || game.length() > 2*1024*1024) return false;
            String a = new String(java.nio.file.Files.readAllBytes(menu.toPath()), java.nio.charset.StandardCharsets.UTF_16);
            String b = new String(java.nio.file.Files.readAllBytes(game.toPath()), java.nio.charset.StandardCharsets.UTF_16);
            return a.contains("NewBoostedNameFormat=<font color=\"") && a.contains("%class%")
                && b.contains("AnemoneStart=<font color=\"") && !a.contains("<font color=#") && !b.contains("<font color=#")
                && !a.contains("TESTE VN personagem") && !a.contains("TESTE VAULT REV");
        } catch (IOException e) { return false; }
    }
    public static List<ModStore.Mod> candidates(List<ModStore.Mod> mods) {
        List<ModStore.Mod> out = new ArrayList<>();
        for (ModStore.Mod m : mods) if (candidate(m)) out.add(m);
        return out;
    }
    private static String sha(File zip) throws IOException {
        try {
            java.security.MessageDigest md = java.security.MessageDigest.getInstance("SHA-256");
            try (java.io.InputStream in = new java.io.FileInputStream(zip)) {
                byte[] buf = new byte[65536]; int n;
                while ((n = in.read(buf)) != -1) md.update(buf, 0, n);
            }
            StringBuilder hex = new StringBuilder();
            for (byte v : md.digest()) hex.append(String.format(java.util.Locale.ROOT, "%02x", v & 255));
            return hex.toString();
        } catch (java.security.NoSuchAlgorithmException e) { throw new IOException(e); }
    }
    public static final String REV4_FILE = "Vault_Native_BL2_PTBR_Rev4_DLC2.zip";
    private static File decision(File root) { return new File(root, ".vault-language-choice"); }
    public static boolean automaticPending(File root) { return !decision(root).isFile(); }
    /** Explicitly request the local automatic install again. Does not remove any mod files. */
    public static void requestAutomatic(File root) throws IOException {
        java.nio.file.Files.deleteIfExists(decision(root).toPath());
    }
    /** First launch migration: reuse an installed full translation or install only the exact
     * verified Rev4 archive found in a small, explicit list of local folders. No network,
     * no recursive scanning, no NUP edits. An explicit English selection is respected. */
    public static synchronized String autoApply(File root, String titleId, File... locations) throws IOException {
        if (!TITLE.equalsIgnoreCase(titleId)) return "not BL2";
        if (!automaticPending(root)) return "saved language selection";
        List<ModStore.Mod> mods = ModStore.list(root, titleId);
        List<ModStore.Mod> valid = candidates(mods);
        // Prefer a valid active translation; otherwise prefer a known Rev4 name, then an installed full revision.
        ModStore.Mod chosen = null;
        for (ModStore.Mod m : valid) if (m.enabled) { chosen = m; break; }
        if (chosen == null) for (ModStore.Mod m : valid) if (m.name.toLowerCase(java.util.Locale.ROOT).contains("rev4")) { chosen = m; break; }
        if (chosen == null && !valid.isEmpty()) chosen = valid.get(0);
        if (chosen != null) {
            select(root, titleId, chosen.dir.getName());
            return "activated existing " + chosen.name;
        }
        for (File dir : locations) {
            if (dir == null || !dir.isDirectory()) continue;
            File[] zips = dir.listFiles((d,n) -> n.equals(REV4_FILE) || n.matches("Vault_Native_BL2_PTBR_Rev4_DLC2 \\([0-9]+\\)\\.zip"));
            if (zips == null) continue;
            java.util.Arrays.sort(zips);
            for (File zip : zips) {
                if (!zip.isFile() || zip.length() > 32L*1024*1024) continue;
                if (!REV4_SHA.equals(sha(zip))) continue;
                return "automatically installed " + importZip(zip, root, titleId);
            }
        }
        // Do not let the old diagnostic masquerade as the language while waiting for the real ZIP.
        for (ModStore.Mod m : mods) if (m.enabled && legacy(m)) ModStore.setEnabled(root,titleId,m.dir.getName(),false);
        return "Rev4 not found in local Downloads/game folder; automatic install pending";
    }
    /** Import only the expected files into a local mod, never audit directories as SD payload.
     * SHA-256 identifies the exact Rev4 archive; structurally compatible future revisions remain importable. */
    public static String importZip(File zip, File root, String titleId) throws IOException {
        if (!TITLE.equalsIgnoreCase(titleId) || !zip.isFile() || zip.length() > 32L*1024*1024) throw new IOException("Invalid translation ZIP");
        String digest = sha(zip);
        if (!root.isDirectory() && !root.mkdirs()) throw new IOException("Cannot create mods folder");
        File stage = java.nio.file.Files.createTempDirectory(root.toPath(), ".vault-lang-").toFile();
        try {
            try (java.util.zip.ZipFile z = new java.util.zip.ZipFile(zip)) {
                String prefix = "atmosphere/contents/", dp = prefix + "010096F00FF23002/romfs/" + DLC;
                java.util.Set<String> seen = new java.util.HashSet<>();
                long total = 0;
                for (java.util.Enumeration<? extends java.util.zip.ZipEntry> es = z.entries(); es.hasMoreElements();) {
                    java.util.zip.ZipEntry e = es.nextElement();
                    if (e.isDirectory()) continue;
                    String n = e.getName(), rel = null;
                    if (n.equals(prefix + TITLE + "/romfs/" + BASE)) rel = "romfs/" + BASE;
                    else if (n.startsWith(dp) && n.substring(dp.length()).matches("[A-Za-z0-9_]+\\.int")) rel = "aoc/2/romfs/" + DLC + n.substring(dp.length());
                    else if (n.equals("Leia-me.txt")) rel = "credits/Leia-me.txt";
                    else if (n.startsWith(prefix)) throw new IOException("Unexpected game payload: " + n);
                    if (rel == null) continue;
                    if (!seen.add(rel)) throw new IOException("Duplicate translation entry");
                    File out = new File(stage, rel);
                    if (!out.getParentFile().isDirectory() && !out.getParentFile().mkdirs()) throw new IOException("Cannot create translation folder");
                    try (java.io.InputStream in = z.getInputStream(e); java.io.OutputStream os = new java.io.FileOutputStream(out)) {
                        byte[] buf = new byte[65536]; int len;
                        while ((len = in.read(buf)) != -1) {
                            total += len; if (total > 32L*1024*1024) throw new IOException("Translation too large");
                            os.write(buf, 0, len);
                        }
                    }
                }
            }
            ModStore.Mod m = new ModStore.Mod(stage);
            m.kind = ModStore.KIND_FILES;
            if (!candidate(m)) throw new IOException("Use the complete corrected Rev4 ZIP or newer; diagnostic ZIP rejected");
            boolean rev4 = REV4_SHA.equals(digest);
            m.name = rev4 ? "Vault Native PT-BR Rev4" : "Vault Native PT-BR " + digest.substring(0, 8);
            m.version = rev4 ? "Rev4" : digest.substring(0, 8); m.enabled = false;
            m.order = ModStore.list(root, titleId).size();
            ModStore.save(m);
            File dest = new File(root, ModStore.freeName(root, titleId, m.name));
            if (!stage.renameTo(dest)) throw new IOException("Cannot publish translation");
            select(root, titleId, dest.getName());
            return dest.getName();
        } finally { if (stage.exists()) deleteStage(stage); }
    }
    private static void deleteStage(File f) {
        File[] children = f.listFiles();
        if (children != null) for (File c : children) deleteStage(c);
        f.delete();
    }

    /** A null selection disables only recognized file-only localization mods.
     * Read the current manifests again to reject stale dialog selections. */
    public static void select(File root, String titleId, String folder) throws IOException {
        if (!TITLE.equalsIgnoreCase(titleId)) throw new IOException("Not Borderlands 2");
        List<ModStore.Mod> mods = ModStore.list(root, titleId);
        List<ModStore.Mod> langs = candidates(mods);
        ModStore.Mod chosen = null;
        for (ModStore.Mod m : langs) if (m.dir.getName().equals(folder)) chosen = m;
        if (folder != null && chosen == null) throw new IOException("Translation is no longer installed");
        // First disable competing localizations, then enable the selected one.
        for (ModStore.Mod m : mods) {
            if (!legacy(m)) continue;
            boolean on = m == chosen;
            if (m.enabled && !on) ModStore.setEnabled(root, titleId, m.dir.getName(), false);
        }
        if (chosen != null) {
            if (!chosen.enabled) ModStore.setEnabled(root, titleId, folder, true);
            List<String> order = new ArrayList<>();
            order.add(folder);
            for (ModStore.Mod m : mods) if (!m.dir.getName().equals(folder)) order.add(m.dir.getName());
            ModStore.setOrder(root, titleId, order);
        }
        if (!root.isDirectory() && !root.mkdirs()) throw new IOException("Cannot create language settings folder");
        java.nio.file.Files.write(decision(root).toPath(), (folder == null ? "en" : "pt-BR").getBytes(java.nio.charset.StandardCharsets.UTF_8));
    }
}
