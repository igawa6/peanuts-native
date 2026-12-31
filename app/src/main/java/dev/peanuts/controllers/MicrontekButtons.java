package dev.peanuts.controllers;

/** Translation for the 0079:0006 USB joystick's numbered buttons. */
public final class MicrontekButtons {
    private MicrontekButtons() {}

    public static int translate(int vendor, int product, boolean external, boolean joystick, int key) {
        if (vendor != 0x0079 || product != 0x0006 || !external || !joystick || key < 188 || key > 199) return key;
        // BUTTON_1..12 to X, B, A, Y, L1, R1, L2, R2, Select, Start, L3, R3.
        final int[] keys = {99, 97, 96, 100, 102, 103, 104, 105, 109, 108, 106, 107};
        return keys[key - 188];
    }
}
