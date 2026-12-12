package dev.nxnative.android;

import android.Manifest;
import android.app.Activity;
import android.app.AlertDialog;
import android.content.pm.PackageManager;
import android.graphics.Bitmap;
import android.graphics.Color;
import android.net.ConnectivityManager;
import android.net.LinkAddress;
import android.net.LinkProperties;
import android.net.Network;
import android.net.wifi.SoftApConfiguration;
import android.net.wifi.WifiManager;
import android.os.Build;
import android.os.Handler;
import android.os.Looper;
import android.util.Log;
import android.util.TypedValue;
import android.view.Gravity;
import android.widget.ImageView;
import android.widget.LinearLayout;
import android.widget.TextView;
import android.widget.Toast;

import com.google.zxing.BarcodeFormat;
import com.google.zxing.EncodeHintType;
import com.google.zxing.WriterException;
import com.google.zxing.common.BitMatrix;
import com.google.zxing.qrcode.QRCodeWriter;

import java.net.Inet4Address;
import java.net.InetAddress;
import java.net.NetworkInterface;
import java.util.Collections;
import java.util.HashSet;
import java.util.Map;
import java.util.Set;

/**
 * PEANUTS: Remote Play's own Wi-Fi (experimental). The game menu's "Play Together Tether" switch starts a local-only hotspot (WifiManager.startLocalOnlyHotspot):
 * a network of this device's own, no internet shared, with a name and password Android picks, so a Moonlight client joins the host directly, anywhere, with no
 * router between them (one wireless hop for the stream instead of two). A dialog shows the network as a QR code (a phone camera joins it) and as text, and the
 * address to add in Moonlight if it does not find the host by itself. The host library listens on every interface and answers each client on the address it
 * came in on, so the stream needs nothing more. The hotspot lasts while the switch is on and this process holds it: off, Remote Play stopping or the game
 * closing ends it. Android 13+ asks for the nearby Wi-Fi devices permission first (Android 12, the location permission and location on).
 */
final class RemoteHotspot {
    private static final String TAG = RemotePlay.TAG;
    static final int REQ_PERMISSION = 0x5252;

    private static WifiManager.LocalOnlyHotspotReservation reservation;
    private static boolean starting;
    private static AlertDialog shown;

    static boolean on() { return reservation != null || starting; }

    /** The game menu's switch */
    static void set(Activity a, boolean on) {
        if (!on) { stop(); return; }
        if (on()) return;
        String perm = permission();
        if (a.checkSelfPermission(perm) != PackageManager.PERMISSION_GRANTED) {
            starting = true;   // the switch stays on while Android asks
            a.requestPermissions(new String[]{perm}, REQ_PERMISSION);
            return;
        }
        start(a);
    }

    /** GameActivity.onRequestPermissionsResult */
    static boolean onPermissionResult(Activity a, int request, int[] results) {
        if (request != REQ_PERMISSION) return false;
        starting = false;
        if (results.length > 0 && results[0] == PackageManager.PERMISSION_GRANTED) start(a);
        else say(a, "Play Together Tether needs the " + (Build.VERSION.SDK_INT >= 33 ? "nearby devices" : "location") + " permission");
        return true;
    }

    private static String permission() {
        return Build.VERSION.SDK_INT >= 33 ? Manifest.permission.NEARBY_WIFI_DEVICES : Manifest.permission.ACCESS_FINE_LOCATION;
    }

    private static void start(Activity a) {
        starting = true;
        Handler ui = new Handler(Looper.getMainLooper());
        try {
            a.getSystemService(WifiManager.class).startLocalOnlyHotspot(new WifiManager.LocalOnlyHotspotCallback() {
                @Override public void onStarted(WifiManager.LocalOnlyHotspotReservation r) {
                    starting = false;
                    if (a.isFinishing() || a.isDestroyed()) { r.close(); return; }
                    reservation = r;
                    Log.i(TAG, "play-together Wi-Fi on");
                    // the hotspot's interface gets its address a moment after the start
                    ui.postDelayed(() -> { if (reservation == r) show(a, r); }, 1500);
                }
                @Override public void onStopped() {
                    starting = false;
                    reservation = null;
                    dismiss();
                    Log.i(TAG, "play-together Wi-Fi stopped by the system");
                }
                @Override public void onFailed(int reason) {
                    starting = false;
                    Log.w(TAG, "play-together Wi-Fi failed: " + reason);
                    say(a, reason == ERROR_INCOMPATIBLE_MODE
                            ? "This device cannot make its own Wi-Fi now (is Android's hotspot on?). Android's hotspot works too: join it and open Moonlight"
                            : "Play Together Tether could not start (" + reason + ")");
                }
            }, ui);
        } catch (RuntimeException e) {   // SecurityException: location off on Android 12, or the permission went away
            starting = false;
            say(a, "Play Together Tether could not start: " + e.getMessage());
        }
    }

    static void stop() {
        starting = false;
        dismiss();
        WifiManager.LocalOnlyHotspotReservation r = reservation;
        reservation = null;
        if (r != null) { r.close(); Log.i(TAG, "play-together Wi-Fi off"); }
    }

