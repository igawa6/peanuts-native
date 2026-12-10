package dev.peanuts.controllers;

/** JoinState and PadKind on the JVM (no argument; prints "ok" or throws) */
public final class ControllersJvmTest {
    private static void eq(Object got, Object want, String what) {
        if (got == null ? want != null : !got.equals(want)) throw new AssertionError(what + ": got " + got + ", want " + want);
    }

    public static void main(String[] args) {
        // Mario Kart 8 Deluxe's 2P: 2 to 4 players, the Thor's controls on player 1, a controller on player 2
        JoinState s = JoinState.parse("open\t2\t4\t0\t1\t0\n1\t5\tAYN Thor\t-\t\n2\t12\t8BitDo Pro 2\t-\t\n3\t-1\t\t-\t\n4\t-1\t\t-\t\n");
        eq(s.min, 2, "min"); eq(s.max, 4, "max"); eq(s.canEnd, true, "can end"); eq(s.touchFree, false, "touch");
        eq(s.slots.size(), 4, "a place per player");
        eq(s.joined(), 2, "joined");
        eq(s.wants("Mario Kart 8 Deluxe"), "Mario Kart 8 Deluxe wants 2 to 4 players", "wants");
        eq(s.missing(), null, "enough");
        eq(JoinState.status(s.slots.get(0)), "Ready", "joined status");
        eq(JoinState.status(s.slots.get(2)), "Press L + R", "open status");
        eq(s.tag(0), null, "no tag on a joined place");
        eq(s.tag(2), "Optional", "above the minimum");
        eq(s.slots.get(1).name, "8BitDo Pro 2", "name");

        // Too few, a game colour and text, the on-screen controls free
        s = JoinState.parse("open\t2\t2\t0\t0\t1\n1\t-1\t\tff3020ff\tTeam Red\n2\t-1\t\t2040ffff\tTeam Blue\n");
        eq(s.wants(null), "This game wants 2 players", "no name");
        eq(s.missing(), "2 more players needed", "two missing");
        eq(s.tag(0), "Needed", "needed");
        eq(s.slots.get(0).colour, 0xFFFF3020, "colour, alpha dropped");
        eq(s.slots.get(1).text, "Team Blue", "the game's text");
        eq(s.touchFree, true, "touch can join");

        // One player, the on-screen controls joined
        s = JoinState.parse("open\t1\t1\t1\t1\t0\n1\t-2\tOn-screen controls\t-\t\n");
        eq(s.wants("Pikmin 4"), "Pikmin 4 wants 1 player", "one");
        eq(s.slots.get(0).onScreen(), true, "on-screen controls");
        eq(s.how(), "Press L and R together on the controller you want to play with.", "how, one");
        eq(JoinState.parse("open\t0\t4\t0\t0\t0\n").wants("Wonder"), "Wonder wants up to 4 players", "up to");
        eq(JoinState.parse("open\t0\t4\t0\t0\t0\n").missing(), "1 more player needed", "at least one");

        // A phone: a controller taken over on player 1, the on-screen controls may still take it (Play with touch over it)
        s = JoinState.parse("open\t2\t4\t0\t0\t1\n1\t12\tXbox Wireless Controller\t-\t\n2\t-1\t\t-\t\n3\t-1\t\t-\t\n4\t-1\t\t-\t\n");
        eq(s.touchFree && s.slots.get(0).joined(), true, "touch over a taken-over controller");
        eq(s.again, false, "an older host's header: not asked again");
        eq(JoinState.parse("open\t2\t4\t0\t1\t0\t1\n1\t5\tAYN Thor\t-\t\n").again, true, "asked again in handheld mode");

        // How the last window ended (the host's closed line)
        eq(java.util.Arrays.toString(JoinState.ended("closed\t1\t2\t0\n")), "[1, 2, 0]", "OK with two");
        eq(java.util.Arrays.toString(JoinState.ended("closed\t1\t2\t1\n")), "[1, 2, 1]", "OK, the on-screen controls player 1");
        eq(java.util.Arrays.toString(JoinState.ended("closed\t-1\t0\t0")), "[-1, 0, 0]", "canceled");
        eq(JoinState.ended("closed\n"), null, "an old host's closed line");
        eq(JoinState.ended("open\t2\t4\t0\t0\t0\n"), null, "open");
        eq(JoinState.ended(null), null, "null");

        // Closed, broken
        eq(JoinState.parse("closed\n"), null, "closed");
        eq(JoinState.parse("closed\t1\t2\t0\n"), null, "closed with its end");
        eq(JoinState.parse(null), null, "null");
        eq(JoinState.parse("open\t2\n"), null, "short header");

        // Lights as on the console
        eq(java.util.Arrays.toString(JoinState.lights(1)), "[true, false, false, false]", "player 1");
        eq(java.util.Arrays.toString(JoinState.lights(4)), "[true, true, true, true]", "player 4");
        eq(java.util.Arrays.toString(JoinState.lights(8)), "[false, true, true, false]", "player 8");

        // Kinds
        eq(PadKind.of(0x045e, 0x0b13, "Xbox Wireless Controller", true), PadKind.XBOX_SERIES, "Xbox Series");
        eq(PadKind.of(0x045e, 0x028e, "Generic X-Box pad", true), PadKind.XBOX_360, "X-input pads");
        eq(PadKind.of(0x045e, 0x02fd, "Xbox Wireless Controller", true), PadKind.XBOX_ONE, "Xbox One");
        eq(PadKind.of(0x054c, 0x0ce6, "DualSense Wireless Controller", true), PadKind.PS5, "DualSense");
        eq(PadKind.of(0x054c, 0x09cc, "Wireless Controller", true), PadKind.PS4, "DualShock 4");
        eq(PadKind.of(0x057e, 0x2009, "Pro Controller", true), PadKind.SWITCH_PRO, "Pro Controller");
        eq(PadKind.of(0x057e, 0x2006, "Joy-Con (L)", true), PadKind.JOYCON, "Joy-Con");
        eq(PadKind.of(0x2dc8, 0x6006, "8BitDo Pro 2", true), PadKind.SWITCH_PRO, "8BitDo");
        eq(PadKind.of(0x28de, 0x1205, "Steam Deck", true), PadKind.STEAM_DECK, "Steam Deck");
        eq(PadKind.of(0x1234, 0x5678, "Xbox Controller clone", true), PadKind.XBOX_ONE, "by name");
        eq(PadKind.of(0x1234, 0x5678, "GameSir G8", true), PadKind.GENERIC, "unknown");
        eq(PadKind.of(0x045e, 0x028e, "Xbox Wireless Controller", false), PadKind.HANDHELD, "built in");
        eq(PadKind.of(0x2020, 0x0111, "Odin Controller", true), PadKind.HANDHELD, "the AYN Thor's own controls say they are external");
        // AYN's key mapping service sends every controller on as 2020:0111 with its name (seen on the Thor, 2026-12-05)
        eq(PadKind.of(0x2020, 0x0111, "Xbox Wireless Controller", true), PadKind.XBOX_ONE, "an Xbox controller sent on by AYN's service");
        eq(PadKind.of(0x2020, 0x0111, "DualSense Wireless Controller", true), PadKind.PS5, "a DualSense sent on");
        eq(PadKind.of(0x2020, 0x0111, "Nintendo Switch Pro Controller", true), PadKind.SWITCH_PRO, "a Pro Controller sent on");
        eq(PadKind.of(0x2020, 0x0111, "Wireless Controller", true), PadKind.GENERIC, "a controller with a plain name sent on: a controller, not the handheld");
        eq(PadKind.aynOwn("Odin Controller") && !PadKind.aynOwn("Xbox Wireless Controller") && !PadKind.aynOwn(null), true, "AYN's own by name");
        System.out.println("ok");
    }
}
