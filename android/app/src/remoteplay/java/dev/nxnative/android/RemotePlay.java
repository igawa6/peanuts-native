package dev.nxnative.android;

import android.Manifest;
import android.app.Activity;
import android.content.Context;
import android.content.Intent;
import android.content.pm.PackageManager;
import android.hardware.display.DisplayManager;
import android.hardware.display.VirtualDisplay;
import android.media.AudioAttributes;
import android.media.AudioFormat;
import android.media.AudioPlaybackCaptureConfiguration;
import android.media.AudioRecord;
import android.media.projection.MediaProjection;
import android.media.projection.MediaProjectionManager;
import android.os.Build;
import android.os.Handler;
import android.os.Looper;
import android.util.Log;
import android.view.Surface;
import android.widget.Toast;

import io.github.rasulnurmamedow.moonlighthost.GamepadState;
import io.github.rasulnurmamedow.moonlighthost.InputListener;
import io.github.rasulnurmamedow.moonlighthost.MoonlightHost;
import io.github.rasulnurmamedow.moonlighthost.SurfaceListener;

/**
 * PEANUTS: Remote Play (Moonlight), experimental, in a build given the Moonlight host library only (-PremotePlayAar, android/README.md). Off unless the player turns it on in the game menu, for this run of the game only. Then this device is a GameStream host on
 * the local network: a Moonlight client (Android, iOS, Switch homebrew) pairs with a PIN, sees the same picture as the Retroid's screen, hears the game, and
 * plays with its own controller as the next free player (RemotePads). The Retroid's own screen, sound and controller stay as they are.
 *
 * Picture: Android's screen capture (MediaProjection) mirrors the display into the host library's encoder surface. The game is drawn once, as always; the
 * compositor scales the screen to the stream's size, and the present thread never waits for the encoder (a slow client drops frames, the game does not).
 * Sound: the game's own output (AAudio, USAGE_GAME) through audio playback capture, which copies the mix without taking it from the speaker; it needs the
 * record-audio permission, asked once when Remote Play starts (without it the stream is silent).
 * LAN only: the host answers on the GameStream ports of this network; nothing is forwarded or sent anywhere else.
 */
final class RemotePlay {
    static final String TAG = "PeanutsRemote";
    private static final int REQ_CAPTURE = 0x5250, REQ_AUDIO = 0x5251;
    private static final int RATE = 48000, CHUNK = RATE / 100 * 4;   // 10 ms of 16-bit stereo

    private static RemotePlay current;
    private static Activity asking;   // waiting for the capture consent / the service

    /** This build has Remote Play (the stub in src/remoteplay-off says no) */
    static boolean available() { return true; }

    static boolean on() { return current != null || asking != null; }

    /** The game menu's "Play Together Tether" switch: this device's own hotspot for the client (RemoteHotspot) */
    static boolean hotspotOn() { return RemoteHotspot.on(); }
    static void hotspot(Activity a, boolean on) { RemoteHotspot.set(a, on); }

    /** GameActivity.onRequestPermissionsResult */
    static boolean onPermissionResult(Activity a, int request, int[] results) { return RemoteHotspot.onPermissionResult(a, request, results); }

    /** The game menu's switch */
    static void set(Activity a, boolean on) {
        if (on == on()) return;
        if (!on) { stop(a); return; }
        asking = a;
        try {
            a.startActivityForResult(a.getSystemService(MediaProjectionManager.class).createScreenCaptureIntent(), REQ_CAPTURE);
        } catch (RuntimeException e) {
            asking = null;
            say(a, "Play Together could not start: " + e.getMessage());
        }
    }

    /** GameActivity.onActivityResult: the player's answer to the screen capture prompt */
    static boolean onActivityResult(Activity a, int request, int result, Intent data) {
        if (request != REQ_CAPTURE) return false;
        if (result != Activity.RESULT_OK || data == null) {
            asking = null;
            say(a, "Play Together needs the screen capture");
            return true;
        }
        try {
            RemotePlayService.start(a, result, data);   // projectionReady once it is in the foreground
        } catch (RuntimeException e) {
            asking = null;
            say(a, "Play Together could not start: " + e.getMessage());
        }
        return true;
    }

    /** RemotePlayService, on the main thread, once it may hold the capture */
    static void projectionReady(Context service, MediaProjection projection) {
        Activity a = asking;
        asking = null;
        if (projection == null || a == null || a.isFinishing() || a.isDestroyed()) {
            if (projection != null) projection.stop();
            RemotePlayService.stop(service);
            return;
        }
        RemotePlay rp = new RemotePlay(a, projection);
        try {
            rp.start();
            current = rp;
        } catch (Exception e) {
            Log.e(TAG, "host start failed", e);
            rp.release();
            RemotePlayService.stop(service);
            say(a, "Play Together could not start: " + e.getMessage());
            return;
        }
        if (a.checkSelfPermission(Manifest.permission.RECORD_AUDIO) != PackageManager.PERMISSION_GRANTED) {
            a.requestPermissions(new String[]{Manifest.permission.RECORD_AUDIO}, REQ_AUDIO);   // for the game's sound on the stream
        }
    }

    /** Off: the switch, or the game's screen going away (GameActivity.onDestroy) */
    static void stop(Context c) {
        asking = null;
        RemoteHotspot.stop();
        RemotePlay rp = current;
        current = null;
        if (rp != null) rp.release();
        RemotePlayService.stop(c);
    }