    private static void dismiss() {
        if (shown != null) { try { shown.dismiss(); } catch (RuntimeException ignored) {} shown = null; }
    }

    private static void show(Activity a, WifiManager.LocalOnlyHotspotReservation r) {
        if (a.isFinishing() || a.isDestroyed()) return;
        SoftApConfiguration cfg = r.getSoftApConfiguration();
        String ssid = ssid(cfg), pass = cfg.getPassphrase();
        String address = hotspotAddress(a);
        float dp = a.getResources().getDisplayMetrics().density;

        LinearLayout box = new LinearLayout(a);
        box.setOrientation(LinearLayout.VERTICAL);
        box.setGravity(Gravity.CENTER_HORIZONTAL);
        int pad = (int) (16 * dp);
        box.setPadding(pad, pad, pad, 0);
        Bitmap qr = qr(wifiQr(ssid, pass, cfg.getSecurityType()), (int) (220 * dp));
        if (qr != null) {
            ImageView img = new ImageView(a);
            img.setImageBitmap(qr);
            box.addView(img);
        }
        TextView t = new TextView(a);
        t.setTextSize(TypedValue.COMPLEX_UNIT_SP, 15);
        t.setPadding(0, pad / 2, 0, 0);
        t.setText("Wi-Fi: " + ssid + "\nPassword: " + (pass != null ? pass : "(none)")
                + "\n\nScan the code with the other phone's camera (or join the Wi-Fi), then open Moonlight."
                + (address != null ? " If this device does not show up, add it with + and " + address + "." : ""));
        box.addView(t);
        dismiss();
        shown = new AlertDialog.Builder(a)
                .setTitle("Play Together Tether")
                .setView(box)
                .setPositiveButton("Done", null)
                .show();
        Log.i(TAG, "play-together Wi-Fi shown" + (address != null ? ", host " + address : ""));
    }

    @SuppressWarnings("deprecation")
    private static String ssid(SoftApConfiguration cfg) {
        if (Build.VERSION.SDK_INT >= 33 && cfg.getWifiSsid() != null) {
            String s = cfg.getWifiSsid().toString();   // quoted when it is UTF-8 text
            return s.length() >= 2 && s.startsWith("\"") && s.endsWith("\"") ? s.substring(1, s.length() - 1) : s;
        }
        return cfg.getSsid();
    }

    /** The Wi-Fi QR code phones read: WIFI:T:<type>;S:<ssid>;P:<password>;; with \ ; , : " escaped */
    static String wifiQr(String ssid, String pass, int security) {
        String type = pass == null || security == SoftApConfiguration.SECURITY_TYPE_OPEN ? "nopass"
                : security == SoftApConfiguration.SECURITY_TYPE_WPA3_SAE ? "SAE" : "WPA";
        StringBuilder s = new StringBuilder("WIFI:T:").append(type).append(";S:").append(escape(ssid)).append(';');
        if (pass != null && !"nopass".equals(type)) s.append("P:").append(escape(pass)).append(';');
        return s.append(';').toString();
    }

    private static String escape(String s) {
        StringBuilder b = new StringBuilder();
        for (char c : s.toCharArray()) { if ("\\;,:\"".indexOf(c) >= 0) b.append('\\'); b.append(c); }
        return b.toString();
    }

    private static Bitmap qr(String text, int size) {
        try {
            BitMatrix m = new QRCodeWriter().encode(text, BarcodeFormat.QR_CODE, size, size, Map.of(EncodeHintType.MARGIN, 2));
            int w = m.getWidth(), h = m.getHeight();
            int[] px = new int[w * h];
            for (int y = 0; y < h; y++) for (int x = 0; x < w; x++) px[y * w + x] = m.get(x, y) ? Color.BLACK : Color.WHITE;
            return Bitmap.createBitmap(px, w, h, Bitmap.Config.ARGB_8888);
        } catch (WriterException | IllegalArgumentException e) {
            Log.w(TAG, "QR code: " + e);
            return null;
        }
    }

    /** The hotspot's own IPv4 address: one on an interface no network of ConnectivityManager uses (the hotspot is not a network the device joins) */
    private static String hotspotAddress(Activity a) {
        Set<InetAddress> joined = new HashSet<>();
        ConnectivityManager cm = a.getSystemService(ConnectivityManager.class);
        for (Network n : cm.getAllNetworks()) {
            LinkProperties lp = cm.getLinkProperties(n);
            if (lp != null) for (LinkAddress la : lp.getLinkAddresses()) joined.add(la.getAddress());
        }
        try {
            for (NetworkInterface ni : Collections.list(NetworkInterface.getNetworkInterfaces())) {
                if (!ni.isUp() || ni.isLoopback()) continue;
                for (InetAddress ad : Collections.list(ni.getInetAddresses())) {
                    if (ad instanceof Inet4Address && !ad.isLoopbackAddress() && !joined.contains(ad)) return ad.getHostAddress();
                }
            }
        } catch (Exception e) {
            Log.w(TAG, "hotspot address: " + e);
        }
        return null;
    }

    private static void say(Activity a, String s) {
        Log.i(TAG, s);
        Toast.makeText(a, s, Toast.LENGTH_LONG).show();
    }
}
