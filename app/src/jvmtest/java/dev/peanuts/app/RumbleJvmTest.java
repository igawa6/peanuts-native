package dev.peanuts.app;

import android.content.Context;
import android.os.Vibrator;
import android.view.InputDevice;

import java.lang.reflect.Field;
import java.lang.reflect.Method;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;
import java.util.concurrent.Executors;

/**
 * Rumble on the JVM over stand-ins of Android and the host (tests/test_rumble_controller_only.py): whose motor a player's rumble moves, with "Rumble on the
 * controller only" off ("default") and on ("only"). Prints "ok" or throws
 */
public final class RumbleJvmTest {
    private static final int PAD = 10, NO_MOTOR = 11, BUILT_IN = 12, FRIEND = 13, FRIEND_NO_MOTOR = 14, AYN_OWN = 15, AYN_SENT = 16, USB = 1000;
    private static final List<String> moved = new ArrayList<>();   // the motors that ran since the last hit()

    private static void eq(Object got, Object want, String what) { if (!want.equals(got)) throw new AssertionError(what + ": " + got + ", not " + want); }

    private static Vibrator vibrator(String name) { return new Vibrator(name, moved); }

    private static final class Usb implements Rumble.Motor {
        @Override public void vibrate(int amp) { moved.add("usb"); }
        @Override public void cancel() { }
    }

    private final Rumble r;
    private final Method tick;
    private final List<Integer> pads = new ArrayList<>();
    private final Usb usb = new Usb();

    /** A game's start (GameActivity): the motors of controllers read over USB, then the listener */
    private RumbleJvmTest(boolean phoneRumbles) throws ReflectiveOperationException {
        Native.reset();
        r = new Rumble(new Context(phoneRumbles ? vibrator("phone") : null));
        Field f = Rumble.class.getDeclaredField("ticker");   // the test ticks itself: this one never runs
        f.setAccessible(true); f.set(r, Executors.newSingleThreadScheduledExecutor());
        tick = Rumble.class.getDeclaredMethod("tick"); tick.setAccessible(true);
        r.own(id -> id == USB ? usb : null);
        eq(r.start(), true, "started");
    }

    private void on(int device, int player) { Native.PLAYER.put(device, player); pads.add(device); r.route(device); }
    private void off(int device) { Native.PLAYER.remove(device); pads.remove((Integer) device); r.reroute(pads); }

    /** The game rumbles for a player: the motors that run, "" for none */
    private String hit(int player) throws ReflectiveOperationException {
        moved.clear();
        r.onRumble(player, 1f, 0f); tick.invoke(r);
        String s = String.join(",", moved);
        r.stopAll();
        return s;
    }

