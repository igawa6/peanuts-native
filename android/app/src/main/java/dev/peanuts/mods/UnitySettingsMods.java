package dev.peanuts.mods;

import java.io.File;
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.ByteOrder;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.StandardCopyOption;
import java.util.ArrayList;
import java.util.HashSet;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Set;
import java.util.TreeMap;

/**
 * Settings mods for a Unity game: a mod folder with a {@code unity_settings.txt} changes values (quality level, render pipeline asset) the game keeps in its own serialized files
 * (Data/globalgamemanagers and the like). At a start the enabled mods' edits are applied to a copy of each file and the copies go first in {@code DM_ROMFS_OVERLAY} (staged under the app's
 * {@code mods_stage/<TITLE>/unity-settings/romfs}); nothing of the player's files is changed and nothing of the game is shipped. Plain Java, no android.*.
 * <p>
 * {@code unity_settings.txt}: {@code # comments}; {@code file <path in the RomFS>}, then {@code set <offset> <i32|f32> <old> <new>} lines for that file. An edit only applies when the
 * four bytes at the offset hold {@code old} (another build of the game, or a changed file, is left alone and noted); {@code size <bytes>} after a file line also requires that file length.
 * Of two mods that set one offset the one earlier in the list wins, so a Low, a Medium and a High mod of one setting can sit side by side with one on.
 */
public final class UnitySettingsMods {
    private UnitySettingsMods() {}

    public static final String FILE = "unity_settings.txt";
    /** Each file is read and written whole; a larger one is left alone (a game's settings files are a few MB) */
    public static final long MAX_BYTES = 64L << 20;

    public static final class Edit {
        public long offset; public boolean isFloat; public int oldBits, newBits;
    }
    public static final class Spec {
        public final LinkedHashMap<String, List<Edit>> files = new LinkedHashMap<>();
        public final Map<String, Long> sizes = new TreeMap<>();
    }

    private static int bits(String kind, String v, int n, String raw) throws IOException {
        try {
            if (kind.equals("i32")) return Integer.parseInt(v);
            if (kind.equals("f32")) return Float.floatToRawIntBits(Float.parseFloat(v));
        } catch (NumberFormatException e) { /* below */ }
        throw new IOException(FILE + " line " + n + ": " + raw);
    }

    public static Spec parse(String text) throws IOException {
        Spec s = new Spec();
        String cur = null;
        int n = 0;
        for (String raw : text.split("\r?\n")) {
            n++;
            String line = raw.trim();
            if (line.isEmpty() || line.startsWith("#")) continue;
            String[] t = line.split("\\s+");
            if (t[0].equals("file") && t.length == 2) {
                cur = t[1];
                if (cur.startsWith("/") || cur.contains("..")) throw new IOException(FILE + ": paths are relative to the RomFS");
                s.files.computeIfAbsent(cur, k -> new ArrayList<>());
            } else if (t[0].equals("size") && t.length == 2 && cur != null) {
                try { s.sizes.put(cur, Long.parseLong(t[1])); } catch (NumberFormatException e) { throw new IOException(FILE + " line " + n + ": " + raw); }
            } else if (t[0].equals("set") && t.length == 5 && cur != null) {
                Edit e = new Edit();
                try { e.offset = t[1].startsWith("0x") ? Long.parseLong(t[1].substring(2), 16) : Long.parseLong(t[1]); } catch (NumberFormatException x) { throw new IOException(FILE + " line " + n + ": " + raw); }
                e.isFloat = t[2].equals("f32");
                e.oldBits = bits(t[2], t[3], n, raw); e.newBits = bits(t[2], t[4], n, raw);
                s.files.get(cur).add(e);
            } else throw new IOException(FILE + " line " + n + ": " + raw);
        }
        if (s.files.isEmpty()) throw new IOException(FILE + " has no \"file\" line");
        return s;
    }

