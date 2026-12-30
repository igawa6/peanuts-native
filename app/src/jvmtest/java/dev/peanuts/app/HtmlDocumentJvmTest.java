package dev.peanuts.app;

import dev.peanuts.mods.ModImporter;
import dev.peanuts.mods.ModStore;

import java.io.File;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.util.ArrayList;
import java.util.List;

/**
 * The game's own HTML pages laid out for a start (HtmlDocument), and a mod's manual_html (ModImporter, ModStore), on the JVM. {@code <scratch folder> [<file.nup> <selector>]}:
 * with a .nup, its pages are laid out and listed too. Prints "ok <n>", or the first failure and exits 1
 */
public final class HtmlDocumentJvmTest {
    private static final String ID = "0100FACE00C0C000";
    private static int n;

    static void check(boolean ok, String what) { if (!ok) throw new AssertionError(what); n++; }
    static void put(File f, String s) throws IOException { Files.createDirectories(f.getParentFile().toPath()); Files.write(f.toPath(), s.getBytes(StandardCharsets.UTF_8)); }
    static String get(File f) throws IOException { return f.isFile() ? new String(Files.readAllBytes(f.toPath()), StandardCharsets.UTF_8) : null; }

    static ModImporter.Result add(File pick, File root) { return ModImporter.importFrom(pick, root, ID, null, null, new ArrayList<>(), null, null); }

    public static void main(String[] a) throws Exception {
        try {
            File d = new File(a[0]), files = new File(d, "files"), out = new File(files, "html/" + ID), game = new File(d, "dump"), romfs = new File(game, "romfs"), mods = new File(d, "mods");
            put(new File(romfs, "x.bin"), "x");
            check(HtmlDocument.lay(out, game, null, romfs, List.of()) == null && !out.exists(), "a game without pages: nothing");

            put(new File(game, "manual_html/html-document/a.htdocs/index.html"), "game a");
            put(new File(game, "manual_html/html-document/s.htdocs/s.htm"), "game s");
            File doc = HtmlDocument.lay(out, game, null, romfs, List.of());
            check(doc != null && doc.getName().equals("html-document") && "game s".equals(get(new File(doc, "s.htdocs/s.htm"))), "a folder dump's pages");
            File kept = new File(doc, "a.htdocs/index.html");
            check(kept.setLastModified(1000000000000L) && HtmlDocument.lay(out, game, null, romfs, List.of()).equals(doc) && kept.lastModified() == 1000000000000L, "unchanged: not made again");

            File pick = new File(d, "pick");
            put(new File(pick, "atmosphere/contents/" + ID + "/manual_html/html-document/s.htdocs/s.htm"), "mod s");
            put(new File(pick, "atmosphere/contents/" + ID + "/manual_html/html-document/s.htdocs/book/a.jpg"), "art");
            ModImporter.Result r = add(pick, mods);
            check(r.ok && ModStore.KIND_FILES.equals(r.kind), "a mod of pages alone installs, as files: " + r.error);
            List<ModStore.Mod> list = ModStore.list(mods, ID);
            check(list.size() == 1 && list.get(0).hasManualHtml() && !list.get(0).hasRomfs(), "it is in the list with its pages");
            doc = HtmlDocument.lay(out, game, null, romfs, ModStore.enabledManualHtmlDirs(list));
            check("mod s".equals(get(new File(doc, "s.htdocs/s.htm"))) && "art".equals(get(new File(doc, "s.htdocs/book/a.jpg"))) && "game a".equals(get(new File(doc, "a.htdocs/index.html"))),
                    "the mod's page over the game's, the others the game's");
            list.get(0).enabled = false;
            doc = HtmlDocument.lay(out, game, null, romfs, ModStore.enabledManualHtmlDirs(list));
            check("game s".equals(get(new File(doc, "s.htdocs/s.htm"))) && !new File(doc, "s.htdocs/book").exists(), "switched off: the game's page again, nothing of the mod left");

            File bare = new File(d, "bare"), load = new File(d, "load"), other = new File(d, "other"), none = new File(d, "none");
            put(new File(bare, "manual_html/html-document/x.htm"), "x"); put(new File(load, "My pages/manual_html/html-document/x.htm"), "x");
            put(new File(other, "atmosphere/contents/0100000000010000/manual_html/html-document/x.htm"), "x"); check(none.mkdirs(), "folder");
            check(add(bare, new File(d, "m1")).ok, "manual_html at the top of the pick");
            r = add(load, new File(d, "m2")); check(r.ok && r.modName.equals("My pages"), "in one folder with the mod's name: " + r.error);
            r = add(other, new File(d, "m3")); check(!r.ok && r.error.contains("0100000000010000"), "another game's is refused: " + r.error);
            r = add(none, new File(d, "m4")); check(!r.ok && r.error.contains("manual_html"), "an empty pick is refused: " + r.error);

            if (a.length > 2) {
                File nupOut = new File(d, "nup");
                doc = HtmlDocument.lay(nupOut, new File(a[1]), a[2], null, List.of());
                check(doc != null, "the .nup has pages");
                try (java.util.stream.Stream<java.nio.file.Path> s = Files.walk(doc.toPath())) { System.out.println(s.filter(Files::isRegularFile).count() + " pages from the .nup"); }
            }
            System.out.println("ok " + n);
        } catch (Throwable t) { t.printStackTrace(); System.exit(1); }
    }
}
