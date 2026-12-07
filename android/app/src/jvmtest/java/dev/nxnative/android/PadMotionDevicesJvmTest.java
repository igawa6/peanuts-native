package dev.nxnative.android;
import java.util.Arrays;
import java.util.Collections;
public final class PadMotionDevicesJvmTest {
    private static void check(boolean ok, String message) { if (!ok) throw new AssertionError(message); }
    private static PadMotionDevices.Device d(int id, String name, boolean buttons, boolean motion) {
        return new PadMotionDevices.Device(id, name, buttons, motion);
    }
    public static void main(String[] args) {
        String name = "Split controller";
        PadMotionDevices.Device buttons = d(14, name, true, false), imu = d(13, name, false, true);
        check(PadMotionDevices.sibling(14, name, Arrays.asList(buttons, imu)) == 13, "separate motion source, original player ID retained by caller");
        check(PadMotionDevices.sibling(14, name, Arrays.asList(imu, buttons)) == 13, "independent of enumeration order");
        check(PadMotionDevices.sibling(14, name, Collections.singletonList(buttons)) == -1, "sensor absent or not yet connected");
        check(PadMotionDevices.sibling(14, name, Arrays.asList(buttons, d(19, name, false, true))) == 19, "reconnected sensor has a new ID");
        check(PadMotionDevices.sibling(14, name, Arrays.asList(buttons, d(13, name, false, false))) == -1, "both motion sensors required");
        check(PadMotionDevices.sibling(14, name, Arrays.asList(buttons, d(13, "Other controller", false, true))) == -1, "no cross-controller name match");
        check(PadMotionDevices.sibling(14, name, Arrays.asList(buttons, imu, d(20, name, false, true))) == -1, "ambiguous sensor devices are refused");
        check(PadMotionDevices.sibling(14, name, Arrays.asList(buttons, imu, d(20, name, true, false))) == -1, "two same-name button devices are refused");
        check(PadMotionDevices.sibling(14, name, Arrays.asList(buttons, d(20, name, true, true))) == -1, "another full controller is not a sensor-only sibling");
        check(PadMotionDevices.sibling(99, name, Arrays.asList(buttons, imu)) == -1, "button device must still exist");
        check(PadMotionDevices.sibling(14, "", Arrays.asList(buttons, imu)) == -1, "empty name is unsafe");
        check(PadMotionDevices.sibling(14, null, Arrays.asList(buttons, imu)) == -1, "null name is unsafe");
        check(PadMotionAxes.frame(0x057e, true) == 2, "raw sensor frame selected from protocol and topology");
        check(PadMotionAxes.frame(0x057e, false) == 1, "existing integrated sensor rotation retained");
        check(PadMotionAxes.frame(0x1234, true) == 0, "other protocols unchanged");
        check(PadMotionAxes.x(2, 0, -1) == 1 && PadMotionAxes.y(2, 0, -1) == 0, "physical pitch maps to X");
        check(PadMotionAxes.x(2, 1, 0) == 0 && PadMotionAxes.y(2, 1, 0) == 1, "roll maps to Y with consistent handedness");
        check(PadMotionAxes.x(1, 2, 3) == -2 && PadMotionAxes.y(1, 2, 3) == -3, "legacy half turn");
        for (int frame = 0; frame <= 2; frame++) {
            float x = PadMotionAxes.x(frame, 3, 4), y = PadMotionAxes.y(frame, 3, 4);
            check(x*x + y*y == 25, "rotation preserves vector length");
            float determinant = PadMotionAxes.x(frame, 1, 0)*PadMotionAxes.y(frame, 0, 1)
                    - PadMotionAxes.x(frame, 0, 1)*PadMotionAxes.y(frame, 1, 0);
            check(determinant == 1, "proper rotation preserves handedness and unchanged Z");
        }
        System.out.println("ok");
    }
}
