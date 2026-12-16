package dev.peanuts.mods;

import java.io.ByteArrayOutputStream;
import java.io.File;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.StandardCopyOption;
import java.util.ArrayList;
import java.util.Collections;
import java.util.Comparator;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.TreeMap;

/**
 * Settings mods for an Unreal Engine game: a mod folder with a {@code ue_cvars.txt} changes console variables the game sets in its own config files, without a pak of its own, so
 * several mods stack (a patch pak replaces a whole config file, so two mods that each shipped one could not both apply). At a start the enabled mods' settings are merged into the game's
 * own copy of the config file (the one the engine reads: the highest-priority pak that holds it) and written as one small patch pak in the app's staging folder, which the start puts first in
 * {@code DM_ROMFS_OVERLAY} ({@link ModRuntime#romfsOverlayEnv}). Nothing of the player's files is changed. Plain Java, no android.*, so a JVM test runs it.
 * <p>
 * {@code ue_cvars.txt}: {@code # comments}; {@code pak <path of the patch pak in the RomFS>} (e.g. Biomutant/Content/Paks/Biomutant-Switch_99_P.pak: a name the engine loads after the game's own
 * and its patches); {@code file <path of the config file inside the paks>} (e.g. Biomutant/Config/Switch/SwitchDeviceProfiles.ini); then {@code r.Name=value} lines. A value replaces the game's
 * {@code +CVars=r.Name=...} line in every profile that sets it (a console and a handheld profile may both), and a cvar the game does not set is added to the first {@code DeviceProfile}
 * section. Of two mods that set one cvar the one earlier in the list wins (the list is the priority order). Only {@code +CVars=} lines of a device profile are merged.
 */
public final class UeCvarMods {
    private UeCvarMods() {}

    public static final String FILE = "ue_cvars.txt";

    /** One mod's settings: the patch pak it goes in, the config file it changes and the values, in file order */
    public static final class Spec {
        public String pak, file;
        public final LinkedHashMap<String, String> cvars = new LinkedHashMap<>();
    }

    public static Spec parse(String text) throws IOException {
        Spec s = new Spec();
        int n = 0;
        for (String raw : text.split("\r?\n")) {
            n++;
            String line = raw.trim();
            if (line.isEmpty() || line.startsWith("#")) continue;
            if (line.startsWith("pak ")) { s.pak = line.substring(4).trim(); continue; }
            if (line.startsWith("file ")) { s.file = line.substring(5).trim(); continue; }
            int eq = line.indexOf('=');
            String name = eq > 0 ? line.substring(0, eq).trim() : "";
            if (!name.matches("[A-Za-z0-9_.]+")) throw new IOException(FILE + " line " + n + ": " + raw);
            s.cvars.put(name, line.substring(eq + 1).trim());
        }
        if (s.pak == null || s.file == null) throw new IOException(FILE + " needs a \"pak\" line and a \"file\" line");
        if (s.pak.startsWith("/") || s.pak.contains("..") || s.file.startsWith("/") || s.file.contains("..")) throw new IOException(FILE + ": paths are relative to the RomFS and the pak");
        return s;
    }

    /** What a merge did, for the run log */
    public static final class Merged {
        public String text;
        public int replaced, added;   // lines whose value changed (or was already that value), cvars added to the first DeviceProfile section
        public final List<String> notFound = new ArrayList<>();
    }

