package dev.peanuts.build;

import java.io.File;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Collections;
import java.util.List;

/** PEANUTS: what a build takes in from the game's files (FileChoice, issue #867), on the JVM: peanuts/tests/test_file_choice.py runs it */
public final class FileChoiceJvmTest {
    private static final String D1 = "0100152000023001", D2 = "0100152000023002";

    private static void check(boolean ok, String what) { if (!ok) throw new AssertionError(what); }

    private static Reimport.Part part(int kind, String id, long version) { return new Reimport.Part(kind, id, version, null); }

    private static List<Reimport.Part> game(long update, String... dlcs) {
        List<Reimport.Part> l = new ArrayList<>();
        l.add(part(Reimport.BASE, "0100152000022000", 0));
        if (update > 0) l.add(part(Reimport.UPDATE, "0100152000022800", update));
        for (String d : dlcs) l.add(part(Reimport.DLC, d, 0));
        return l;
    }

    public static void main(String[] args) {
        FileChoice none = new FileChoice(FileChoice.NONE, Collections.<String>emptyList()), v1 = new FileChoice(65536, Arrays.asList("0100152000023002", D1.toLowerCase(), D1));
        check(FileChoice.ALL.update(65536) && FileChoice.ALL.update(131072) && FileChoice.ALL.dlc(D1) && FileChoice.ALL.all(), "nothing chosen: everything");
        check(!none.update(65536) && none.dlc(D1) && !none.all(), "no update");
        check(v1.update(65536) && !v1.update(131072) && !v1.update(0), "only the one picked");
        check(v1.without.equals(Arrays.asList(D1, D2)) && !v1.dlc(D1.toLowerCase()) && v1.dlc("0100152000023003"), "the DLC left out, once each, whatever the case");
        check(new FileChoice(-5, Collections.<String>emptyList()).all(), "no version is none picked");

        for (FileChoice c : new FileChoice[] {FileChoice.ALL, none, v1, new FileChoice(FileChoice.ANY, Arrays.asList(D1))}) {
            FileChoice r = FileChoice.parse(c.toString());
            check(r.update == c.update && r.without.equals(c.without), "read back: " + c);
        }
        for (String s : new String[] {null, "", "all", "x:1", "1"}) check(FileChoice.parse(s).all(), "not a choice: " + s);

        // the .nup that is there, against what the files give with the choice
        List<Reimport.Part> files = game(131072, D1, D2);
        check(FileChoice.ALL.holds(game(131072, D1, D2), files), "it holds everything");
        check(!none.holds(game(131072, D1, D2), files), "it has the update that was left out since");
        check(none.holds(game(0, D1, D2), files), "it was made without it");
        check(!FileChoice.ALL.holds(game(0, D1, D2), files), "the update goes in again");
        check(!new FileChoice(131072, Arrays.asList(D1)).holds(game(131072, D1, D2), files), "it has DLC that was left out since");
        check(new FileChoice(131072, Arrays.asList(D1)).holds(game(131072, D2), files) && !FileChoice.ALL.holds(game(131072, D2), files), "and one that goes in again");
        List<Reimport.Part> two = game(131072);
        two.add(part(Reimport.UPDATE, "0100152000022800", 65536));
        check(new FileChoice(65536, Collections.<String>emptyList()).holds(game(65536), two) && !new FileChoice(65536, Collections.<String>emptyList()).holds(game(131072), two), "the older of two updates");
        check(FileChoice.ALL.holds(two, game(131072)), "an older update beside the newest one is no difference: the game starts the newest");
        check(none.holds(game(131072), Collections.<Reimport.Part>emptyList()) && none.holds(Collections.<Reimport.Part>emptyList(), files), "files or a .nup that cannot be read: as it was");

        // one file that holds the game, its update and its DLC is one input
        File one = new File("one.nsp");
        BuildRequest r = new BuildRequest("0100152000022000", "Game", one, one, Arrays.asList(one, new File("dlc.nsp"), one), null, null);
        check(r.inputs().equals(Arrays.asList(one, new File("dlc.nsp"))), "each file once, the base first: " + r.inputs());
        System.out.println("ok");
    }
}
