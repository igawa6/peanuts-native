package dev.nxnative.android;

import android.hardware.Sensor;
import android.hardware.SensorEvent;
import android.hardware.SensorEventListener;
import android.hardware.SensorManager;
import android.os.Handler;
import android.os.HandlerThread;
import android.os.Looper;
import android.view.InputDevice;

import java.util.HashMap;
import java.util.HashSet;
import java.util.List;
import java.util.Map;
import java.util.Set;

/**
 * A gamepad's own motion sensors (a DualSense's gyroscope and accelerometer) as the player's six-axis sensor: InputDevice.getSensorManager() of the pad (Android 12+; the
 * launcher's minSdk is 33), the samples to Native.padMotion (host: nxhost_input_motion, which takes the gyro's rest offset off and hands them to the six-axis sensor). Nothing
 * of the phone's own sensors is touched (the host's motion thread does that). A pad that gives no gyroscope (the kernel driver of its Bluetooth link does not expose it, or the
 * pad has none) is logged once and left alone: the phone's sensors stay player 1's until controller motion arrives. Sensors run only while the screen is resumed and the game
 * is not paused, as the phone's do (GameActivity). Registered at 200 Hz, the most Android gives an app without the high-sampling-rate permission.
 */
final class PadMotion {
    private static final int PERIOD_US = 5000;
    // PEANUTS begin: Nintendo's controllers (USB vendor 0x057e: Pro Controller, Joy-Con) through the kernel's hid-nintendo report the controller's own IMU frame (X toward
    // the triggers, Y to the left, Z up out of the buttons; the driver turns the right Joy-Con to match), which is the six-axis sensor's frame turned half a turn about Z:
    // yaw was right, pitch and roll came inverted (issue #117). X and Y of both sensors are negated, a rotation, so the accelerometer's gravity stays consistent with the gyro
    static final int NINTENDO_VENDOR = 0x057e;
    static boolean halfTurn(int vendorId) { return vendorId == NINTENDO_VENDOR; }
    // PEANUTS end
    private final Map<Integer, Pad> pads = new HashMap<>();   // main thread only
    private final Set<Integer> pending = new HashSet<>();   // pads whose sensors were not there yet (a sibling may appear later)
    private final Map<Integer, Integer> pendingTries = new HashMap<>();   // timer retries left per pending pad
    private boolean retryScheduled;
    private volatile HandlerThread thread;
    private volatile Handler handler;   // read by the sensor thread too
    private boolean on;

    /** One pad: its sensors, and the last accelerometer sample (the gyroscope sample is sent with it) */
    private final class Pad implements SensorEventListener {
        final int id; final String name; final SensorManager sm; final Sensor acc, gyro;
        final float s;   // PEANUTS: -1 turns X and Y half a turn about Z (halfTurn), else 1
        private final float[] a = new float[3]; private boolean haveA, dead;   // handler thread
        private volatile boolean registered;
        Pad(int id, String name, SensorManager sm, Sensor acc, Sensor gyro, boolean halfTurn) { this.id = id; this.name = name; this.sm = sm; this.acc = acc; this.gyro = gyro; this.s = halfTurn ? -1f : 1f; }
        @Override public void onSensorChanged(SensorEvent e) {
            if (dead) return;
            if (e.sensor.getType() == Sensor.TYPE_ACCELEROMETER) { a[0] = s * e.values[0]; a[1] = s * e.values[1]; a[2] = e.values[2]; haveA = true; }   // PEANUTS: s
            else if (e.sensor.getType() == Sensor.TYPE_GYROSCOPE && haveA && !Native.padMotion(id, a[0], a[1], a[2], s * e.values[0], s * e.values[1], e.values[2])) {   // PEANUTS: s
                dead = true;   // the host takes no controller motion: stop asking
                if (handler != null) handler.post(() -> unregister(this));
            }
        }
        @Override public void onAccuracyChanged(Sensor s, int accuracy) {}
    }

    /** A gamepad with a player (GameActivity.padConnected) */
    void attach(int deviceId) {
        if (pads.containsKey(deviceId)) return;
        InputDevice d = InputDevice.getDevice(deviceId);
        if (d == null) return;
        SensorManager sm = d.getSensorManager();
        Sensor acc = sm == null ? null : sm.getDefaultSensor(Sensor.TYPE_ACCELEROMETER), gyro = sm == null ? null : sm.getDefaultSensor(Sensor.TYPE_GYROSCOPE);
        InputDevice sensorDevice = d;
        if (acc == null || gyro == null) {
            // A mapping service (AYN Thor: com.odin.mapping) may replace the pad with a sensorless
            // uinput copy: the real sensors live on a sibling InputDevice, "<name> Motion Sensors",
            // whose UniqueId (the controller MAC) the pad's Touchpad device shares (issue #1516).
            InputDevice sibling = findSensorSibling(d);
            if (sibling != null) {
                SensorManager ssm = sibling.getSensorManager();
                Sensor sacc = ssm == null ? null : ssm.getDefaultSensor(Sensor.TYPE_ACCELEROMETER), sgyro = ssm == null ? null : ssm.getDefaultSensor(Sensor.TYPE_GYROSCOPE);
                if (sacc != null && sgyro != null) {
                    Native.note("padmotion: " + d.getName() + " has no " + (gyro == null ? "gyroscope" : "accelerometer") + " on its own device, using sibling \"" + sibling.getName() + "\"");
                    sensorDevice = sibling; sm = ssm; acc = sacc; gyro = sgyro;
                }
            } else {
                Native.note("padmotion: " + d.getName() + ": no sensor sibling among " + InputDevice.getDeviceIds().length + " devices");
            }
        }
        if (acc == null || gyro == null) {
            List<Sensor> all = sm == null ? null : sm.getSensorList(Sensor.TYPE_ALL);
            Native.note("padmotion: " + d.getName() + " has no " + (gyro == null ? "gyroscope" : "accelerometer") + " through Android (sensors: " + (all == null || all.isEmpty() ? "none" : all.size()) + ") — retrying when a device appears");
            pads.put(deviceId, null);   // asked once, until a sibling shows up (deviceAdded / retry timer)
            pending.add(deviceId);
            pendingTries.putIfAbsent(deviceId, MAX_TIMER_TRIES);
            scheduleRetry();
            return;
        }
        boolean turn = halfTurn(sensorDevice.getVendorId());   // PEANUTS
        Pad p = new Pad(deviceId, d.getName(), sm, acc, gyro, turn);
        pending.remove(deviceId); pendingTries.remove(deviceId);
        pads.put(deviceId, p);
        Native.note("padmotion: " + p.name + ": gyroscope " + gyro.getName() + ", accelerometer " + acc.getName()
                + (turn ? "; Nintendo controller: X and Y turned half a turn about Z (hid-nintendo's frame)" : ""));   // PEANUTS
        if (on) register(p);
    }

