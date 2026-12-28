// the Mii editor's edits when Android builds it again (Settings › Users, Miis)
package dev.peanuts.mii;

import java.util.ArrayDeque;
import java.util.Arrays;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Random;

/** MiiEditState on the JVM (tests/test_mii_editor.py): the edited Mii and the Undo steps survive the editor's saved state */
public final class MiiEditStateJvmTest {
    static int fails;
    static void check(boolean ok, String what) { if (!ok) { fails++; System.out.println("FAIL " + what); } }

    private static void gameEditor() {
        MiiStore.Mii a = MiiEditState.forGame(null), b = MiiEditState.forGame(null);
        byte[] made = MiiEditState.gameResult(a, null);
        check(made.length == 0x58 && MiiEditState.checked(made) != null, "create returns a complete CharInfo");
        check(!Arrays.equals(a.createId, b.createId), "each new game Mii gets its own ID");

        made[38] = 3; made[44] = 2;
        byte[] original = made.clone();
        MiiStore.Mii copy = MiiEditState.forGame(made);
        check(Arrays.equals(made, MiiEditState.gameResult(copy, made)), "an untouched Mii keeps its non-editable fields too");
        copy.name = "Zoë";
        copy.set("hair_type", 131);
        MiiStore.Mii restored = MiiEditState.mii(MiiEditState.mii(copy));   // activity recreated
        byte[] result = MiiEditState.gameResult(restored, made);
        MiiStore.Mii edited = MiiEditState.checked(result);
        check(edited != null && Arrays.equals(edited.createId, a.createId) && edited.name.equals("Zoë") && edited.get("hair_type") == 131,
                "the game gets the edits under the same ID");
        check(result[38] == 3 && result[43] == 0 && result[44] == 2, "region and type survive recreation");
        check(Arrays.equals(original, made), "editing and discarding leave the game's input untouched");

        check(MiiEditState.checked(null) == null, "no Mii returned on cancellation");
        check(MiiEditState.forGame(new byte[0]) == null && MiiEditState.forGame(Arrays.copyOf(made, made.length + 1)) == null, "malformed edits never create a new Mii");
        for (int[] bad : new int[][] {{16, 0}, {36, 1}, {38, 4}, {43, 2}, {44, 4}, {49, 132}, {65, 2}}) {
            byte[] invalid = made.clone();
            invalid[bad[0]] = (byte) bad[1];
            check(MiiEditState.forGame(invalid) == null, "reject bad game CharInfo field at " + bad[0]);
        }
        Arrays.fill(made, 0, 16, (byte) 0);
        check(MiiEditState.checked(made) == null, "a result needs an identity");
    }

    public static void main(String[] a) {
        gameEditor();
        Random r = new Random(7);
        MiiStore.Mii m = MiiStore.random("Zoë", r);
        m.set("hair_type", 131); m.set("eyebrow_y", 3); m.set("mole_y", 30);
        MiiStore.Mii back = MiiEditState.mii(MiiEditState.mii(m));
        check(back != null && back.name.equals("Zoë") && Arrays.equals(back.createId, m.createId), "the Mii keeps its name and create ID");
        check(back != null && back.v.equals(m.v), "every field comes back, the ends of the ranges too");
        check(MiiEditState.mii((byte[]) null) == null && MiiEditState.mii(new byte[12]) == null, "no Mii from missing or short bytes");
        check(MiiEditState.mii(new byte[MiiStore.CHARINFO]) == null, "no Mii from an empty CharInfo");

        ArrayDeque<Map<String, Integer>> undo = new ArrayDeque<>();   // the editor's: push puts the newest first
        for (int i = 0; i < 5; i++) { undo.push(new LinkedHashMap<>(m.v)); m.set("hair_type", i); }
        ArrayDeque<Map<String, Integer>> again = new ArrayDeque<>(MiiEditState.undo(MiiEditState.undo(undo)));
        check(again.size() == 5, "five steps come back");
        check(again.pop().get("hair_type") == 3 && again.pop().get("hair_type") == 2, "the newest step is undone first, as before");
        check(again.peekLast().get("hair_type") == 131, "the oldest step is the Mii as it was first");
        Map<String, Integer> first = MiiEditState.undo(MiiEditState.undo(undo)).get(0);
        check(first.keySet().equals(m.v.keySet()), "a step has every field");

        ArrayDeque<Map<String, Integer>> many = new ArrayDeque<>();
        for (int i = 0; i < 250; i++) { Map<String, Integer> s = new LinkedHashMap<>(m.v); s.put("height", i % 128); many.push(s); }
        byte[] b = MiiEditState.undo(many);
        List<Map<String, Integer>> kept = MiiEditState.undo(b);
        check(kept.size() == MiiEditState.UNDO_KEPT && b.length == MiiEditState.UNDO_KEPT * MiiStore.FIELDS.size(), "at most " + MiiEditState.UNDO_KEPT + " steps, a byte a field");
        check(kept.get(0).get("height") == 249 % 128, "the newest steps are the ones kept");

        check(MiiEditState.undo((byte[]) null).isEmpty() && MiiEditState.undo(new byte[MiiStore.FIELDS.size() + 1]).isEmpty(), "no steps from missing or broken bytes");
        byte[] wild = new byte[MiiStore.FIELDS.size()];
        Arrays.fill(wild, (byte) 0xff);
        Map<String, Integer> clamped = MiiEditState.undo(wild).get(0);
        boolean inRange = true;
        for (MiiStore.Field fd : MiiStore.FIELDS) { int v = clamped.get(fd.key); if (v < fd.min || v > fd.max) inRange = false; }
        check(inRange, "a step's values stay in their fields' ranges");

        System.out.println(fails == 0 ? "PASS" : fails + " failures");
        System.exit(fails == 0 ? 0 : 1);
    }
}
