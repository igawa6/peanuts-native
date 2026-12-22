package dev.peanuts.ui;

import android.animation.ValueAnimator;
import android.app.Activity;
import android.content.Context;
import android.content.Intent;
import android.content.IntentFilter;
import android.graphics.Bitmap;
import android.graphics.Color;
import android.graphics.drawable.GradientDrawable;
import android.os.BatteryManager;
import android.os.Handler;
import android.os.Looper;
import android.text.TextUtils;
import android.view.Gravity;
import android.view.KeyEvent;
import android.view.View;
import android.view.ViewGroup;
import android.view.Window;
import android.view.WindowInsets;
import android.view.animation.Interpolator;
import android.widget.FrameLayout;
import android.widget.HorizontalScrollView;
import android.widget.ImageView;
import android.widget.LinearLayout;
import android.widget.TextClock;
import android.widget.TextView;

import dev.peanuts.PeanutsPrefs;
import dev.peanuts.app.R;

import java.util.ArrayList;
import java.util.Collections;
import java.util.HashMap;
import java.util.List;
import java.util.Map;

/**
 * Console UI (Settings › App › Look): Home as a console's home screen, over the whole window with no system bars. One strip of large covers, the chosen
 * game's name and state above it, its picture as the background, the clock and the battery in the top corner, and the buttons' hints along the bottom.
 * The Exit button in the bottom-right corner (or a controller's Select / Minus) turns it off and gives Home back.
 *
 * Each game's tap and long press are its Home cover's own ({@link Library#consoleItems}): Play, Builds, the build page, the kit offers. Settings (X) opens
 * MainActivity's Settings; Console UI comes back over Home when Settings closes ({@link #sync}). Only alpha, translation and scale animate (render node
 * properties, no layout per frame); with Motion reduced or the system's animations off every move lands at once.
 */
public final class ConsoleUi {
    private ConsoleUi() {}

    /** A game of the strip: Home's cover in data, with its cover's tap (A) and long press (Y) */
    static final class Item {
        final String id, name, state; final boolean plays; final Runnable tap, hold;
        Item(String id, String name, String state, boolean plays, Runnable tap, Runnable hold) {
            this.id = id; this.name = name; this.state = state; this.plays = plays; this.tap = tap; this.hold = hold;
        }
    }

    private static final String TAG = "peanuts-console-ui";
    private static final float CHOSEN = 1.16f, OTHER = 0.9f, OTHER_ALPHA = 0.55f;
    private static final int TILE_DP = 168, GAP_DP = 22, MOVE_MS = 220, ENTER_MS = 360, EXIT_MS = 220, STAGGER_MS = 28, MAX_STAGGERED = 8;
    private static final Interpolator SPRINGY = t -> Spring.at(t);
    private static final Handler UI = new Handler(Looper.getMainLooper());
    private static final Map<String, Bitmap> backgrounds = Collections.synchronizedMap(new HashMap<>());

    private static Host host;

    // ---- The setting and MainActivity's hooks ----

    public static boolean on(Context c) { return PeanutsPrefs.consoleUi(c); }

    /** MainActivity.onResumeViews: shown over Home while the setting is on, gone on any other page (Settings, a game's page) */
    public static void sync(Activity a, boolean onHome) {
        boolean want = onHome && on(a) && !SetupPage.needed(a);
        if (want) show(a); else remove(a, false);
    }

    /** MainActivity.dispatchKeyEvent, first: true when Console UI took the key */
    public static boolean key(Activity a, KeyEvent e) {
        Host h = host;
        if (h == null || h.a != a || !h.root.isAttachedToWindow() || h.leaving) return false;
        return h.key(e);
    }

    /** Library.render: the games or their states changed */
    static void changed(Activity a) {
        Host h = host;
        if (h != null && h.a == a && !h.leaving) UI.post(h::fill);
    }

    /** A cover's picture arrived (Library's icon loader) */
    static void icon(String titleId, Bitmap b) {
        Host h = host;
        if (h != null && !h.leaving) h.icon(titleId, b);
    }