    private static final int MAX_TIMER_TRIES = 15;   // 2 s apart: the hub usually settles within 30 s; after that only a new device wakes a retry

    /** Device whose SensorManager has both a gyroscope and an accelerometer, or null.
     *  Ranked: a "<name> Motion Sensors" device, then one sharing vendor+product with a
     *  Touchpad device, then a Sony (0x054c) pad, then any device with sensors. The mapping
     *  service's copies are sensorless, and the real pad / Motion Sensors device flicker
     *  in and out of the hub, so the caller retries rather than trusting one scan. */
    private InputDevice findSensorSibling(InputDevice pad) {
        int[] ids = InputDevice.getDeviceIds();
        Set<Long> touchpadKeys = new HashSet<>();
        for (int id : ids) {
            InputDevice dev = InputDevice.getDevice(id);
            if (dev != null && dev.getName().toLowerCase().contains("touchpad") && dev.getVendorId() != 0) {
                touchpadKeys.add(((long) dev.getVendorId() << 32) | (dev.getProductId() & 0xffffffffL));
            }
        }
        for (int rank = 0; rank < 4; rank++) {
            for (int id : ids) {
                if (id == pad.getId()) continue;
                InputDevice dev = InputDevice.getDevice(id);
                if (dev == null) continue;
                switch (rank) {
                    case 0: if (!dev.getName().endsWith(" Motion Sensors")) continue; break;
                    case 1: if (!touchpadKeys.contains(((long) dev.getVendorId() << 32) | (dev.getProductId() & 0xffffffffL))) continue; break;
                    case 2: if (dev.getVendorId() != 0x054c) continue; break;
                    default: break;   // any device with sensors
                }
                SensorManager sm = dev.getSensorManager();
                if (sm != null && sm.getDefaultSensor(Sensor.TYPE_ACCELEROMETER) != null
                        && sm.getDefaultSensor(Sensor.TYPE_GYROSCOPE) != null) return dev;
            }
        }
        return null;
    }

    /** A new InputDevice appeared: a sensor sibling may have shown up after attach gave up */
    void deviceAdded(int id) {
        retryPending();
    }

    private void scheduleRetry() {
        if (retryScheduled || pending.isEmpty()) return;
        retryScheduled = true;
        new Handler(Looper.getMainLooper()).postDelayed(() -> {
            retryScheduled = false;
            for (Integer pid : new HashSet<>(pending)) {
                int left = pendingTries.getOrDefault(pid, 0) - 1;
                if (left <= 0) { pending.remove(pid); pendingTries.remove(pid); }
                else pendingTries.put(pid, left);
            }
            retryPending();
        }, 2000);
    }

    private void retryPending() {
        if (pending.isEmpty()) return;
        for (Integer pid : new HashSet<>(pending)) {
            if (pads.get(pid) != null) { pending.remove(pid); pendingTries.remove(pid); continue; }
            pads.remove(pid); pending.remove(pid);   // keep pendingTries: attach re-adds pending only if still missing
            attach(pid);
        }
        if (!pending.isEmpty()) scheduleRetry();
    }

    /** A gamepad is gone (GameActivity.onInputDeviceRemoved) */
    void detach(int deviceId) {
        pending.remove(deviceId); pendingTries.remove(deviceId);
        Pad p = pads.remove(deviceId);
        if (p != null) unregister(p);
    }

    /** The screen is resumed and the game runs: the sensors on */
    void resume() {
        if (on) return;
        on = true;
        for (Pad p : pads.values()) if (p != null) register(p);
    }

    /** The screen pauses or the game is paused: the sensors off */
    void pause() {
        if (!on) return;
        on = false;
        for (Pad p : pads.values()) if (p != null) unregister(p);
    }

    /** The screen goes */
    void release() {
        pause(); pads.clear(); pending.clear(); pendingTries.clear();
        if (thread != null) { thread.quitSafely(); thread = null; handler = null; }
    }

    private void register(Pad p) {
        if (p.registered) return;
        if (thread == null) { thread = new HandlerThread("pad motion"); thread.start(); handler = new Handler(thread.getLooper()); }
        boolean a = p.sm.registerListener(p, p.acc, PERIOD_US, 0, handler), g = p.sm.registerListener(p, p.gyro, PERIOD_US, 0, handler);
        p.registered = a || g;
        if (!a || !g) Native.note("padmotion: " + p.name + ": the sensors did not register (accelerometer " + a + ", gyroscope " + g + ")");
    }

    private void unregister(Pad p) {
        p.sm.unregisterListener(p);
        p.registered = false;
    }
}