    /** The config text with these cvars set: every {@code +CVars=name=...} line of the name takes the value; a cvar no line sets goes after the last {@code +CVars=} line of the first
     *  {@code [... DeviceProfile]} section (or right after its header when it has none). The text's line ends are kept. */
    public static Merged merge(String ini, Map<String, String> cvars) {
        Merged m = new Merged();
        String eol = ini.contains("\r\n") ? "\r\n" : "\n";
        String bom = ini.startsWith("\uFEFF") ? "\uFEFF" : "";   // a UTF-8 byte order mark would hide the first line's [... DeviceProfile] header: kept, and put back in front
        String[] lines = ini.substring(bom.length()).split("\r?\n", -1);
        Map<String, String> want = new LinkedHashMap<>();
        for (Map.Entry<String, String> e : cvars.entrySet()) want.put(e.getKey().toLowerCase(Locale.ROOT), e.getValue());
        java.util.Set<String> seen = new java.util.HashSet<>();
        int firstProfile = -1, lastCvarInFirst = -1;
        boolean inFirst = false;
        for (int i = 0; i < lines.length; i++) {
            String l = lines[i];
            if (l.startsWith("[")) {
                inFirst = firstProfile < 0 && l.trim().endsWith("DeviceProfile]");
                if (inFirst) firstProfile = i;
                else if (firstProfile >= 0) inFirst = false;
                continue;
            }
            if (!l.startsWith("+CVars=")) continue;
            if (inFirst) lastCvarInFirst = i;
            String rest = l.substring(7);
            int eq = rest.indexOf('=');
            if (eq <= 0) continue;
            String key = rest.substring(0, eq).toLowerCase(Locale.ROOT);
            String v = want.get(key);
            if (v == null) continue;
            lines[i] = "+CVars=" + rest.substring(0, eq) + "=" + v; m.replaced++; seen.add(key);
        }
        List<String> out = new ArrayList<>();
        List<String> add = new ArrayList<>();
        for (Map.Entry<String, String> e : cvars.entrySet()) if (!seen.contains(e.getKey().toLowerCase(Locale.ROOT))) add.add("+CVars=" + e.getKey() + "=" + e.getValue());
        int insertAfter = lastCvarInFirst >= 0 ? lastCvarInFirst : firstProfile;
        for (int i = 0; i < lines.length; i++) {
            out.add(lines[i]);
            if (i == insertAfter && !add.isEmpty()) { out.addAll(add); m.added = add.size(); }
        }
        if (insertAfter < 0) for (String a : add) m.notFound.add(a.substring(7, a.indexOf('=', 7)));
        m.text = bom + String.join(eol, out);
        return m;
    }

    /** The mods' settings that apply at this start: the enabled mods with a {@code ue_cvars.txt}, in priority order. */
    public static List<ModStore.Mod> withSettings(List<ModStore.Mod> mods) {
        List<ModStore.Mod> out = new ArrayList<>();
        for (ModStore.Mod m : mods) if (m.enabled && m.hasUeCvars()) out.add(m);
        return out;
    }

    /** A pak's load order: a patch pak ({@code *_P.pak}) after the others, and of two patch paks the one with the higher number before {@code _P} ({@code _10_P} after
     *  {@code _9_P}), as the engine's pak platform file orders them; a name alone would put {@code _9_P} last. */
    static int pakOrder(String name) {
        if (!name.endsWith("_P.pak")) return 0;
        String stem = name.substring(0, name.length() - "_P.pak".length());
        int u = stem.lastIndexOf('_');
        int n = 1;
        if (u >= 0) try { n = Math.max(1, Integer.parseInt(stem.substring(u + 1)) + 1); } catch (NumberFormatException e) { n = 1; }
        return 100 * n;
    }

    /** Where the engine reads a path in a RomFS folder's paks from: the pak that holds it with the highest load order (a patch pak, {@code *_P.pak}, after the others, each by name), or null */
    static byte[] effective(File romfs, String pakPath, String file, List<String> notes) throws IOException {
        File dir = new File(romfs, pakPath.contains("/") ? pakPath.substring(0, pakPath.lastIndexOf('/')) : "");
        File[] paks = dir.listFiles((d, n) -> n.toLowerCase(Locale.ROOT).endsWith(".pak"));
        if (paks == null || paks.length == 0) return null;
        List<File> order = new ArrayList<>(List.of(paks));
        order.sort(Comparator.<File>comparingInt(f -> pakOrder(f.getName())).thenComparing(File::getName));
        Collections.reverse(order);   // the last to load wins: look there first
        for (File p : order) {
            try {
                byte[] b = UePak.read(p, Collections.singletonList(file)).get(file);
                if (b != null) { notes.add("ue cvars: " + file + " read from " + p.getName()); return b; }
            } catch (IOException e) { notes.add("ue cvars: " + p.getName() + " not read: " + e.getMessage()); }
        }
        return null;
    }