    private static void run(boolean only) throws ReflectiveOperationException {
        String alone = only ? "" : "phone";   // what runs for player 1 without a controller's motor
        Prefs.controllerOnly = only;
        RumbleJvmTest t = new RumbleJvmTest(true);
        eq(t.hit(0), alone, "no controller");
        eq(Native.routed, "0+", "player 1 has a motor to the host, whether or not the phone's may run");
        t.on(PAD, 0); eq(t.hit(0), "pad", "a controller's own motor");
        t.off(PAD); eq(t.hit(0), alone, "the controller gone");
        t.on(NO_MOTOR, 0); eq(t.hit(0), alone, "a controller without a motor");
        t.off(NO_MOTOR); eq(t.hit(0), alone, "it gone");
        t.on(BUILT_IN, 0); eq(t.hit(0), "phone", "the handheld's own controls: the device's motor is theirs");
        t.r.reroute(t.pads); eq(t.hit(0), "phone", "and after the game comes back to the screen");
        t.off(BUILT_IN);
        t.on(AYN_OWN, 0); eq(t.hit(0), "phone", "AYN's own controls, which say they are external"); t.off(AYN_OWN);
        t.on(AYN_SENT, 0); eq(t.hit(0), alone, "a controller AYN's mapping service sends on without its rumble"); t.off(AYN_SENT);
        t.on(USB, 0); eq(t.hit(0), "usb", "a controller read over USB");
        t.off(USB); eq(t.hit(0), alone, "it unplugged");
        t.on(PAD, 0); t.on(FRIEND, 1); t.on(FRIEND_NO_MOTOR, 2);
        eq(t.hit(0) + " " + t.hit(1) + " " + t.hit(2), "pad friend ", "more players: each its own controller, never the phone");
        Native.PLAYER.put(PAD, 1); Native.PLAYER.put(FRIEND_NO_MOTOR, 0); Native.PLAYER.put(FRIEND, 2); t.r.reroute(t.pads);
        eq(t.hit(0) + " " + t.hit(1) + " " + t.hit(2), alone + " pad friend", "players traded");
        t.r.mute(true); eq(t.hit(1), "", "Rumble off in the in-game panel"); t.r.mute(false); eq(t.hit(1), "pad", "and on again");

        t = new RumbleJvmTest(false);
        eq(t.hit(0), "", "a phone without a vibrator"); eq(Native.routed, "0-", "and none to the host, as before");
        t.on(BUILT_IN, 0); eq(t.hit(0), "", "nor for a handheld's controls");
        t.on(FRIEND, 0); eq(t.hit(0), "friend", "a controller's own motor there");
    }

    /** What the log and the host get with the setting off, line by line: as before there was a setting */
    private static void unchanged() throws ReflectiveOperationException {
        Prefs.controllerOnly = false;
        RumbleJvmTest t = new RumbleJvmTest(true);
        t.on(PAD, 0); t.off(PAD); t.on(NO_MOTOR, 0); t.off(NO_MOTOR); t.on(BUILT_IN, 0); t.off(BUILT_IN); t.on(USB, 0); t.on(FRIEND_NO_MOTOR, 1);
        eq(String.join("\n", Native.SAID), String.join("\n", "route 0 true", "rumble: the phone's vibrator", "route 0 true", "rumble: player 1 (Pad) on the controller's vibrator",
                "route 0 true", "route 0 true", "rumble: player 1 on the USB controller's motors", "route 1 false", "rumble: player 2 (Friend 2) on no vibrator"), "the setting off");
    }

    /** The setting changed on the Controllers page, over a running game: at the return the game makes every route again (GameActivity.onResume) */
    private static void changed() throws ReflectiveOperationException {
        Prefs.controllerOnly = false;
        RumbleJvmTest t = new RumbleJvmTest(true);
        eq(t.hit(0), "phone", "off");
        Prefs.controllerOnly = true; t.r.reroute(t.pads); eq(t.hit(0), "", "turned on: the phone stays still");
        eq(Native.routed, "0+", "the game keeps its vibration device");
        t.on(PAD, 0); eq(t.hit(0), "pad", "a controller that comes later rumbles");
        Prefs.controllerOnly = false; t.off(PAD); eq(t.hit(0), "phone", "turned off again");
    }

    public static void main(String[] a) throws ReflectiveOperationException {
        InputDevice.add(PAD, "Pad", 0x045e, true, vibrator("pad"));
        InputDevice.add(NO_MOTOR, "Clip-on", 0x1234, true, null);
        InputDevice.add(BUILT_IN, "Built in", 0x1234, false, null);
        InputDevice.add(FRIEND, "Friend", 0x054c, true, vibrator("friend"));
        InputDevice.add(FRIEND_NO_MOTOR, "Friend 2", 0x1234, true, null);
        InputDevice.add(AYN_OWN, "Odin Controller", 0x2020, true, null);
        InputDevice.add(AYN_SENT, "Xbox Wireless Controller", 0x2020, true, null);
        if (Arrays.asList(a).contains("default")) { run(false); unchanged(); }
        if (Arrays.asList(a).contains("only")) { run(true); changed(); }
        System.out.println("ok");
    }
}
