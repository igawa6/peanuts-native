package dev.peanuts.app;

import java.util.Map;

/** DriverChoice on the JVM (packer/tests/test_android_driverchoice.py): a program's title ID is its application's with the program index in the low byte, and a
 *  program's GPU driver pick is its own when it has one, else its application's. Prints "ok" or throws */
public final class DriverChoiceJvmTest {
    private static void check(boolean c, String what) { if (!c) throw new AssertionError(what); }

    public static void main(String[] args) {
        check("010049900F546000".equals(DriverChoice.application("010049900F546003")), "program 3's application");
        check("010049900F546000".equals(DriverChoice.application("010049900F546002")), "program 2's application");
        check("010049900F546000".equals(DriverChoice.application("010049900F546000")), "program 0 is its own application");
        check("010049900F546000".equals(DriverChoice.application("010049900f546003")), "lower case becomes the application's upper-case ID");
        check("010049900F546010".equals(DriverChoice.application("010049900F546010")), "low byte 0x10 is not a program index");
        check("010049900F5460FF".equals(DriverChoice.application("010049900F5460FF")), "low byte 0xFF is not a program index");
        check("100".equals(DriverChoice.application("100")), "a short hex string is not a 16-digit title ID");
        check(DriverChoice.application(null) == null, "null");
        check("not-a-title".equals(DriverChoice.application("not-a-title")), "a title that is not hex is unchanged");

        Map<String, String> picks = Map.of("010049900F546000", "Turnip");
        check("010049900F546000".equals(DriverChoice.choiceId("010049900F546003", picks::get)), "a program uses its application's pick");
        check("010049900F546003".equals(DriverChoice.choiceId("010049900F546003", t -> "010049900F546003".equals(t) ? "System" : "Turnip")),
                "the program's own pick wins");
        check("010049900F546003".equals(DriverChoice.choiceId("010049900F546003", t -> null)), "no pick anywhere: the program's own key");
        check("010049900F546000".equals(DriverChoice.choiceId("010049900F546000", picks::get)), "the application itself");
        check("010049900F546010".equals(DriverChoice.choiceId("010049900F546010", picks::get)), "low byte 0x10 does not inherit 010049900F546000's pick");
        check("010049900F546000".equals(DriverChoice.choiceId("010049900f546003", picks::get)), "a lower-case program inherits the application's pick");
        check(DriverChoice.choiceId(null, t -> null) == null, "null title id");
        System.out.println("ok");
    }
}