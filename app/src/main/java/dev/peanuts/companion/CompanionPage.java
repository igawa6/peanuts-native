package dev.peanuts.companion;

import android.content.Context;
import android.graphics.Bitmap;
import android.graphics.Color;
import android.graphics.Typeface;
import android.os.Build;
import android.os.Handler;
import android.os.Looper;
import android.os.VibrationAttributes;
import android.os.VibrationEffect;
import android.os.Vibrator;
import android.os.VibratorManager;
import android.provider.Settings;
import android.view.Gravity;
import android.view.HapticFeedbackConstants;
import android.view.MotionEvent;
import android.view.View;
import android.view.Window;
import android.view.WindowManager;
import android.widget.FrameLayout;
import android.widget.ImageView;
import android.widget.LinearLayout;
import android.widget.TextView;

import java.nio.ByteBuffer;
import java.nio.ByteOrder;
import java.util.Map;
import dev.peanuts.Bridge;
import dev.peanuts.PeanutsPrefs;

/**
 * The companion page: CompanionPresentation shows it on the second display, CompanionScreen on the built-in one when Swap screens moved the game to the other
 * (dev.peanuts.screens.Screens), CompanionDialog over the game, and CompanionBeside beside it on one screen (there in a SurfaceView of its own: see PageSurface). With a companion package loaded, the host's DSMod runtime rasterises the page and this shows it as a bitmap, scaled to
 * fit the display, and sends touches back in page pixels. Without one, the host's snapshot (frames, build, chains, scan) is shown as text: the development view.
 */
final class CompanionPage {
    private static final int POLL_MS = 33;        // frames: the page follows the game's rate
    private static final int TEXT_POLL_MS = 250;  // the text view
    private final String gameName;
    private final Handler ui = new Handler(Looper.getMainLooper());
    private TextView values;
    private View page;            // the page's view: an ImageView, or a PageSurface beside the game
    private ImageView image;      // the ImageView, null beside the game
    private PageSurface surface;  // the PageSurface, null elsewhere
    private LinearLayout textRoot;
    private Bitmap bitmap;
    private ByteBuffer pixels;
    private int pw, ph;   // the page's size
    private int pollTick;

    private final Context context;
    private final Window window;
    private final boolean beside;

    private final boolean ownScreen;

    // OLED protection (CompanionIdle; Settings › Screens › OLED protection, on by default on the AYN Thor, and the game's own choice in the in-game menu):
    // idle null when the page has no screen of its own; oled whether it protects now (oledChanged turns it while the game runs)
    private CompanionIdle idle;
    private boolean oled;
    private OledCover cover;      // black, over the page: its line and its animation (the ring, or your own file)

    CompanionPage(Context context, Window window, String gameName) { this(context, window, gameName, false); }

    /** beside: in the game's own window (CompanionBeside): no window of its own to set up, and the page in a SurfaceView, so a new frame of the page does not
     *  make the game's window draw again (peanuts-docs/reference/frame-rate.md, the overlay as views over the game's SurfaceView) */
    CompanionPage(Context context, Window window, String gameName, boolean beside) { this(context, window, gameName, beside, false); }

    /** ownScreen: the page has a screen to itself (CompanionPresentation on the second display, CompanionScreen on the built-in one), where OLED
     *  protection can black it out. Not over the game (CompanionDialog, opened on purpose) nor beside it (the game's own screen, and a SurfaceView no view covers) */
    CompanionPage(Context context, Window window, String gameName, boolean beside, boolean ownScreen) {
        this.context = context;
        this.window = beside ? null : window;
        this.beside = beside;
        this.ownScreen = ownScreen && !beside && window != null;
        this.gameName = gameName == null ? "" : gameName;
    }

    private Context getContext() { return context; }
    private Window getWindow() { return window; }