    private static void say(Context c, String s) {
        Log.i(TAG, s);
        Toast.makeText(c, s, Toast.LENGTH_LONG).show();
    }

    private final Activity activity;
    private final MediaProjection projection;
    private final Handler ui = new Handler(Looper.getMainLooper());
    private final RemotePads pads = new RemotePads();
    private MoonlightHost host;
    private VirtualDisplay mirror;   // under this
    private volatile Thread sound;

    private RemotePlay(Activity activity, MediaProjection projection) {
        this.activity = activity;
        this.projection = projection;
    }

    private void start() throws Exception {
        projection.registerCallback(new MediaProjection.Callback() {   // the capture ended outside Peanuts (the status bar's stop): Remote Play ends with it
            @Override public void onStop() { ui.post(() -> { if (current == RemotePlay.this) stop(activity); }); }
        }, ui);
        String title = activity.getIntent().getStringExtra("name");
        host = new MoonlightHost.Builder(activity)
                .setHostName("Peanuts " + Build.MODEL)
                .setAppTitle(title != null ? title : "Peanuts")
                .setSurfaceListener(new SurfaceListener() {
                    @Override public void onSurfaceCreated(Surface surface, int width, int height) { mirrorTo(surface, width, height); }
                    @Override public void onSurfaceDestroyed(Surface surface) { mirrorTo(null, 0, 0); }
                })
                .setInputListener(new InputListener() {
                    @Override public void onKey(int windowsVk, boolean down, int modifiers) {}
                    @Override public void onMouseMove(int dx, int dy) {}
                    @Override public void onMouseButton(int button, boolean down) {}
                    @Override public void onGamepad(GamepadState pad) { pads.state(pad); }
                    @Override public void onGamepadRemoved(int index) { pads.remove(index); }
                })
                .setStreamListener(new MoonlightHost.StreamListener() {
                    @Override public void onStreamStarted(String client, int width, int height, int fps) {
                        Log.i(TAG, "streaming to " + client + " at " + width + "x" + height + ", " + fps + " fps");
                        startSound();
                    }
                    @Override public void onStreamEnded() {
                        Log.i(TAG, "stream ended");
                        stopSound();
                        pads.removeAll();
                    }
                })
                .build();
        host.start();
        say(activity, "Play Together on: open Moonlight on this network (" + host.getLocalAddress() + ")");
    }

    /** The encoder's surface came (a client is watching) or goes (null): the screen mirror follows it. The library releases the old surface when this returns */
    private synchronized void mirrorTo(Surface surface, int width, int height) {
        if (surface == null) {
            if (mirror != null) mirror.setSurface(null);
            return;
        }
        int dpi = activity.getResources().getDisplayMetrics().densityDpi;
        if (mirror == null) {
            // One virtual display for the whole capture (Android 14 allows one per consent); a new client resizes it and gives it its surface
            mirror = projection.createVirtualDisplay("Peanuts Remote Play", width, height, dpi, DisplayManager.VIRTUAL_DISPLAY_FLAG_AUTO_MIRROR, surface, null, null);
        } else {
            mirror.resize(width, height, dpi);
            mirror.setSurface(surface);
        }
        Log.i(TAG, "mirroring the screen at " + width + "x" + height);
    }

    private void startSound() {
        if (sound != null || activity.checkSelfPermission(Manifest.permission.RECORD_AUDIO) != PackageManager.PERMISSION_GRANTED) {
            if (sound == null) Log.i(TAG, "no record-audio permission: the stream has no sound");
            return;
        }
        AudioRecord rec;
        try {
            AudioPlaybackCaptureConfiguration cfg = new AudioPlaybackCaptureConfiguration.Builder(projection)
                    .addMatchingUsage(AudioAttributes.USAGE_GAME).addMatchingUsage(AudioAttributes.USAGE_MEDIA).build();
            rec = new AudioRecord.Builder()
                    .setAudioFormat(new AudioFormat.Builder().setEncoding(AudioFormat.ENCODING_PCM_16BIT).setSampleRate(RATE)
                            .setChannelMask(AudioFormat.CHANNEL_IN_STEREO).build())
                    .setBufferSizeInBytes(CHUNK * 8)
                    .setAudioPlaybackCaptureConfig(cfg)
                    .build();
        } catch (SecurityException | UnsupportedOperationException | IllegalArgumentException e) {
            Log.w(TAG, "sound capture unavailable: " + e);
            return;
        }
        Thread t = new Thread(() -> {
            byte[] buf = new byte[CHUNK];
            try {
                rec.startRecording();
                while (sound == Thread.currentThread()) {
                    int n = rec.read(buf, 0, buf.length);
                    if (n > 0) { MoonlightHost h = host; if (h != null) h.pushAudio(buf, n); }
                    else if (n < 0) { Log.w(TAG, "sound capture read: " + n); break; }
                }
            } catch (RuntimeException e) {
                Log.w(TAG, "sound capture stopped: " + e);
            } finally {
                rec.release();
            }
        }, "Peanuts-remote-sound");
        sound = t;
        t.start();
    }

    private void stopSound() {
        Thread t = sound;
        sound = null;
        if (t != null) t.interrupt();
    }

    private void release() {
        stopSound();
        pads.removeAll();
        if (host != null) { try { host.stop(); } catch (RuntimeException e) { Log.w(TAG, "host stop: " + e); } host = null; }
        synchronized (this) { if (mirror != null) { mirror.release(); mirror = null; } }
        projection.stop();
        Log.i(TAG, "Remote Play off");
    }
}