    private static void show(Activity a) {
        if (host != null && host.a == a && host.root.isAttachedToWindow()) { host.immersive(); host.fill(); return; }
        remove(a, false);
        Window w = a.getWindow();
        if (w == null || !(w.getDecorView() instanceof ViewGroup)) return;
        host = new Host(a);
        ((ViewGroup) w.getDecorView()).addView(host.root, new FrameLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.MATCH_PARENT));
        host.immersive();
        host.fill();
        host.enter();
    }

    /** Takes Console UI away; exit: the player asked (the setting goes off and Home's bars come back) */
    private static void remove(Activity a, boolean animate) {
        Host h = host;
        if (h == null) return;
        host = null;
        h.leaving = true;
        Runnable gone = () -> {
            if (h.root.getParent() instanceof ViewGroup) ((ViewGroup) h.root.getParent()).removeView(h.root);
            SystemBars.immersive(h.a.getWindow(), false);
        };
        if (animate && moves(h.a)) h.root.animate().alpha(0f).scaleX(1.04f).scaleY(1.04f).setDuration(EXIT_MS).setInterpolator(Motion.IN).withEndAction(gone).start();
        else gone.run();
    }

    private static void exit(Activity a) {
        PeanutsPrefs.consoleUi(a, false);
        remove(a, true);
        Toasts.show(a, "Console UI is off. Turn it on again in Settings › App › Look.", android.widget.Toast.LENGTH_SHORT);
    }

    private static boolean moves(Context c) { return ValueAnimator.areAnimatorsEnabled() && !PeanutsPrefs.motionReduced(c) && !Haptics.strained(c); }

    // ---- The screen ----

    private static final class Host {
        final Activity a;
        final FrameLayout root;
        final ImageView back, backNext;
        final HorizontalScrollView scroll;
        final LinearLayout strip;
        final TextView name, state, battery, primaryHint;
        final List<Item> items = new ArrayList<>();
        final List<FrameLayout> tiles = new ArrayList<>();
        int chosen;
        String chosenId;
        boolean leaving;
        String shownBackground;

        Host(Activity a) {
            this.a = a;
            root = new FrameLayout(a);
            root.setTag(TAG);
            root.setBackgroundColor(Color.BLACK);
            root.setClickable(true);   // nothing under it takes a touch
            root.setFocusable(false);

            back = background(a); backNext = background(a);
            root.addView(back); root.addView(backNext);
            View shade = new View(a);   // the picture darkens toward the bottom, where the text is
            shade.setBackground(new GradientDrawable(GradientDrawable.Orientation.TOP_BOTTOM, new int[] {0x66000000, 0x33000000, 0xE6000000}));
            root.addView(shade, matchParent());

            // top: the app's name, then the clock and the battery
            LinearLayout top = new LinearLayout(a);
            top.setGravity(Gravity.CENTER_VERTICAL);
            int side = PUi.dp(a, 40);
            top.setPadding(side, PUi.dp(a, 24), side, 0);
            TextView brand = label(a, "Peanuts Native", 16, 0xFFFFFFFF, 700);
            brand.setAlpha(0.85f);
            top.addView(brand, new LinearLayout.LayoutParams(0, ViewGroup.LayoutParams.WRAP_CONTENT, 1));
            TextClock clock = new TextClock(a);
            clock.setFormat12Hour("h:mm a"); clock.setFormat24Hour("HH:mm");
            clock.setTextColor(Color.WHITE); clock.setTextSize(18); clock.setTypeface(PUi.face(600));
            top.addView(clock);
            battery = label(a, "", 15, 0xCCFFFFFF, 500);
            LinearLayout.LayoutParams blp = new LinearLayout.LayoutParams(ViewGroup.LayoutParams.WRAP_CONTENT, ViewGroup.LayoutParams.WRAP_CONTENT);
            blp.leftMargin = PUi.dp(a, 16);
            top.addView(battery, blp);
            root.addView(top, new FrameLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT, Gravity.TOP));

            // middle: the chosen game's name and state over the strip of covers
            LinearLayout middle = new LinearLayout(a);
            middle.setOrientation(LinearLayout.VERTICAL);
            name = label(a, "", 34, Color.WHITE, 800);
            name.setSingleLine(true); name.setEllipsize(TextUtils.TruncateAt.END);
            name.setPadding(side, 0, side, 0);
            middle.addView(name);
            state = label(a, "", 16, 0xCCFFFFFF, 500);
            state.setPadding(side, PUi.dp(a, 4), side, PUi.dp(a, 12));
            middle.addView(state);
            scroll = new HorizontalScrollView(a);
            scroll.setHorizontalScrollBarEnabled(false);
            scroll.setOverScrollMode(View.OVER_SCROLL_NEVER);
            scroll.setClipToPadding(false);
            scroll.setFocusable(false);
            strip = new LinearLayout(a);
            strip.setGravity(Gravity.CENTER_VERTICAL);
            int room = PUi.dp(a, TILE_DP * (CHOSEN - 1) / 2 + 8);   // the chosen cover grows into this without being clipped
            strip.setPadding(side, room, side, room);
            strip.setClipChildren(false); strip.setClipToPadding(false);
            scroll.addView(strip);
            middle.addView(scroll, new LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT));
            FrameLayout.LayoutParams mlp = new FrameLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT, Gravity.CENTER_VERTICAL);
            mlp.topMargin = PUi.dp(a, 24);
            root.addView(middle, mlp);

            // bottom: the buttons' hints on the left, Exit in the right corner
            LinearLayout hints = new LinearLayout(a);
            hints.setGravity(Gravity.CENTER_VERTICAL);
            hints.setPadding(side, 0, 0, PUi.dp(a, 28));
            primaryHint = hint(a, hints, "A", "Play");
            hint(a, hints, "Y", "Options");
            hint(a, hints, "X", "Settings");
            root.addView(hints, new FrameLayout.LayoutParams(ViewGroup.LayoutParams.WRAP_CONTENT, ViewGroup.LayoutParams.WRAP_CONTENT, Gravity.BOTTOM | Gravity.START));
            TextView exit = exitButton(a);
            FrameLayout.LayoutParams elp = new FrameLayout.LayoutParams(ViewGroup.LayoutParams.WRAP_CONTENT, ViewGroup.LayoutParams.WRAP_CONTENT, Gravity.BOTTOM | Gravity.END);
            elp.setMargins(0, 0, PUi.dp(a, 28), PUi.dp(a, 22));
            root.addView(exit, elp);

            root.setOnApplyWindowInsetsListener((v, in) -> {   // keep clear of a cutout; the bars are hidden
                android.graphics.Insets c = in.getInsets(WindowInsets.Type.displayCutout());
                v.setPadding(c.left, c.top, c.right, c.bottom);
                return in;
            });
        }

        // ---- Filling ----

        void fill() {
            if (leaving) return;
            Library lib = Library.of(a);
            List<Item> now = lib == null ? Collections.emptyList() : lib.consoleItems();
            if (sameAs(now)) { refreshStates(now); battery(); return; }
            items.clear(); items.addAll(now);
            strip.removeAllViews(); tiles.clear();
            int at = 0;
            for (int i = 0; i < items.size(); i++) {
                Item it = items.get(i);
                if (it.id.equalsIgnoreCase(chosenId == null ? "" : chosenId)) at = i;
                FrameLayout t = tile(it, i);
                tiles.add(t);
                LinearLayout.LayoutParams lp = new LinearLayout.LayoutParams(PUi.dp(a, TILE_DP), PUi.dp(a, TILE_DP));
                if (i > 0) lp.leftMargin = PUi.dp(a, GAP_DP);
                strip.addView(t, lp);
            }
            if (items.isEmpty()) {
                name.setText("No games yet");
                state.setText("Press X for Settings, then add a game folder in Library.");
                primaryHint.setVisibility(View.GONE);
            }
            choose(at, false);
            battery();
        }

        private boolean sameAs(List<Item> now) {
            if (now.size() != items.size()) return false;
            for (int i = 0; i < now.size(); i++) if (!now.get(i).id.equals(items.get(i).id)) return false;
            return true;
        }

        private void refreshStates(List<Item> now) {   // same games, same order: only the words and the actions change, nothing moves
            items.clear(); items.addAll(now);
            if (chosen >= 0 && chosen < items.size()) words(items.get(chosen), false);
        }

        private FrameLayout tile(Item it, int i) {
            FrameLayout f = new FrameLayout(a);
            f.setClipChildren(false);
            f.setElevation(PUi.dp(a, 6));
            TextView t = PUi.tile(a, it.name, TILE_DP);
            Bitmap b = Library.iconNow(it.id);
            if (b != null) PUi.tileIcon(t, b);
            t.setOutlineProvider(android.view.ViewOutlineProvider.BACKGROUND);
            t.setClipToOutline(true);
            f.addView(t, matchParent());
            View ring = new View(a);   // the chosen cover's ring, faded in and out (no redraw of the cover)
            ring.setBackground(PUi.round(Color.TRANSPARENT, PUi.dp(a, 18), Color.WHITE, PUi.dp(a, 3)));
            ring.setAlpha(0f);
            FrameLayout.LayoutParams rlp = matchParent();
            int out = -PUi.dp(a, 5);
            rlp.setMargins(out, out, out, out);
            f.addView(ring, rlp);
            f.setScaleX(OTHER); f.setScaleY(OTHER); f.setAlpha(OTHER_ALPHA);
            f.setContentDescription(it.name + ", " + it.state);
            f.setOnClickListener(v -> { int k = tiles.indexOf(f); if (k == chosen) act(false); else choose(k, true); });
            f.setOnLongClickListener(v -> { int k = tiles.indexOf(f); choose(k, true); act(true); return true; });
            return f;
        }

        void icon(String titleId, Bitmap b) {
            for (int i = 0; i < items.size() && i < tiles.size(); i++)
                if (items.get(i).id.equalsIgnoreCase(titleId)) PUi.tileIcon((TextView) tiles.get(i).getChildAt(0), b);
        }

        // ---- Choosing ----

        void choose(int i, boolean byUser) {
            if (items.isEmpty()) return;
            int asked = i;
            i = Math.max(0, Math.min(items.size() - 1, i));
            boolean move = moves(a);
            int was = chosen;
            if (byUser && i == was && asked != i && was < tiles.size()) {   // past the first or the last game: a nudge toward the edge and back
                Haptics.play(root, Haptics.Word.EDGE);
                if (move) {
                    View t = tiles.get(was);
                    float dx = PUi.dp(a, asked < i ? -10 : 10);
                    t.animate().translationX(dx).setDuration(Motion.SNAP).setInterpolator(Motion.OUT)
                            .withEndAction(() -> t.animate().translationX(0).setDuration(Motion.ENTER).setInterpolator(SPRINGY).start()).start();
                }
                return;
            }
            chosen = i;
            chosenId = items.get(i).id;
            for (int k = 0; k < tiles.size(); k++) {
                FrameLayout t = tiles.get(k);
                boolean on = k == i;
                float s = on ? CHOSEN : OTHER, al = on ? 1f : OTHER_ALPHA;
                View ring = t.getChildAt(1);
                t.setTranslationZ(on ? PUi.dp(a, 10) : 0);
                if (move && (k == i || k == was)) {
                    t.animate().scaleX(s).scaleY(s).alpha(al).setDuration(on ? MOVE_MS + 120 : MOVE_MS).setInterpolator(on ? SPRINGY : Motion.OUT).start();
                    ring.animate().alpha(on ? 1f : 0f).setDuration(MOVE_MS).start();
                } else {
                    t.animate().cancel(); t.setScaleX(s); t.setScaleY(s); t.setAlpha(al); ring.setAlpha(on ? 1f : 0f);
                }
            }
            center(i, move && byUser);
            words(items.get(i), move && byUser && was != i);
            background(items.get(i).id, move);
            if (byUser) Haptics.play(root, Haptics.Word.TICK);
        }

        private void center(int i, boolean smooth) {
            if (i >= tiles.size()) return;
            View t = tiles.get(i);
            Runnable go = () -> {
                int x = t.getLeft() + t.getWidth() / 2 - scroll.getWidth() / 2;
                if (smooth) scroll.smoothScrollTo(Math.max(0, x), 0); else scroll.scrollTo(Math.max(0, x), 0);
            };
            if (t.getWidth() == 0) scroll.post(go); else go.run();
        }

        private void words(Item it, boolean slide) {
            Runnable set = () -> {
                name.setText(it.name);
                state.setText(it.state);
                primaryHint.setVisibility(View.VISIBLE);
                primaryHint.setText(it.plays ? "Play" : "Open");
            };
            if (!slide) { name.animate().cancel(); state.animate().cancel(); set.run(); name.setAlpha(1f); state.setAlpha(1f); name.setTranslationY(0); state.setTranslationY(0); return; }
            float dy = PUi.dp(a, 10);
            name.animate().alpha(0f).translationY(-dy).setDuration(90).setInterpolator(Motion.IN).withEndAction(() -> {
                set.run();
                name.setTranslationY(dy); state.setTranslationY(dy); state.setAlpha(0f);
                name.animate().alpha(1f).translationY(0).setDuration(Motion.ENTER).setInterpolator(Motion.OUT).start();
                state.animate().alpha(1f).translationY(0).setStartDelay(40).setDuration(Motion.ENTER).setInterpolator(Motion.OUT).start();
            }).start();
        }

        /** The chosen game's picture fills the screen, crossfading from the last one; read off the main thread once per game */
        private void background(String id, boolean fade) {
            if (id.equals(shownBackground)) return;
            shownBackground = id;
            Bitmap have = backgrounds.get(id);
            if (have != null) { crossfade(have, fade); return; }
            Context app = a.getApplicationContext();
            new Thread(() -> {
                Bitmap b = null;
                try { b = GameArt.make(app, id); } catch (RuntimeException | OutOfMemoryError ignored) {}
                if (b != null) backgrounds.put(id, b);
                Bitmap got = b;
                UI.post(() -> { if (!leaving && id.equals(shownBackground)) crossfade(got, fade); });
            }, "peanuts-console-art").start();
        }

        private void crossfade(Bitmap b, boolean fade) {
            backNext.animate().cancel();
            backNext.setImageBitmap(b);
            if (!fade) { back.setImageBitmap(b); backNext.setAlpha(0f); return; }
            backNext.setAlpha(0f);
            backNext.animate().alpha(1f).setDuration(Motion.EMPHASIS).setInterpolator(Motion.OUT).withEndAction(() -> { back.setImageBitmap(b); backNext.setAlpha(0f); }).start();
        }

        // ---- Acting ----

        void act(boolean hold) {
            if (chosen < 0 || chosen >= items.size()) return;
            Item it = items.get(chosen);
            Runnable r = hold ? it.hold : it.tap;
            if (r == null) return;
            Haptics.play(root, hold ? Haptics.Word.CLICK : it.plays ? Haptics.Word.HEAVY : Haptics.Word.CLICK);
            View t = tiles.get(chosen);
            if (!hold && moves(a)) {   // the cover dips and comes back as the game starts
                t.animate().scaleX(CHOSEN * 0.94f).scaleY(CHOSEN * 0.94f).setDuration(Motion.SNAP).setInterpolator(Motion.OUT)
                        .withEndAction(() -> t.animate().scaleX(CHOSEN).scaleY(CHOSEN).setDuration(Motion.ENTER).setInterpolator(SPRINGY).start()).start();
            }
            r.run();
        }

        boolean key(KeyEvent e) {
            int k = e.getKeyCode();
            boolean down = e.getAction() == KeyEvent.ACTION_DOWN;
            switch (k) {
                case KeyEvent.KEYCODE_DPAD_LEFT: if (down) choose(chosen - 1, true); return true;
                case KeyEvent.KEYCODE_DPAD_RIGHT: if (down) choose(chosen + 1, true); return true;
                case KeyEvent.KEYCODE_BUTTON_L1: if (down) choose(chosen - 5, true); return true;
                case KeyEvent.KEYCODE_BUTTON_R1: if (down) choose(chosen + 5, true); return true;
                case KeyEvent.KEYCODE_MOVE_HOME: if (down) choose(0, true); return true;
                case KeyEvent.KEYCODE_MOVE_END: if (down) choose(items.size() - 1, true); return true;
                case KeyEvent.KEYCODE_DPAD_UP: case KeyEvent.KEYCODE_DPAD_DOWN: return true;   // one row: nothing above or below to reach
                case KeyEvent.KEYCODE_BUTTON_A: case KeyEvent.KEYCODE_DPAD_CENTER: case KeyEvent.KEYCODE_ENTER:
                    if (down && e.getRepeatCount() == 0) act(false); return true;
                case KeyEvent.KEYCODE_BUTTON_Y:
                    if (down && e.getRepeatCount() == 0) act(true); return true;
                case KeyEvent.KEYCODE_BUTTON_SELECT:
                    if (!down) exit(a); return true;
                case KeyEvent.KEYCODE_BUTTON_B: case KeyEvent.KEYCODE_BACK:
                    return true;   // a console's home screen has nothing to go back to; Exit leaves Console UI
                default: return false;   // X (Settings) and the rest: MainActivity's own
            }
        }

        // ---- Window ----

        /** No status or navigation bar in any orientation (SystemBars decides, and hides them again when the window gets the focus back); a swipe from
         *  the edge shows them for a moment */
        void immersive() { SystemBars.immersive(a.getWindow(), true); }

        void enter() {
            if (!moves(a)) return;
            root.setAlpha(0f);
            root.animate().alpha(1f).setDuration(ENTER_MS).setInterpolator(Motion.OUT).start();
            float dy = PUi.dp(a, 36);
            for (int i = 0; i < tiles.size() && i < MAX_STAGGERED; i++) {
                View t = tiles.get(i);
                t.setTranslationY(dy);
                t.animate().translationY(0).setStartDelay(80L + (long) STAGGER_MS * i).setDuration(ENTER_MS).setInterpolator(SPRINGY).start();
            }
        }

        void battery() {
            Intent s = a.registerReceiver(null, new IntentFilter(Intent.ACTION_BATTERY_CHANGED));
            if (s == null) { battery.setText(""); return; }
            int level = s.getIntExtra(BatteryManager.EXTRA_LEVEL, -1), scale = s.getIntExtra(BatteryManager.EXTRA_SCALE, 100);
            int plugged = s.getIntExtra(BatteryManager.EXTRA_PLUGGED, 0);
            battery.setText(level < 0 ? "" : Math.round(100f * level / Math.max(1, scale)) + " %" + (plugged != 0 ? " ⚡" : ""));
        }
    }

    // ---- Parts ----

    private static ImageView background(Context c) {
        ImageView v = new ImageView(c);
        v.setScaleType(ImageView.ScaleType.CENTER_CROP);
        v.setLayoutParams(matchParent());
        v.setImportantForAccessibility(View.IMPORTANT_FOR_ACCESSIBILITY_NO);
        return v;
    }

    private static TextView label(Context c, CharSequence s, float sp, int color, int weight) {
        TextView t = new TextView(c);
        t.setText(s); t.setTextSize(sp); t.setTextColor(color); t.setTypeface(PUi.face(weight));
        t.setShadowLayer(PUi.dp(c, 6), 0, PUi.dp(c, 1), 0x99000000);
        return t;
    }

    /** One button's hint: its letter in a circle and what it does; returns the words, for A's to change */
    private static TextView hint(Context c, LinearLayout into, String button, String what) {
        TextView b = label(c, button, 13, Color.BLACK, 800);
        b.setGravity(Gravity.CENTER);
        b.setShadowLayer(0, 0, 0, 0);
        b.setBackground(PUi.round(0xF2FFFFFF, PUi.dp(c, 12), 0, 0));
        int s = PUi.dp(c, 24);
        LinearLayout.LayoutParams blp = new LinearLayout.LayoutParams(s, s);
        if (into.getChildCount() > 0) blp.leftMargin = PUi.dp(c, 22);
        into.addView(b, blp);
        TextView w = label(c, what, 15, Color.WHITE, 600);
        LinearLayout.LayoutParams wlp = new LinearLayout.LayoutParams(ViewGroup.LayoutParams.WRAP_CONTENT, ViewGroup.LayoutParams.WRAP_CONTENT);
        wlp.leftMargin = PUi.dp(c, 8);
        into.addView(w, wlp);
        return w;
    }

    /** The bottom-right corner's Exit: a frosted pill; it dips under the finger and lifts on focus */
    private static TextView exitButton(Activity a) {
        TextView t = label(a, "✕  Exit", 15, Color.WHITE, 700);
        t.setShadowLayer(0, 0, 0, 0);
        t.setGravity(Gravity.CENTER);
        int h = PUi.dp(a, 18), v = PUi.dp(a, 11);
        t.setPadding(h, v, h, v);
        GradientDrawable shape = PUi.round(0x33FFFFFF, PUi.dp(a, 24), 0x66FFFFFF, PUi.dp(a, 1));
        t.setBackground(PUi.ripple(a, shape));
        t.setFocusable(true);
        t.setClickable(true);
        t.setContentDescription("Exit Console UI");
        t.setOnClickListener(x -> exit(a));
        t.setOnTouchListener((x, e) -> {
            if (!moves(a)) return false;
            if (e.getActionMasked() == android.view.MotionEvent.ACTION_DOWN) x.animate().scaleX(0.94f).scaleY(0.94f).setDuration(Motion.SNAP).setInterpolator(Motion.OUT).start();
            else if (e.getActionMasked() == android.view.MotionEvent.ACTION_UP || e.getActionMasked() == android.view.MotionEvent.ACTION_CANCEL)
                x.animate().scaleX(1f).scaleY(1f).setDuration(Motion.ENTER).setInterpolator(SPRINGY).start();
            return false;
        });
        return t;
    }

    private static FrameLayout.LayoutParams matchParent() { return new FrameLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.MATCH_PARENT); }
}