    /** Applies edits to data (in place). done: offsets already set by an earlier mod. Returns the number applied; reasons in notes. */
    public static int apply(byte[] data, String file, String mod, Spec s, Set<Long> done, List<String> notes) {
        Long size = s.sizes.get(file);
        if (size != null && size != data.length) { notes.add("unity settings: " + mod + ": " + file + " is " + data.length + " bytes, not " + size + ": skipped"); return 0; }
        ByteBuffer b = ByteBuffer.wrap(data).order(ByteOrder.LITTLE_ENDIAN);
        int n = 0;
        for (Edit e : s.files.get(file)) {
            if (done.contains(e.offset)) continue;   // an earlier mod set it
            if (e.offset < 0 || e.offset + 4 > data.length || b.getInt((int) e.offset) != e.oldBits) {
                notes.add("unity settings: " + mod + ": " + file + " at 0x" + Long.toHexString(e.offset) + " does not hold the expected value: skipped");
                continue;
            }
            b.putInt((int) e.offset, e.newBits); done.add(e.offset); n++;
        }
        return n;
    }

    public static List<ModStore.Mod> withSettings(List<ModStore.Mod> mods) {
        List<ModStore.Mod> out = new ArrayList<>();
        for (ModStore.Mod m : mods) if (m.enabled && m.hasUnitySettings()) out.add(m);
        return out;
    }

    /** Builds the patched copies for these mods (priority order) into {@code <files>/mods_stage/<TITLE>/unity-settings/romfs}; returns that folder or null */
    public static File stage(File filesDir, String titleId, List<ModStore.Mod> mods, File romfs, List<String> notes) throws IOException {
        List<ModStore.Mod> mine = withSettings(mods);
        File root = new File(new File(new File(filesDir, "mods_stage"), titleId.toUpperCase(Locale.ROOT)), "unity-settings");
        deleteTree(root);
        if (mine.isEmpty()) return null;
        if (romfs == null || !romfs.isDirectory()) { notes.add("unity settings: the game's RomFS is not a folder here, so the settings mods are not applied"); return null; }
        Map<String, byte[]> data = new LinkedHashMap<>();
        Map<String, Set<Long>> done = new TreeMap<>();
        List<String> names = new ArrayList<>();
        for (ModStore.Mod m : mine) {
            Spec s;
            try { s = parse(new String(Files.readAllBytes(m.unitySettings().toPath()), StandardCharsets.UTF_8)); }
            catch (IOException e) { notes.add("unity settings: mod \"" + m.name + "\" skipped: " + e.getMessage()); continue; }
            int applied = 0;
            for (String file : s.files.keySet()) {
                byte[] d = data.get(file);
                if (d == null) {
                    File src = new File(romfs, file);
                    if (!src.isFile()) { notes.add("unity settings: " + file + " is not in the game's RomFS: \"" + m.name + "\" skipped for it"); continue; }
                    if (src.length() > MAX_BYTES) { notes.add("unity settings: " + file + " is too large to patch: \"" + m.name + "\" skipped for it"); continue; }
                    d = Files.readAllBytes(src.toPath()); data.put(file, d);
                }
                applied += apply(d, file, m.name, s, done.computeIfAbsent(file, k -> new HashSet<>()), notes);
            }
            if (applied > 0) names.add(m.name + " (" + applied + ")");
        }
        int written = 0;
        for (Map.Entry<String, byte[]> e : data.entrySet()) {
            if (done.get(e.getKey()).isEmpty()) continue;
            File out = new File(new File(root, "romfs"), e.getKey());
            File dir = out.getParentFile();
            if (!dir.isDirectory() && !dir.mkdirs()) throw new IOException("cannot make " + dir);
            File tmp = new File(dir, out.getName() + ".partial");
            Files.write(tmp.toPath(), e.getValue());
            Files.move(tmp.toPath(), out.toPath(), StandardCopyOption.REPLACE_EXISTING);
            written++;
        }
        if (written == 0) return null;
        notes.add("unity settings: " + String.join(", ", names) + " in " + written + " file" + (written == 1 ? "" : "s"));
        return new File(root, "romfs");
    }

    private static void deleteTree(File f) {
        File[] kids = f.listFiles();
        if (kids != null) for (File k : kids) deleteTree(k);
        f.delete();
    }
}