    /** The window's flags and the page's views; the caller makes the returned view its content */
    View create() {
        // NOT_FOCUSABLE as Eden Duo's AuxPresentation does: a focusable second window takes the input focus when touched, and the game on the main
        // display then loses the controller (seen on the AYN Thor: after a tap on Screen-2 the game ignored its buttons). Touches still arrive.
        if (window != null) {   // beside the game it is the game's window, which keeps its own
            // ALT_FOCUSABLE_IM with it, as on every window the app puts on a second screen: a keyboard the system shows on this screen goes over the page. Android puts a
            // keyboard right above the topmost window that can be its target; NOT_FOCUSABLE alone rules this one out, so the keyboard came up over the app
            // behind it and under the page, where no key could be pressed (#958). It takes no key focus either way
            getWindow().addFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON | WindowManager.LayoutParams.FLAG_NOT_FOCUSABLE | WindowManager.LayoutParams.FLAG_ALT_FOCUSABLE_IM);
            // Settings › Screens › Match main screen brightness, off by default (#1666): on, Screen-2 follows the system brightness (as Eden Duo's)
            // instead of sitting at full while the main screen dims; off, the window sets none, so the panel keeps the brightness Android gives it
            if (dev.peanuts.PeanutsPrefs.companionBrightness(getContext())) {
                applyBrightness(systemBrightness());
                brightnessObserver = new android.database.ContentObserver(ui) {
                    @Override public void onChange(boolean selfChange) { applyBrightness(systemBrightness()); }
                };
                try {
                    getContext().getContentResolver().registerContentObserver(android.provider.Settings.System.getUriFor(android.provider.Settings.System.SCREEN_BRIGHTNESS), false, brightnessObserver);
                    getContext().getContentResolver().registerContentObserver(android.provider.Settings.System.getUriFor(android.provider.Settings.System.SCREEN_BRIGHTNESS_MODE), false, brightnessObserver);
                } catch (RuntimeException e) { android.util.Log.w("peanuts", "companion: cannot watch brightness: " + e); }
            }
        }
        FrameLayout root = new FrameLayout(getContext());
        root.setBackgroundColor(Color.BLACK);
        if (beside) { surface = new PageSurface(getContext()); page = surface; }
        else { image = new ImageView(getContext()); image.setScaleType(ImageView.ScaleType.FIT_CENTER); page = image; }
        page.setVisibility(View.GONE);
        page.setOnTouchListener(this::onPageTouch);
        page.addOnLayoutChangeListener((v, l, t, r, b, ol, ot, or, ob) -> { panelSet = false; tellPanel(); crtKey = null; });
        page.setHapticFeedbackEnabled(true);
        root.addView(page, new FrameLayout.LayoutParams(FrameLayout.LayoutParams.MATCH_PARENT, FrameLayout.LayoutParams.MATCH_PARENT));
        textRoot = new LinearLayout(getContext());
        textRoot.setOrientation(LinearLayout.VERTICAL);
        textRoot.setGravity(Gravity.CENTER_HORIZONTAL);
        textRoot.setPadding(32, 48, 32, 32);
        textRoot.setBackgroundColor(Color.rgb(0x14, 0x12, 0x0c));
        textRoot.addView(text("Peanuts Native", 30, Color.rgb(0xff, 0xd9, 0x5a), Typeface.DEFAULT_BOLD));
        textRoot.addView(text(gameName, 22, Color.WHITE, Typeface.DEFAULT));
        values = text("", 18, Color.LTGRAY, Typeface.MONOSPACE);
        values.setGravity(Gravity.START);
        textRoot.addView(values);
        root.addView(textRoot, new FrameLayout.LayoutParams(FrameLayout.LayoutParams.MATCH_PARENT, FrameLayout.LayoutParams.MATCH_PARENT));
        if (ownScreen) {   // made also while it is off, so the in-game menu can turn it on (oledChanged)
            String id = Companion.runningTitleId();
            idle = new CompanionIdle(android.os.SystemClock.elapsedRealtime(), PeanutsPrefs.companionOledMinutes(getContext(), id), PeanutsPrefs.companionOledLoops(getContext(), id));
            oled = PeanutsPrefs.companionOled(getContext(), id);
            root.addView(makeCover(), new FrameLayout.LayoutParams(FrameLayout.LayoutParams.MATCH_PARENT, FrameLayout.LayoutParams.MATCH_PARENT));
            loadAnimation();
        }
        return root;
    }

    // ---- OLED protection (CompanionIdle): black after a minute without a touch on the page, then rounds of a line and a ring, a tap brings the page back ----

    private boolean covered() { return idle != null && idle.covered(); }

    /** The black cover (OledCover), gone until the page has waited. It takes the whole gesture of the tap that wakes the page */
    private View makeCover() {
        cover = new OledCover(getContext());
        cover.setOnTouchListener((v, e) -> {
            int a = e.getActionMasked();
            if ((a == MotionEvent.ACTION_DOWN || a == MotionEvent.ACTION_POINTER_DOWN) && idle.touched(android.os.SystemClock.elapsedRealtime())) uncover();
            return true;   // nothing under the cover gets this gesture
        });
        return cover;
    }

    /** Your own animation (Settings › Screens › Animation): once the cover has it, its play-through sets the loop (CompanionIdle.loopMs) */
    private void loadAnimation() {
        cover.loadAnimation((name, info) -> {
            if (idle == null) return;
            idle.loopMs(info.ms);
            android.util.Log.i("peanuts", "companion: OLED protection plays " + name + " (" + info.frames + " frames, " + info.ms + " ms, " + idle.loopMs() + " ms a loop)");
        });
    }

    /** Each frame of the page: covers it after the wait, then fades the cover in, and the line and the ring in and out, round after round */
    private void protect() {
        long now = android.os.SystemClock.elapsedRealtime();
        boolean was = idle.covered();
        if (!idle.tick(now)) return;
        if (!was) {
            cover.begin();
            android.util.Log.i("peanuts", "companion: OLED protection on after " + idle.idleMs() / 1000 + " s without a touch (" + idle.loops() + " loops a round)");
        }
        long since = idle.coveredFor(now);
        cover.frame(idle, since, android.animation.ValueAnimator.areAnimatorsEnabled());
    }

    /** The pages that show now (start to stop): the in-game menu's OLED protection reaches them at once (oledChanged) */
    private static final java.util.List<CompanionPage> live = new java.util.ArrayList<>();

    /** Whether a companion shows on a screen of its own now, where OLED protection works (the in-game menu shows its switch then). The UI thread */
    static boolean oledHere() {
        for (CompanionPage p : live) if (p.idle != null) return true;
        return false;
    }

    /** The game's OLED protection was changed in the in-game menu (on or off, Black after, Animation loops): each page on a screen of its own follows it now.
     *  Off while the screen is black brings the page back; any change starts the wait over from now. The UI thread */
    static void oledChanged(Context c) {
        String id = Companion.runningTitleId();
        boolean on = PeanutsPrefs.companionOled(c, id);
        int minutes = PeanutsPrefs.companionOledMinutes(c, id), loops = PeanutsPrefs.companionOledLoops(c, id);
        for (CompanionPage p : live) {
            if (p.idle == null) continue;
            boolean turned = p.oled != on, set = p.idle.set(minutes, loops);
            if (!turned && !set) continue;
            p.oled = on;
            boolean was = p.idle.covered();
            p.idle.reset(android.os.SystemClock.elapsedRealtime());
            if (was) p.uncover("the in-game menu");
            android.util.Log.i("peanuts", "companion: OLED protection " + (on ? "on" : "off") + " in the in-game menu, black after " + p.idle.idleMs() / 1000
                    + " s without a touch (" + p.idle.loops() + " loops a round)");
        }
    }

    /** The page back: the cover fades away and the page's current frame is asked for (the ones held back were not copied). The brightness was never changed:
     *  an OLED panel's black pixels are off at any brightness, and a lower one only made the line hard to read (seen on the AYN Thor, 2026-12-16) */
    private void uncover() { uncover("a tap"); }

    private void uncover(String why) {
        try { Bridge.frameAgain(); } catch (UnsatisfiedLinkError ignored) { }
        boolean fades = android.animation.ValueAnimator.areAnimatorsEnabled();
        cover.stopAnimation();
        cover.animate().cancel();
        cover.animate().alpha(0f).setDuration(fades ? 200 : 0).withEndAction(() -> { if (!covered()) cover.setVisibility(View.GONE); }).start();
        android.util.Log.i("peanuts", "companion: OLED protection off (" + why + ")");
    }

    /** How many pages show now: over the game and beside it at once, the runtime is told "not shown" only when the last one goes */
    private static int showing;
    private boolean started;

    void start() {
        if (!started) { started = true; live.add(this); if (showing++ == 0) { try { Bridge.present(true); } catch (UnsatisfiedLinkError ignored) { } } }
        if (idle != null) {   // shown again (the game back from the background): the page, not the black screen, and a minute from now
            boolean was = idle.covered();
            idle.reset(android.os.SystemClock.elapsedRealtime());
            if (was) uncover();
        }
        poll();
    }
    void stop() {
        if (started) { started = false; live.remove(this); if (--showing == 0) { try { Bridge.present(false); } catch (UnsatisfiedLinkError ignored) { } } }
        ui.removeCallbacksAndMessages(null);
        if (brightnessObserver != null) { try { getContext().getContentResolver().unregisterContentObserver(brightnessObserver); } catch (RuntimeException ignored) { } brightnessObserver = null; }
    }

    private android.database.ContentObserver brightnessObserver;

    private String crtKey;   // the look and sizes last set on the page (CompanionCrt); null: set it again

    /** The CRT filter on the page (Settings › Graphics › CRT filter on the bottom screen): the game's look, live. Only the ImageView page (a screen of its
     * own): the page beside the game is a SurfaceView, whose picture a view's RenderEffect does not reach */
    private void crt() {
        if (image == null || !CompanionCrt.supported()) return;
        int mode = dev.peanuts.app.CrtBridge.bottomMode(getContext(), Companion.runningTitleId());
        String key = mode + " " + image.getWidth() + "x" + image.getHeight() + " " + pw + "x" + ph;
        if (key.equals(crtKey)) return;
        crtKey = key;
        CompanionCrt.apply(image, mode);
    }

    /** The system brightness as a window brightness: none (follow) in automatic mode, else the manual level over the panel's own full scale */
    private float systemBrightness() {
        try {
            android.content.ContentResolver r = getContext().getContentResolver();
            boolean auto = android.provider.Settings.System.getInt(r, android.provider.Settings.System.SCREEN_BRIGHTNESS_MODE, 0) == android.provider.Settings.System.SCREEN_BRIGHTNESS_MODE_AUTOMATIC;
            if (auto) return WindowManager.LayoutParams.BRIGHTNESS_OVERRIDE_NONE;
            int raw = android.provider.Settings.System.getInt(r, android.provider.Settings.System.SCREEN_BRIGHTNESS, -1);
            if (raw < 0) return WindowManager.LayoutParams.BRIGHTNESS_OVERRIDE_NONE;
            return Math.max(0.01f, Math.min(1f, raw / (float) brightnessMax()));
        } catch (RuntimeException e) { return WindowManager.LayoutParams.BRIGHTNESS_OVERRIDE_NONE; }
    }

    /** The panel's full brightness scale: not 255 everywhere (1023 and 2047 are common), so assuming 255 would pin Screen-2 at maximum */
    private static int brightnessMax() {
        try {
            android.content.res.Resources s = android.content.res.Resources.getSystem();
            int id = s.getIdentifier("config_screenBrightnessSettingMaximum", "integer", "android");
            return id != 0 ? Math.max(1, s.getInteger(id)) : 255;
        } catch (RuntimeException e) { return 255; }
    }

    private void applyBrightness(float value) {
        WindowManager.LayoutParams p = getWindow().getAttributes();
        if (p.screenBrightness != value) { p.screenBrightness = value; getWindow().setAttributes(p); }
    }

    private void poll() {
        tellPanel(); tellBattery();
        int w = Bridge.pageWidth(), h = Bridge.pageHeight();
        if (w > 0 && h > 0) {
            if (w != pw || h != ph) {
                pw = w; ph = h;
                bitmap = Bitmap.createBitmap(w, h, Bitmap.Config.ARGB_8888);
                pixels = ByteBuffer.allocateDirect(w * h * 4).order(ByteOrder.nativeOrder());
                if (image != null) image.setImageBitmap(bitmap); else surface.bitmap(bitmap);
                // This window's bitmap is empty: ask for the frame there is. Without it a window made again (the game back from the background, the display
                // attached again) stayed black until the companion drew something new, since a frame is handed out once (seen on the AYN Thor, 2026-11-15)
                try { Bridge.frameAgain(); } catch (UnsatisfiedLinkError ignored) { }
            }
            if (idle != null && oled) protect();
            boolean fresh;
            try { fresh = Bridge.frame(pixels, w, h); } catch (UnsatisfiedLinkError e) { fresh = false; }
            if (fresh && !covered()) { pixels.rewind(); bitmap.copyPixelsFromBuffer(pixels); if (image != null) image.invalidate(); else surface.paint(); }   // covered: not drawn (uncover asks for the frame again)
            crt();
            if (page.getVisibility() != View.VISIBLE) { page.setVisibility(View.VISIBLE); textRoot.setVisibility(View.GONE); }
            pollHaptic();
            ui.postDelayed(this::poll, POLL_MS);
            return;
        }
        if (++pollTick % (TEXT_POLL_MS / POLL_MS) == 0 || values.length() == 0) {
            Map<String, String> v = Bridge.values();
            StringBuilder sb = new StringBuilder();
            if (v.isEmpty()) sb.append("waiting for the host…");
            for (Map.Entry<String, String> e : v.entrySet()) sb.append(String.format("%-12s %s\n", e.getKey(), e.getValue()));
            values.setText(sb.toString());
        }
        ui.postDelayed(this::poll, POLL_MS);
    }

    /** The runtime's panel is the page view: told once the native library is there (the game process loads it after this window is made) and again on a new size */
    private boolean panelSet;
    private void tellPanel() {
        if (panelSet || page.getWidth() <= 0 || page.getHeight() <= 0) return;
        try { Bridge.panel(page.getWidth(), page.getHeight()); panelSet = true; } catch (UnsatisfiedLinkError ignored) { }
    }

    /** A touch on the page view, in the view's pixels: the runtime knows the view's size (tellPanel) and maps them to its page itself */
    private boolean onPageTouch(View v, MotionEvent e) {
        int action = e.getActionMasked();
        if (idle != null && (action == MotionEvent.ACTION_DOWN || action == MotionEvent.ACTION_POINTER_DOWN)) idle.touched(android.os.SystemClock.elapsedRealtime());   // OLED protection: the minute starts over
        tellPanel();
        if (!panelSet) return false;
        boolean down = action == MotionEvent.ACTION_DOWN || action == MotionEvent.ACTION_POINTER_DOWN || action == MotionEvent.ACTION_MOVE;
        boolean up = action == MotionEvent.ACTION_UP || action == MotionEvent.ACTION_POINTER_UP || action == MotionEvent.ACTION_CANCEL;
        if (!down && !up) return true;
        int idx = action == MotionEvent.ACTION_POINTER_DOWN || action == MotionEvent.ACTION_POINTER_UP ? e.getActionIndex() : -1;
        for (int i = 0; i < e.getPointerCount(); i++) {
            if (idx >= 0 && i != idx) continue;
            try { Bridge.touch(e.getPointerId(i), e.getX(i), e.getY(i), down); } catch (UnsatisfiedLinkError ignored) { return false; }
        }
        return true;
    }

    /** The battery, every few seconds, for a companion that shows it */
    private long batteryAt;
    private void tellBattery() {
        long now = android.os.SystemClock.elapsedRealtime();
        if (now - batteryAt < 5000) return;
        batteryAt = now;
        try {
            android.os.BatteryManager bm = (android.os.BatteryManager) getContext().getSystemService(Context.BATTERY_SERVICE);
            if (bm != null) Bridge.battery(bm.getIntProperty(android.os.BatteryManager.BATTERY_PROPERTY_CAPACITY), bm.isCharging());
        } catch (UnsatisfiedLinkError | RuntimeException ignored) { }
    }

    // --- haptics: one pending pulse from the runtime per poll (Bridge.hapticPulse, engine/peanuts/peanuts.c rt_haptic), played the same way Eden Duo's
    // AuxScreenHost.performHaptic does on its second screen - the page view's own haptic feedback when the device offers one (follows the system's touch-
    // feedback setting and tuned effects), the raw vibrator with a predefined effect otherwise. ---

    private Vibrator vibrator;
    private Vibrator vibrator() {
        if (vibrator == null) {
            try {
                if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.S) {
                    VibratorManager m = (VibratorManager) getContext().getSystemService(Context.VIBRATOR_MANAGER_SERVICE);
                    vibrator = m != null ? m.getDefaultVibrator() : null;
                } else {
                    vibrator = (Vibrator) getContext().getSystemService(Context.VIBRATOR_SERVICE);
                }
            } catch (RuntimeException ignored) {}
        }
        return vibrator;
    }

    // Cached, not re-read per pulse (up to 30/s): refreshed at most once a second, which is plenty for a setting the user flips rarely.
    private static final long HAPTICS_SETTING_REFRESH_MS = 1000;
    private boolean systemHapticsEnabledCache = true;
    private long systemHapticsEnabledAt;
    @SuppressWarnings("deprecation")
    private boolean systemHapticsEnabled() {
        long now = android.os.SystemClock.uptimeMillis();
        if (now - systemHapticsEnabledAt >= HAPTICS_SETTING_REFRESH_MS) {
            systemHapticsEnabledAt = now;
            try { systemHapticsEnabledCache = Settings.System.getInt(getContext().getContentResolver(), Settings.System.HAPTIC_FEEDBACK_ENABLED, 1) != 0; }
            catch (Exception e) { systemHapticsEnabledCache = true; }
        }
        return systemHapticsEnabledCache;
    }

    // At least this long between two vibrator fallback one-shots, independent of how often pollHaptic() is called (up to 30/s): the view path is cheap and
    // already de-duplicated by the OS, but a raw Vibrator call ignores whatever is still playing and would otherwise retrigger every poll during e.g. a drag.
    private static final long VIBRATOR_MIN_GAP_MS = 50;
    private long lastVibrateAt;

    /** The view-level constant for a kind (Bridge.HAPTIC_*), matching Eden Duo's own distinction between a plain tap, a held action and a refusal -
     * amplitude/ms never reach this path (the platform API takes only a named effect), so the kind is what makes them feel different. */
    private int viewConstantFor(int kind) {
        if (kind == Bridge.HAPTIC_HOLD) return HapticFeedbackConstants.LONG_PRESS;
        if (kind == Bridge.HAPTIC_REFUSED) {
            return Build.VERSION.SDK_INT >= Build.VERSION_CODES.R ? HapticFeedbackConstants.REJECT : HapticFeedbackConstants.VIRTUAL_KEY_RELEASE;
        }
        return HapticFeedbackConstants.VIRTUAL_KEY;
    }

    /** The vibrator-fallback predefined effect for a kind, used when the view declined (a window the system does not vibrate for on its own). */
    private int predefinedEffectFor(int kind, float amplitude) {
        if (kind == Bridge.HAPTIC_HOLD) return VibrationEffect.EFFECT_HEAVY_CLICK;
        if (kind == Bridge.HAPTIC_REFUSED) return VibrationEffect.EFFECT_DOUBLE_CLICK;
        return amplitude >= 0.4f ? VibrationEffect.EFFECT_CLICK : VibrationEffect.EFFECT_TICK;
    }

    private void pollHaptic() {
        Bridge.HapticPulse pulse;
        try { pulse = Bridge.hapticPulse(); } catch (UnsatisfiedLinkError e) { return; }
        if (pulse == null) return;
        if (pulse.respectSystem && !systemHapticsEnabled()) return;
        int viewFlags = pulse.respectSystem ? 0 : HapticFeedbackConstants.FLAG_IGNORE_GLOBAL_SETTING;
        if (page.isHapticFeedbackEnabled() && page.performHapticFeedback(viewConstantFor(pulse.kind), viewFlags)) {
            return;   // the view played it with the device's own tuned effect for this kind
        }
        vibrateFallback(pulse);
    }

    private void vibrateFallback(Bridge.HapticPulse pulse) {
        long now = android.os.SystemClock.uptimeMillis();
        if (now - lastVibrateAt < VIBRATOR_MIN_GAP_MS) return;   // a view-less window retriggering every poll (e.g. a held drag) would otherwise buzz continuously
        Vibrator v = vibrator();
        if (v == null || !v.hasVibrator()) return;
        int ms = Math.max(1, Math.min(200, pulse.ms));   // defence in depth: the runtime's own table never exceeds ~55 ms, but never trust it blindly here
        try {
            VibrationEffect effect;
            if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.Q) {
                effect = VibrationEffect.createPredefined(predefinedEffectFor(pulse.kind, pulse.amplitude));
            } else {
                effect = VibrationEffect.createOneShot(ms, Math.max(1, Math.min(255, Math.round(pulse.amplitude * 255))));
            }
            if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.TIRAMISU) {
                v.vibrate(effect, VibrationAttributes.createForUsage(VibrationAttributes.USAGE_TOUCH));
            } else {
                v.vibrate(effect);
            }
            lastVibrateAt = now;
        } catch (RuntimeException ignored) {}
    }

    private TextView text(String s, int sp, int color, Typeface face) {
        TextView t = new TextView(getContext());
        t.setText(s);
        t.setTextSize(sp);
        t.setTextColor(color);
        t.setTypeface(face);
        t.setGravity(Gravity.CENTER);
        t.setPadding(16, 8, 16, 8);
        return t;
    }

    /**
     * The page beside the game: a SurfaceView, drawn with lockHardwareCanvas when the page has a new frame. A view over the game's SurfaceView would make the
     * game's window draw again with each new frame of the page (30 a second); a surface of its own is composed by the system and the game's window stays still.
     * The bitmap is fitted and centred as FIT_CENTER does, and touches are in this view's pixels as for the ImageView, so the runtime's own mapping is the same.
     */
    static final class PageSurface extends android.view.SurfaceView implements android.view.SurfaceHolder.Callback2 {
        private Bitmap bitmap;
        private boolean ready;
        private final android.graphics.Paint paint = new android.graphics.Paint(android.graphics.Paint.FILTER_BITMAP_FLAG);
        private final android.graphics.Rect to = new android.graphics.Rect();

        PageSurface(Context c) {
            super(c);
            getHolder().addCallback(this);
            setZOrderMediaOverlay(true);   // above the game's surface where a player's arrangement lets the two meet
        }

        void bitmap(Bitmap b) { bitmap = b; paint(); }

        void paint() {
            if (!ready || bitmap == null) return;
            android.graphics.Canvas c;
            try { c = getHolder().lockHardwareCanvas(); } catch (RuntimeException e) { return; }
            if (c == null) return;
            try {
                c.drawColor(Color.BLACK);
                int w = c.getWidth(), h = c.getHeight(), bw = bitmap.getWidth(), bh = bitmap.getHeight();
                float s = Math.min(w / (float) bw, h / (float) bh);
                int dw = Math.round(bw * s), dh = Math.round(bh * s);
                to.set((w - dw) / 2, (h - dh) / 2, (w - dw) / 2 + dw, (h - dh) / 2 + dh);
                c.drawBitmap(bitmap, null, to, paint);
            } finally {
                try { getHolder().unlockCanvasAndPost(c); } catch (RuntimeException ignored) { }
            }
        }

        @Override public void surfaceCreated(android.view.SurfaceHolder h) { ready = true; paint(); }
        @Override public void surfaceChanged(android.view.SurfaceHolder h, int format, int w, int ht) { paint(); }
        @Override public void surfaceDestroyed(android.view.SurfaceHolder h) { ready = false; }
        // After a resize Android asks for a frame in the new size: a page that does not change (a start page) kept the old buffer, drawn squeezed into the new area
        @Override public void surfaceRedrawNeeded(android.view.SurfaceHolder h) { paint(); }
    }
}
