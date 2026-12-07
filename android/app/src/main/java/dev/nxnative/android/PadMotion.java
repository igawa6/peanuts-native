package dev.nxnative.android;

import android.hardware.Sensor;
import android.hardware.SensorEvent;
import android.hardware.SensorEventListener;
import android.hardware.SensorManager;
import android.os.Handler;
import android.os.HandlerThread;
import android.view.InputDevice;

import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Map;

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
    private volatile HandlerThread thread;
    private volatile Handler handler;   // read by the sensor thread too
    private boolean on;

    /** One pad: its sensors, and the last accelerometer sample (the gyroscope sample is sent with it) */
    private final class Pad implements SensorEventListener {
        final int id, sensorId; final String name; final SensorManager sm; final Sensor acc, gyro;
        final float s;   // PEANUTS: -1 turns X and Y half a turn about Z (halfTurn), else 1
        private final float[] a = new float[3]; private boolean haveA, dead;   // handler thread
        private volatile boolean registered;
        Pad(int id, int sensorId, String name, SensorManager sm, Sensor acc, Sensor gyro, boolean halfTurn) { this.id = id; this.sensorId = sensorId; this.name = name; this.sm = sm; this.acc = acc; this.gyro = gyro; this.s = halfTurn ? -1f : 1f; }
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
        InputDevice source = motionDevice(d);
        SensorManager sm = source.getSensorManager();
        Sensor acc = sm == null ? null : sm.getDefaultSensor(Sensor.TYPE_ACCELEROMETER), gyro = sm == null ? null : sm.getDefaultSensor(Sensor.TYPE_GYROSCOPE);
        if (acc == null || gyro == null) {
            List<Sensor> all = sm == null ? null : sm.getSensorList(Sensor.TYPE_ALL);
            Native.note("padmotion: " + d.getName() + " has no " + (gyro == null ? "gyroscope" : "accelerometer") + " through Android (sensors: " + (all == null || all.isEmpty() ? "none" : all.size()) + ")");
            pads.put(deviceId, null);   // asked once
            return;
        }
        boolean turn = halfTurn(source.getVendorId());   // PEANUTS
        Pad p = new Pad(deviceId, source.getId(), d.getName(), sm, acc, gyro, turn);
        pads.put(deviceId, p);
        Native.note("padmotion: " + p.name + ": gyroscope " + gyro.getName() + ", accelerometer " + acc.getName()
                + (turn ? "; Nintendo controller: X and Y turned half a turn about Z (hid-nintendo's frame)" : ""));   // PEANUTS
        if (source.getId() != deviceId) Native.note("padmotion: " + p.name + ": button device " + deviceId + " uses motion device " + source.getId());
        if (on) register(p);
    }

    private static boolean hasMotion(InputDevice d) {
        SensorManager sm = d.getSensorManager();
        return sm != null && sm.getDefaultSensor(Sensor.TYPE_ACCELEROMETER) != null
                && sm.getDefaultSensor(Sensor.TYPE_GYROSCOPE) != null;
    }
    private static boolean buttons(InputDevice d) {
        int sources = d.getSources();
        return (sources & InputDevice.SOURCE_GAMEPAD) == InputDevice.SOURCE_GAMEPAD
                || (sources & InputDevice.SOURCE_JOYSTICK) == InputDevice.SOURCE_JOYSTICK;
    }
    /** Some handhelds expose a gamepad proxy without sensors and leave its physical IMU as a separate InputDevice. */
    private static InputDevice motionDevice(InputDevice d) {
        if (hasMotion(d)) return d;   // ordinary controllers keep their own sensors
        List<PadMotionDevices.Device> devices = new ArrayList<>();
        for (int id : InputDevice.getDeviceIds()) {
            InputDevice candidate = InputDevice.getDevice(id);
            if (candidate == null) continue;
            boolean keys = buttons(candidate);
            boolean sensorOnly = (candidate.getSources() & InputDevice.SOURCE_SENSOR) == InputDevice.SOURCE_SENSOR && !keys;
            devices.add(new PadMotionDevices.Device(id, candidate.getName(), keys, sensorOnly && hasMotion(candidate)));
        }
        int id = PadMotionDevices.sibling(d.getId(), d.getName(), devices);
        InputDevice source = id < 0 ? null : InputDevice.getDevice(id);
        return source == null ? d : source;
    }
    /** A sensor-only sibling can arrive after its gamepad, disappear first, or return with a new ID. */
    void devicesChanged() {
        for (int id : new ArrayList<>(pads.keySet())) {
            InputDevice d = InputDevice.getDevice(id);
            if (d == null) { detach(id); continue; }
            Pad p = pads.get(id);
            InputDevice source = motionDevice(d);
            if (!hasMotion(source)) {
                if (p != null) { detach(id); pads.put(id, null); }
            } else if (p == null || p.sensorId != source.getId()) {
                detach(id); attach(id);
            }
        }
    }

    /** A gamepad is gone (GameActivity.onInputDeviceRemoved) */
    void detach(int deviceId) {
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
        pause(); pads.clear();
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
