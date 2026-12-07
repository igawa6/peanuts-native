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
        System.out.println("ok");
    }
}
