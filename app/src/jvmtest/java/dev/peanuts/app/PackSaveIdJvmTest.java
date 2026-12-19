package dev.peanuts.app;

import java.io.File;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.HashMap;
import java.util.List;
import java.util.Map;

/**
 * Pack.saveId (the launcher's one save identity): a pack's application row names the title ID whose save its game uses, so a collection member imported as its own tile
 * and a program pack save as the application does. A pack without a trustworthy application row (an older pack, a missing or unreadable folder, a value that is not
 * 16 hex digits) keeps the game's own title ID. The saves folder of Settings › Library (SavesFolder.games) counts a member's tile under the application's save, the
 * folder its start plays. Driven by packer/tests/test_android_save_identity.py with synthetic pack folders; no game files.
 */
public final class PackSaveIdJvmTest {
    private static int failed;

    private PackSaveIdJvmTest() {}

    private static void check(String want, String got, String what) {
        if (!want.equals(got)) {
            System.out.println("FAIL " + what + ": want " + want + ", got " + got);
            failed++;
        }
    }

    /** A pack folder holding this pack.tsv and its module's code, as Pack.read needs them */
    private static File pack(File root, String name, String titleId, String program, String application) throws IOException {
        File d = new File(root, name);
        if (!d.mkdirs() && !d.isDirectory()) throw new IOException("cannot make " + d);
        StringBuilder t = new StringBuilder()
                .append("format\t1\n").append("title_id\t").append(titleId).append('\n').append("name\tTest\n").append("version\t0\n")
                .append("target\tandroid\n").append("modules\tmain\n").append("romfs\tromfs\n");
        if (program != null) t.append("program\t").append(program).append('\n');
        if (application != null) t.append("application\t").append(application).append('\n');
        Files.write(d.toPath().resolve("pack.tsv"), t.toString().getBytes(StandardCharsets.UTF_8));
        Files.write(d.toPath().resolve("main.patched.bin"), new byte[] {0});
        return d;
    }

    /** Folders.saveId over a tile's title ID and pack folder, as DefaultSaves gives it to SavesFolder.games */
    private static String saveId(String titleId, String packDir) { return packDir == null || packDir.isEmpty() ? titleId : Pack.saveId(new File(packDir), titleId); }

    /**
     * A change of the saves folder (SavesFolder.games) names a collection member's tile by its application's save, the one its start plays, so that save is the
     * one copied, checked for a running game and labelled with the tile's name; never a second, empty folder under the member's own ID
     */
    private static void savesFolder(File root, String app, String member, File memberPack) throws IOException {
        File appSaves = new File(root, "app-saves"), folder = new File(root, "Switch saves");
        for (File d : new File[] {new File(appSaves, app), folder})
            if (!d.mkdirs() && !d.isDirectory()) throw new IOException("cannot make " + d);
        Files.write(new File(appSaves, app + "/save.bin").toPath(), new byte[] {1});
        List<File> roots = Arrays.asList(appSaves, folder);
        Map<String, String> profiles = new HashMap<>();
        profiles.put(app, "Collection (profile)");
        profiles.put(member, "Member (profile)");

        List<String[]> tiles = new ArrayList<>();
        tiles.add(new String[] {member, memberPack.getPath(), "Member tile"});
        Map<String, String> ids = SavesFolder.games(tiles, PackSaveIdJvmTest::saveId, roots, profiles);
        check("[" + app + "]", ids.keySet().toString(), "the saves folder counts a member's tile under its application's save");
        check("Member tile", String.valueOf(ids.get(app)), "the application's save is labelled with the member tile's name");
        check(new File(folder, app).getPath(), SavesFolder.folderIn(folder, saveId(member, memberPack.getPath())).getPath(),
                "the member's folder in the saves folder is the application's");

        tiles.add(new String[] {app, null, "Collection tile"});
        ids = SavesFolder.games(tiles, PackSaveIdJvmTest::saveId, roots, profiles);
        check("[" + app + "]", ids.keySet().toString(), "the application's tile and its member's name one save");
        check("Collection tile", String.valueOf(ids.get(app)), "the application's own tile names it");

        File earlier = new File(appSaves, member);   // the member tile's own folder from before its pack named the application: still copied, under its own ID
        if (!earlier.mkdirs() && !earlier.isDirectory()) throw new IOException("cannot make " + earlier);
        ids = SavesFolder.games(tiles, PackSaveIdJvmTest::saveId, roots, profiles);
        check("[" + app + ", " + member + "]", ids.keySet().toString(), "an earlier folder under the member's own ID is still listed");
        check("Member (profile)", String.valueOf(ids.get(member)), "an earlier folder is named by its profile");
    }

    public static void main(String[] args) throws Exception {
        if (args.length != 1) throw new IllegalArgumentException("usage: PackSaveIdJvmTest <work folder>");
        File root = new File(args[0]);
        String app = "0100670014482000", member = "0100670014482002";
        String edition = "040015100B514000", program1 = "040015100B514001";

        check(app, Pack.saveId(pack(root, "ordinary", app, null, null), app), "an ordinary pack keeps the title's ID");
        File m = pack(root, "member", member, "2", app);
        check(app, Pack.saveId(m, member), "a collection member's tile saves as the application");
        check(app, Pack.read(m).saveId(member), "the instance method agrees (the pack GameActivity read)");
        check(program1, Pack.saveId(m, program1), "a pack of another title cannot select this title's save");
        check(edition, Pack.saveId(pack(root, "edition", program1, "1", edition), program1), "a program pack saves as the application");
        check("010067001448200A", Pack.saveId(pack(root, "lower", member, "2", "010067001448200a"), member), "a row is read as upper case, as the packer writes it");
        check(member, Pack.saveId(pack(root, "own", member, "2", member), member), "a row naming the game itself changes nothing");

        String[] bad = {"not-a-title", "010067001448200", "01006700144820000", "../../saves", "01006700144820-0", "0000000000000000"};
        for (int i = 0; i < bad.length; i++)
            check(member, Pack.saveId(pack(root, "bad-" + i, member, "2", bad[i]), member), "an untrustworthy application row is not used: " + bad[i]);
        check(member, Pack.saveId(pack(root, "empty", member, "2", ""), member), "an empty row is not used");

        File gone = new File(root, "gone");
        check(member, Pack.saveId(gone, member), "a missing pack folder keeps the title's ID");
        File noTsv = new File(root, "no-tsv");
        if (!noTsv.mkdirs() && !noTsv.isDirectory()) throw new IOException("cannot make " + noTsv);
        check(member, Pack.saveId(noTsv, member), "a folder without pack.tsv keeps the title's ID");
        File broken = new File(root, "broken");
        if (!broken.mkdirs() && !broken.isDirectory()) throw new IOException("cannot make " + broken);
        Files.write(broken.toPath().resolve("pack.tsv"), "format\t1\ntarget\tandroid\n".getBytes(StandardCharsets.UTF_8));
        check(member, Pack.saveId(broken, member), "an unreadable pack keeps the title's ID");

        savesFolder(root, app, member, m);

        if (failed != 0) { System.out.println(failed + " failed"); System.exit(1); }
        System.out.println("ok");
    }
}
