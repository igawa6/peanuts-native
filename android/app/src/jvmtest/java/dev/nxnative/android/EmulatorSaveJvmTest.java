package dev.nxnative.android;
// PEANUTS: new file. EmulatorSave on the JVM (peanuts/tests/test_emulator_save.py): this game's save found inside a Switch emulator's save folder (issue #375)

import java.io.File;
import java.io.FileOutputStream;
import java.io.IOException;
import java.nio.charset.StandardCharsets;

public final class EmulatorSaveJvmTest {
    static int n;
    static final String TOTK = "0100F2C0115B6000", BOTW = "01007EF00011E000", A = "F255133E7DABC494CD4B3089D53DB2DB", B = "85DB91DCBD304DA4C24810CF9BF88573";

    static void check(boolean ok, String what) {
        n++;
        if (!ok) { System.out.println("FAIL " + what); System.exit(1); }
    }

    static void write(File f, String text, long time) throws IOException {
        f.getParentFile().mkdirs();
        try (FileOutputStream o = new FileOutputStream(f)) { o.write(text.getBytes(StandardCharsets.UTF_8)); }
        if (time > 0) f.setLastModified(time);
    }

    public static void main(String[] args) throws IOException {
        File t = new File(args[0]);
        // the save itself (what Import save… always took): nothing found, nothing refused
        File own = new File(t, "own/" + TOTK);
        write(new File(own, "option.sav"), "o", 0); write(new File(own, "slot_00/progress.sav"), "p", 0);
        EmulatorSave.Look l = EmulatorSave.look(own, TOTK);
        check(l.found.isEmpty() && l.others == 0 && EmulatorSave.refuse(own, l, TOTK) == null, "the save itself is taken as it is");

        // a user's folder of the emulator: every game of that user, this game's among them
        File user = new File(t, "tree/user/save/0000000000000000/" + A);
        write(new File(user, TOTK + "/option.sav"), "tears", 2_000_000_000L); write(new File(user, TOTK + "/slot_00/progress.sav"), "progress", 3_000_000_000L);
        write(new File(user, BOTW + "/option.sav"), "breath", 1_000_000_000L);
        write(new File(user, "0100152000022000/userdata.dat"), "kart", 0);
        l = EmulatorSave.look(user, TOTK);
        check(l.found.size() == 1 && l.found.get(0).dir.equals(new File(user, TOTK)) && l.others == 2, "a user's folder: this game's folder, " + l.found.size() + " found, " + l.others + " others");
        check(l.found.get(0).files == 2 && l.found.get(0).bytes == 13 && l.found.get(0).newest == 3_000_000_000L && l.found.get(0).user.equals(""), "its files, bytes and newest time");
        check(EmulatorSave.look(user, TOTK.toLowerCase(java.util.Locale.ROOT)).found.size() == 1, "the title ID in either case");

        // the emulator's whole tree, two users with this game: the newest first, each with its user; the device save (the all-zero user) is no user's save
        File other = new File(t, "tree/user/save/0000000000000000/" + B);
        write(new File(other, TOTK + "/option.sav"), "older", 1_500_000_000L);
        write(new File(t, "tree/user/save/0000000000000000/00000000000000000000000000000000/" + TOTK + "/device.bin"), "device", 4_000_000_000L);
        write(new File(t, "tree/system/save/8000000000000010/su/avators/profiles.dat"), "x", 0);
        new File(other, BOTW).mkdirs();   // an empty folder is no save
        for (String top : new String[] {"tree", "tree/user", "tree/user/save", "tree/user/save/0000000000000000"}) {
            l = EmulatorSave.look(new File(t, top), TOTK);
            check(l.found.size() == 2 && l.found.get(0).user.equals(A) && l.found.get(1).user.equals(B), "from " + top + ": both users, the newest first (" + l.found.size() + ")");
        }
        l = EmulatorSave.look(new File(t, "tree"), BOTW);
        check(l.found.size() == 1 && l.found.get(0).user.equals(A), "an empty folder of the game is not offered");
        check(EmulatorSave.label(l.found.get(0)).startsWith("User F255133E…\n1 file, ") && EmulatorSave.label(l.found.get(0)).contains("last saved 1970-01-1"), "label: " + EmulatorSave.label(l.found.get(0)));
        File nand = new File(t, "nand");
        write(new File(nand, "nand/user/save/0000000000000000/" + A + "/" + TOTK + "/option.sav"), "n", 0);
        check(EmulatorSave.look(nand, TOTK).found.size() == 1, "under nand/ too");

        // a user's folder without this game: refused, with the folder to pick; a folder with files of its own is not
        l = EmulatorSave.look(user, "0100000000010000");
        String why = EmulatorSave.refuse(user, l, "0100000000010000");
        check(l.found.isEmpty() && why != null && why.contains("3 other games") && why.contains("0100000000010000"), "other games only: refused: " + why);
        write(new File(own, "0100152000022000/x"), "x", 0);
        l = EmulatorSave.look(own, TOTK);
        check(EmulatorSave.refuse(own, l, TOTK) == null, "a save with a folder that looks like a title ID, and files of its own, is still taken");
        System.out.println("PASS " + n);
    }
}
