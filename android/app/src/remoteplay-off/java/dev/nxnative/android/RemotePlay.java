package dev.nxnative.android;

import android.app.Activity;
import android.content.Context;
import android.content.Intent;

/**
 * PEANUTS: Remote Play in a build without the Moonlight host library (the default; src/remoteplay/java has the real one, compiled with -PremotePlayAar,
 * android/README.md). Nothing is shown and nothing runs: the game menu has no Remote Play switch and the APK has no screen capture or microphone permission
 */
final class RemotePlay {
    static boolean available() { return false; }
    static boolean on() { return false; }
    static void set(Activity a, boolean on) {}
    static boolean onActivityResult(Activity a, int request, int result, Intent data) { return false; }
    static void stop(Context c) {}
    static boolean hotspotOn() { return false; }
    static void hotspot(Activity a, boolean on) {}
    static boolean onPermissionResult(Activity a, int request, int[] results) { return false; }
}
