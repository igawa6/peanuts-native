package dev.peanuts.app;

import java.io.File;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.util.ArrayList;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.TreeMap;

/**
 * The game's own HTML pages (OfflinePage): the package's manual_html folder, which the importer keeps in a .nup (nximport.c add_html) and a folder dump
 * may have beside its romfs, with the enabled mods' manual_html files over it. The pages are small, so they are laid out as plain files in one folder of the app, made again only when
 * the package, the mods or their files change. The folder is the document's html-document: the paths the game asks for start there.
 */
final class HtmlDocument {
    private HtmlDocument() {}

    static final String FOLDER = "manual_html";
    static final long MAX = 256L << 20;   // the importer's bound (HTML_MAX)

    /** The folder of the pages, or null: no pages in the game or in a mod, or they cannot be laid out (the host answers by itself then, as without this) */
    static File folder(File filesDir, String titleId, File game, String selector, File romfsDir, List<File> mods, java.util.function.Consumer<String> note) {
        File out = new File(filesDir, "html/" + titleId.toUpperCase(Locale.ROOT));
        try {
            return lay(out, game, selector, romfsDir, mods);
        } catch (IOException | RuntimeException e) {
            note.accept("[RED] the game's HTML pages: " + e.getMessage() + ": left out");
            return null;
        }
    }

    /** A page: a node of the .nup, or a file of a folder dump or a mod */
    private static final class Page {
        final Nup.Node node; final File file; final String mark; final long size;
        Page(Nup.Node n) { node = n; file = null; size = n.size; mark = hex(n.sha256); }
        Page(File f) { node = null; file = f; size = f.length(); mark = f.getPath() + "|" + f.lastModified(); }
    }

    static File lay(File out, File game, String selector, File romfsDir, List<File> mods) throws IOException {
        TreeMap<String, Page> pages = new TreeMap<>();
        Nup nup = null;
        if (Nup.isNup(game)) {
            nup = Nup.open(game);
            Nup.Pkg p = nup.resolve(selector);
            Nup.Node d = p == null ? null : nup.lookup(p, FOLDER);
            if (d != null && d.dir) nodes(nup, d, "", pages, 0);
        } else if (romfsDir != null && romfsDir.getParentFile() != null) files(new File(romfsDir.getParentFile(), FOLDER), "", pages, 0);
        for (int i = mods.size() - 1; i >= 0; i--) files(mods.get(i), "", pages, 0);   // the first mod wins, as for romfs
        if (pages.isEmpty()) return null;
        long sum = 0;
        StringBuilder s = new StringBuilder("pages 1\n");
        for (Map.Entry<String, Page> e : pages.entrySet()) { sum += e.getValue().size; s.append(e.getKey()).append('\t').append(e.getValue().size).append('\t').append(e.getValue().mark).append('\n'); }
        if (sum > MAX) throw new IOException("over " + (MAX >> 20) + " MiB of pages");
        File doc = new File(out, "html-document"), stamp = new File(out, "stamp.txt");
        byte[] want = s.toString().getBytes(StandardCharsets.UTF_8);
        if (doc.isDirectory() && stamp.isFile() && java.util.Arrays.equals(Files.readAllBytes(stamp.toPath()), want)) return doc;
        clear(out);
        for (Map.Entry<String, Page> e : pages.entrySet()) {
            File t = new File(out, e.getKey());
            Files.createDirectories(t.getParentFile().toPath());
            Page g = e.getValue();
            Files.write(t.toPath(), g.node != null ? nup.read(g.node, -1) : Files.readAllBytes(g.file.toPath()));
        }
        Files.write(stamp.toPath(), want);   // last: a layout cut short is made again
        return doc.isDirectory() ? doc : null;
    }

    /** out is this class's own folder, of plain files; a link in it is removed, never followed */
    private static void clear(File f) throws IOException {
        File[] kids = Files.isSymbolicLink(f.toPath()) ? null : f.listFiles();
        if (kids != null) for (File k : kids) clear(k);
        Files.deleteIfExists(f.toPath());
    }

    private static boolean plain(String n) { return !n.isEmpty() && !n.equals(".") && !n.equals("..") && n.indexOf('/') < 0 && n.indexOf('\\') < 0 && n.indexOf('\n') < 0; }

    private static void nodes(Nup nup, Nup.Node d, String at, Map<String, Page> out, int depth) throws IOException {
        if (depth > 32) throw new IOException("folders too deep");
        for (Nup.Node k : nup.children(d)) {
            if (!plain(k.name)) throw new IOException("a page with an unusable name");
            if (k.dir) nodes(nup, k, at + k.name + "/", out, depth + 1);
            else out.put(at + k.name, new Page(k));
        }
    }

    private static void files(File d, String at, Map<String, Page> out, int depth) {
        File[] kids = depth > 32 ? null : d.listFiles();
        if (kids == null) return;
        for (File k : kids) {
            if (!plain(k.getName()) || Files.isSymbolicLink(k.toPath())) continue;
            if (k.isDirectory()) files(k, at + k.getName() + "/", out, depth + 1);
            else if (k.isFile()) out.put(at + k.getName(), new Page(k));
        }
    }

    private static String hex(byte[] b) { StringBuilder s = new StringBuilder(); for (byte x : b) s.append(String.format(Locale.ROOT, "%02x", x & 0xff)); return s.toString(); }
}