    /**
     * Builds the patch pak(s) for these mods (in priority order) into {@code <files>/mods_stage/<TITLE>/ue-cvars/romfs/…} and returns that {@code romfs} folder, or null when no enabled mod has
     * settings or none could be applied (the reasons are in notes: lines for the run log). A mod whose game file cannot be found or read is left out; the others still apply.
     */
    public static File stage(File filesDir, String titleId, List<ModStore.Mod> mods, File romfs, List<String> notes) throws IOException {
        List<ModStore.Mod> mine = withSettings(mods);
        File root = new File(new File(new File(filesDir, "mods_stage"), titleId.toUpperCase(Locale.ROOT)), "ue-cvars");
        deleteTree(root);
        if (mine.isEmpty()) return null;
        if (romfs == null || !romfs.isDirectory()) { notes.add("ue cvars: the game's RomFS is not a folder here, so the settings mods are not applied"); return null; }
        // group by (pak, file): the first mod's value for a cvar wins
        Map<String, Map<String, Map<String, String>>> groups = new TreeMap<>();   // pak → file → cvar → value
        List<String> names = new ArrayList<>();
        for (ModStore.Mod m : mine) {
            Spec s;
            try { s = parse(new String(Files.readAllBytes(m.ueCvars().toPath()), StandardCharsets.UTF_8)); }
            catch (IOException e) { notes.add("ue cvars: mod \"" + m.name + "\" skipped: " + e.getMessage()); continue; }
            Map<String, String> into = groups.computeIfAbsent(s.pak, k -> new TreeMap<>()).computeIfAbsent(s.file, k -> new TreeMap<>(String.CASE_INSENSITIVE_ORDER));   // a cvar's name has no case
            for (Map.Entry<String, String> e : s.cvars.entrySet()) into.putIfAbsent(e.getKey(), e.getValue());
            names.add(m.name);
        }
        File out = new File(root, "romfs");
        int pakCount = 0;
        for (Map.Entry<String, Map<String, Map<String, String>>> g : groups.entrySet()) {
            Map<String, byte[]> files = new TreeMap<>();
            for (Map.Entry<String, Map<String, String>> f : g.getValue().entrySet()) {
                byte[] base = effective(romfs, g.getKey(), f.getKey(), notes);
                if (base == null) { notes.add("ue cvars: " + f.getKey() + " is in none of the game's paks: its settings mods are not applied"); continue; }
                Merged merged = merge(new String(base, StandardCharsets.UTF_8), f.getValue());
                if (!merged.notFound.isEmpty()) notes.add("ue cvars: no DeviceProfile section to add " + merged.notFound + " to");
                notes.add("ue cvars: " + f.getKey() + ": " + merged.replaced + " lines set, " + merged.added + " cvars added");
                if (merged.replaced + merged.added == 0) { notes.add("ue cvars: " + f.getKey() + ": nothing set, so the game's own file stays"); continue; }   // a file in another encoding is not written back garbled
                files.put(f.getKey(), merged.text.getBytes(StandardCharsets.UTF_8));
            }
            if (files.isEmpty()) continue;
            if (new File(romfs, g.getKey()).exists()) { notes.add("ue cvars: " + g.getKey() + " is a pak the game has: the settings mods that name it are not applied"); continue; }   // the overlay would hide the game's whole pak
            File pak = new File(out, g.getKey());
            File dir = pak.getParentFile();
            if (!dir.isDirectory() && !dir.mkdirs()) throw new IOException("cannot make " + dir);
            File tmp = new File(dir, pak.getName() + ".partial");
            Files.write(tmp.toPath(), UePak.build(files));
            Files.move(tmp.toPath(), pak.toPath(), StandardCopyOption.REPLACE_EXISTING);
            pakCount++;
        }
        if (pakCount == 0) return null;
        notes.add("ue cvars: " + names.size() + " settings mods (" + String.join(", ", names) + ") in " + pakCount + " patch pak" + (pakCount == 1 ? "" : "s"));
        return out;
    }

    private static void deleteTree(File f) {
        File[] kids = f.listFiles();
        if (kids != null) for (File k : kids) deleteTree(k);
        f.delete();
    }
}
