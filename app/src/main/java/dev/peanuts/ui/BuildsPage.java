package dev.peanuts.ui;

import static dev.peanuts.ui.AppText.ui;

import android.app.Activity;
import android.app.AlertDialog;
import android.content.Intent;
import android.content.res.ColorStateList;
import android.graphics.Bitmap;
import android.graphics.Color;
import android.view.Gravity;
import android.view.KeyEvent;
import android.view.View;
import android.view.ViewGroup;
import android.widget.Button;
import android.widget.LinearLayout;
import android.widget.ProgressBar;
import android.widget.TextView;
import android.widget.Toast;

import dev.peanuts.app.R;
import dev.peanuts.PeanutsPrefs;
import dev.peanuts.build.BuildHistory;
import dev.peanuts.build.BuildListener;
import dev.peanuts.build.BuildPipeline;
import dev.peanuts.build.BuildQueue;
import dev.peanuts.build.BuildRequest;
import dev.peanuts.build.BuildTime;
import dev.peanuts.build.ModBuildPipeline;

import java.util.ArrayList;
import java.util.Calendar;
import java.util.HashMap;
import java.util.List;
import java.util.Locale;
import java.util.Map;

/**
 * The Builds page: everything about building in one place, in Home's place while it is open (MainActivity.build's hook); Back returns to Home
 * (SettingsPage.onBack). Two tabs, L1 / R1 between them:
 * <ul>
 * <li>Now: the game that builds, its steps with their times and the one it is in turning, its percent and the time left (BuildTime, from this device's
 *     builds), why the queue waits (heat, the battery, a game that runs), Pause, Stop, Go on anyway; then Up next: each waiting game with its place and
 *     time, and A (or a tap) on one for Build next, Move up, Move down, Remove from queue and its game page; Build all and Stop all.</li>
 * <li>History: the builds that ended on this device (BuildHistory), by day, each ready one with its time and each stopped one with why in words and what
 *     helps (Retry or Resume, Free up space, Import again with DLC, Try anyway, Share build log, Dismiss).</li>
 * </ul>
 * Its header has Screens off while something builds, and Settings (the build folder is in Settings › Library). The second screen explains what the focus
 * is on. Ways in: Home's Building tab and a building cover, the bottom screen's A, a build's notification, a game's Build area.
 */
public final class BuildsPage {
    private BuildsPage() {}

    static final String NOW = "now", HISTORY = "history";
    private static boolean open;
    private static String tab = NOW;
    private static String focusOn;   // the game the focus goes to when the page opens (a cover's tap), null: the first
    private static Activity owner;
    private static LinearLayout box;
    private static Runnable observer;
    private static String shownSig;
    private static final List<View> keyed = new ArrayList<>();
    private static final Map<View, Runnable> explains = new HashMap<>();
    private static final Map<String, View> rowOf = new HashMap<>();
    private static final Map<View, Runnable> yOf = new HashMap<>();   // what Y does on a card or row (Stop, Remove from queue)
    private static String expanded;   // the History row that shows its why and its buttons (its record's key)
    private static boolean reveal;    // that row was just opened: scroll its buttons into view once
    // the build that runs: the views that follow it
    private static TextView nowPct, nowLeft, nowWait;
    private static ProgressBar nowBar;
    private static View nowGoOn;
    private static final TextView[] stepRight = new TextView[BuildHistory.STEPS];

    // ---- Ways in and out ----

    /** The Builds page in Home's place: Now, or History when this game's last build stopped; the focus on this game (null: the first) */
    public static void open(Activity a, String titleId) {
        open = true;
        focusOn = titleId;
        tab = NOW;
        if (titleId != null && BuildPipeline.queued(titleId) == null && !runs(titleId)) {
            BuildHistory.Record r = BuildPipeline.history(a).last(titleId);
            if (r != null) tab = HISTORY;
        }
        expanded = null;
        dev.peanuts.app.GamePagePort.showHome(a);
    }

    /** A build's notification opened the app (BuildPipeline.OPEN_BUILDS): the Builds page at its tab (MainActivity.fromIntent's hook) */
    public static void fromIntent(Activity a, Intent i) {
        String t = i == null ? null : i.getStringExtra(BuildPipeline.OPEN_BUILDS);
        if (t == null) return;
        i.removeExtra(BuildPipeline.OPEN_BUILDS);
        open = true;
        tab = HISTORY.equals(t) ? HISTORY : NOW;
        focusOn = null;
        expanded = null;
        a.getWindow().getDecorView().post(() -> dev.peanuts.app.GamePagePort.showHome(a));
    }

    /** Back (SettingsPage.onBack): Home again; false when the page does not show */
    public static boolean onBack(Activity a) {
        if (!open || a != owner || box == null || !box.isAttachedToWindow()) return false;
        close(a);
        return true;
    }

    private static void close(Activity a) {
        open = false;
        if (observer != null) BuildPipeline.unobserve(observer);
        observer = null;
        dev.peanuts.app.GamePagePort.showHome(a);
    }

    /** MainActivity.build's hook: the page into Home's place while it is open; false: Home as before */
    public static boolean lay(Activity a, LinearLayout content) {
        if (!open) return false;
        owner = a;
        box = content;
        BottomScreen.page(a);   // off Home: the second screen explains what the focus is on
        render();
        watch();
        dev.peanuts.ctl.Ctl.screen();
        return true;
    }

    /** Whether the page shows now (the control interface's status file) */
    static boolean showing() { return open && box != null && box.isAttachedToWindow(); }

    /** The tab that shows, null when the page does not (the control interface's status file) */
    static String tabShown() { return showing() ? tab : null; }

    /** The control interface's nav to=builds: the page at a tab (null: Now) */
    static void openTab(Activity a, String t) {
        open = true;
        tab = HISTORY.equals(t) ? HISTORY : NOW;
        focusOn = null;
        expanded = null;
        dev.peanuts.app.GamePagePort.showHome(a);
    }

    private static boolean runs(String titleId) {
        Library l = Library.now();
        return l != null && l.building(titleId) || titleId.equalsIgnoreCase(ModBuildPipeline.runningTitle()) && ModBuildPipeline.running() != 0;
    }

    // ---- Following the builds ----

    private static void watch() {
        if (observer != null) BuildPipeline.unobserve(observer);
        shownSig = sig();
        observer = new Runnable() {
            @Override public void run() {
                if (!showing()) { BuildPipeline.unobserve(this); if (observer == this) observer = null; return; }
                String s = sig();
                if (!s.equals(shownSig)) { shownSig = s; render(); return; }
                live();
            }
        };
        BuildPipeline.observe(observer);
    }

    /** What the page shows, as one string: a change draws it again (the numbers of the build that runs change in place) */
    private static String sig() {
        Activity a = owner;
        if (a == null) return "";
        StringBuilder s = new StringBuilder(tab);
        s.append('|').append(BuildPipeline.running()).append('|').append(ModBuildPipeline.running()).append('|').append(BuildPipeline.stage());
        s.append('|').append(BuildPipeline.held()).append('|').append(BuildPipeline.waitReason()).append('|').append(BuildPipeline.goOnOffered(currentTitle()));
        for (BuildQueue.Item i : BuildPipeline.queue(a).items()) s.append('|').append(i.id).append(i.state);
        BuildHistory h = BuildPipeline.history(a);
        s.append('|').append(h == null ? 0 : h.list().size()).append('|').append(expanded);
        return s.toString();
    }

    private static String currentTitle() {
        BuildQueue q = BuildPipeline.queueNow();
        BuildQueue.Item r = q == null ? null : q.running();
        return r == null ? "" : r.titleId();
    }

    // ---- The page ----

    private static void render() {
        Activity a = owner;
        LinearLayout c = box;
        if (a == null || c == null) return;
        View had = a.getCurrentFocus();
        String keep = null;
        for (Map.Entry<String, View> e : rowOf.entrySet()) if (e.getValue() == had) keep = e.getKey();
        c.removeAllViews();
        keyed.clear();
        explains.clear();
        rowOf.clear();
        yOf.clear();
        nowPct = nowLeft = nowWait = null;
        nowBar = null;
        nowGoOn = null;
        java.util.Arrays.fill(stepRight, null);
        header(a, c);
        tabs(a, c);
        if (NOW.equals(tab)) now(a, c); else history(a, c);
        Haptics.watch(c);
        for (View v : keyed) v.setOnKeyListener(KEYS);
        String target = keep != null ? keep : focusOn;
        focusOn = null;
        c.post(() -> {
            if (c.isInTouchMode()) { explainPage(); return; }
            View t = target == null ? null : rowOf.get(target);
            if (t == null) t = rowOf.get("now");
            if (t == null && !keyed.isEmpty()) t = keyed.get(0);
            if (t != null) t.requestFocus();
            else explainPage();
        });
    }

    /** Back, the title, and the header's buttons: Screens off while something builds or waits, Settings */
    private static void header(Activity a, LinearLayout c) {
        LinearLayout h = PUi.row(a);
        h.setGravity(Gravity.CENTER_VERTICAL);
        h.addView(PUi.back(a, v -> close(a)), new LinearLayout.LayoutParams(PUi.dp(a, 44), PUi.dp(a, 44)));
        TextView t = PUi.text(a, ui(a, R.string.label_builds), 22, R.color.pn_text, 800);
        t.setAccessibilityHeading(true);
        LinearLayout.LayoutParams tl = PUi.weight();
        tl.setMarginStart(PUi.dp(a, 14));
        h.addView(t, tl);
        boolean busy = BuildPipeline.queueing() || ModBuildPipeline.running() != 0;
        if (busy) {
            View off = Library.headerAction(a, R.drawable.ic_screens_off, ui(a, R.string.home_screens_off), ui(a, R.string.build_screens_off_while_a_build_runs), null, Haptics.on(Haptics.Word.CLICK, v -> ScreensOff.show(a)));
            LinearLayout.LayoutParams ol = PUi.wrap();
            ol.setMarginEnd(PUi.dp(a, 12));
            h.addView(off, ol);
        }
        View set = Library.headerAction(a, R.drawable.ic_settings, ui(a, R.string.look_settings), ui(a, R.string.build_settings_the_build_folder_only_while), null,
                Haptics.on(Haptics.Word.CLICK, v -> dev.peanuts.app.GamePagePort.showSettings(a, "Folders")));
        h.addView(set, PUi.wrap());
        PUi.add(c, h, 0);
    }

    /** Now and History, as the app's tabs: the chosen one in the accent over a short bar */
    private static void tabs(Activity a, LinearLayout c) {
        LinearLayout row = PUi.row(a);
        String[] keys = {NOW, HISTORY}, labels = {ui(a, R.string.label_now), ui(a, R.string.build_history)};
        for (int k = 0; k < keys.length; k++) {
            String key = keys[k];
            boolean on = key.equals(tab);
            LinearLayout t = new LinearLayout(a);
            t.setOrientation(LinearLayout.VERTICAL);
            TextView l = PUi.text(a, labels[k], 15, on ? R.color.pn_accent : R.color.pn_text_2, on ? 700 : 600);
            l.setSingleLine(true);
            l.setGravity(Gravity.CENTER);
            l.setPadding(PUi.dp(a, 12), PUi.dp(a, 10), PUi.dp(a, 12), PUi.dp(a, 8));
            t.addView(l);
            View bar = new View(a);
            bar.setBackground(PUi.round(PUi.col(a, R.color.pn_accent), PUi.dp(a, 2), 0, 0));
            bar.setVisibility(on ? View.VISIBLE : View.INVISIBLE);
            LinearLayout.LayoutParams bl = new LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, PUi.dp(a, 3));
            bl.leftMargin = bl.rightMargin = PUi.dp(a, 8);
            t.addView(bar, bl);
            t.setBackground(PUi.ripple(a, PUi.round(Color.TRANSPARENT, PUi.dp(a, 10), 0, 0)));
            t.setClickable(true);
            t.setFocusable(true);
            t.setSelected(on);
            t.setContentDescription(labels[k] + (on ? ui(a, R.string.home_tab_selected) : ui(a, R.string.home_tab)));
            t.setOnClickListener(Haptics.on(Haptics.Word.TICK, v -> { if (!key.equals(tab)) { tab = key; expanded = null; render(); } }));
            row.addView(t, PUi.wrap());
            keyed.add(t);
        }
        android.widget.HorizontalScrollView hs = new android.widget.HorizontalScrollView(a);   // as the app's tabs: each tab as wide as its word
        hs.setHorizontalScrollBarEnabled(false);
        hs.setOverScrollMode(View.OVER_SCROLL_NEVER);
        hs.addView(row);
        PUi.add(c, hs, 6);
    }

    /** L1 / R1: the other tab; Y on the build that runs: Stop; on a waiting game: Remove from queue */
    private static final View.OnKeyListener KEYS = (v, code, ev) -> {
        if (ev.getAction() != KeyEvent.ACTION_DOWN || ev.getRepeatCount() != 0) return false;
        if (code == KeyEvent.KEYCODE_BUTTON_L1 || code == KeyEvent.KEYCODE_BUTTON_R1) {
            Haptics.play(v, Haptics.Word.TICK);
            tab = NOW.equals(tab) ? HISTORY : NOW;
            expanded = null;
            render();
            return true;
        }
        if (code == KeyEvent.KEYCODE_BUTTON_Y) {
            Runnable y = yOf.get(v);
            if (y != null) { Haptics.play(v, Haptics.Word.HEAVY); y.run(); return true; }
        }
        return false;
    };

    // ---- Now ----

    private static void now(Activity a, LinearLayout c) {
        BuildSteps.Now n = BuildSteps.now(a);
        BuildQueue q = BuildPipeline.queue(a);
        List<BuildQueue.Item> waiting = q.waiting();
        if (n != null) running(a, c, n, q);
        else if (BuildPipeline.held() && !waiting.isEmpty()) paused(a, c, waiting.get(0));
        else if (BuildPipeline.waitReason() != null && !waiting.isEmpty()) waits(a, c, waiting.get(0));
        if (!waiting.isEmpty()) upNext(a, c, n, q, waiting);
        if (n == null && waiting.isEmpty()) {
            LinearLayout e = card(a);
            e.addView(PUi.text(a, ui(a, R.string.build_nothing_builds_now), 16, R.color.pn_text, 700));
            PUi.add(e, PUi.small(a, ui(a, R.string.build_a_games_page_builds_it_and)), 4);
            Button all = PUi.button(a, ui(a, R.string.build_build_all), PUi.Kind.TONAL, Haptics.on(Haptics.Word.TICK, v -> Library.buildAll(a)));
            PUi.add(e, all, 12, PUi.wrap());
            keyed.add(all);
            PUi.add(c, e, 14);
            rowOf.put("now", all);
        }
    }

    /** The build that runs: the game, its steps, its percent and time left, why it waits, Pause and Stop */
    private static void running(Activity a, LinearLayout c, BuildSteps.Now n, BuildQueue q) {
        LinearLayout card = card(a);
        LinearLayout top = PUi.row(a);
        top.setGravity(Gravity.CENTER_VERTICAL);
        top.addView(cover(a, n.titleId, n.name, 60));
        LinearLayout col = new LinearLayout(a);
        col.setOrientation(LinearLayout.VERTICAL);
        col.setPadding(PUi.dp(a, 14), 0, 0, 0);
        TextView name = PUi.text(a, n.mods ? ui(a, R.string.build_with_mods, n.name) : n.name, 17, R.color.pn_text, 800);
        name.setMaxLines(2);
        col.addView(name);
        BuildQueue.Item it = n.mods ? null : q.get(n.id);
        String place = it == null ? "" : q.placeText(it);
        String sub = n.mods ? ui(a, R.string.build_made_in_mods_cheats_apart_from) : (place.isEmpty() ? ui(a, R.string.label_building) : place) + (n.companion ? ui(a, R.string.build_the_companion_installs_after_it) : "");
        col.addView(PUi.small(a, sub));
        top.addView(col, PUi.weight());
        card.addView(top);
        nowWait = PUi.text(a, "", 14, R.color.pn_text, 600);
        nowWait.setVisibility(View.GONE);
        PUi.add(card, nowWait, 10);
        nowBar = Strip.card(a);
        nowBar.setMax(100);
        PUi.add(card, nowBar, 12);
        LinearLayout under = PUi.row(a);
        nowPct = PUi.text(a, "", 14, R.color.pn_accent, 700);
        under.addView(nowPct, PUi.weight());
        nowLeft = PUi.small(a, "");
        under.addView(nowLeft, PUi.wrap());
        PUi.add(card, under, 6);
        if (!n.mods) {
            LinearLayout steps = new LinearLayout(a);
            steps.setOrientation(LinearLayout.VERTICAL);
            for (int s = 0; s < BuildHistory.STEPS; s++) if (BuildSteps.runs(n, s)) steps.addView(stepRow(a, n, s));
            PUi.add(card, steps, 10);
        } else PUi.add(card, PUi.small(a, n.detail), 8);
        LinearLayout buttons = PUi.row(a);
        buttons.setGravity(Gravity.CENTER_VERTICAL);
        Button pause = n.mods ? null : PUi.button(a, ui(a, R.string.label_pause), PUi.Kind.TONAL, Haptics.on(Haptics.Word.CLICK, v -> { BuildPipeline.pause(a); Toasts.makeText(a, ui(a, R.string.build_the_build_stops_now_resume_goes), Toast.LENGTH_LONG).show(); }));
        Button stop = PUi.button(a, ui(a, R.string.label_stop), pause == null ? PUi.Kind.TONAL : PUi.Kind.SOFT, v -> stopAsk(a, n));
        if (pause != null) { buttons.addView(pause, PUi.wrap()); keyed.add(pause); }
        LinearLayout.LayoutParams sl = PUi.wrap();
        if (pause != null) sl.setMarginStart(PUi.dp(a, 10));
        buttons.addView(stop, sl);
        keyed.add(stop);
        PUi.add(card, buttons, 14);
        Button goOn = PUi.button(a, ui(a, R.string.home_go_on_anyway), PUi.Kind.TONAL, v -> { Haptics.play(v, Haptics.Word.HEAVY); BuildPipeline.goOnAnyway(a); v.setVisibility(View.GONE); });
        goOn.setVisibility(View.GONE);
        nowGoOn = goOn;
        PUi.add(card, goOn, 10, PUi.wrap());
        keyed.add(goOn);
        card.setFocusable(true);
        card.setClickable(true);
        card.setOnClickListener(Haptics.on(Haptics.Word.CLICK, v -> GameSheet.open(a, n.titleId)));
        yOf.put(card, () -> stopAsk(a, n));
        keyed.add(0, card);
        rowOf.put("now", card);
        rowOf.put(n.titleId.toUpperCase(Locale.ROOT), card);
        PUi.add(c, card, 14);
        explain(card, () -> explainRunning(a));
        live();
    }

    /** One step: done (the app's ready mark and its time), the one it is in (turning, and its own percent), or still to come */
    private static View stepRow(Activity a, BuildSteps.Now n, int s) {
        LinearLayout r = PUi.row(a);
        r.setGravity(Gravity.CENTER_VERTICAL);
        r.setMinimumHeight(PUi.dp(a, 30));
        boolean done = n.stage > s, at = n.stage == s;
        View mark;
        if (done) mark = readyMark(a, 18);
        else if (at) {
            ProgressBar spin = new ProgressBar(a, null, android.R.attr.progressBarStyleSmall);
            spin.setIndeterminate(true);
            spin.setIndeterminateTintList(ColorStateList.valueOf(PUi.col(a, R.color.pn_primary)));
            spin.setImportantForAccessibility(View.IMPORTANT_FOR_ACCESSIBILITY_NO);
            mark = spin;
        } else mark = new View(a);
        r.addView(mark, new LinearLayout.LayoutParams(PUi.dp(a, 18), PUi.dp(a, 18)));
        TextView name = PUi.text(a, BuildSteps.NAMES[s], 14, done || at ? R.color.pn_text : R.color.pn_text_2, at ? 700 : 500);
        name.setSingleLine(true);
        name.setEllipsize(android.text.TextUtils.TruncateAt.END);
        LinearLayout.LayoutParams nl = PUi.weight();
        nl.setMarginStart(PUi.dp(a, 10));
        r.addView(name, nl);
        TextView right = PUi.text(a, "", 13, at ? R.color.pn_accent : R.color.pn_text_2, at ? 700 : 400);
        r.addView(right, PUi.wrap());
        stepRight[s] = right;
        return r;
    }

    /** The app's ready mark: a check in a round leaf circle (as a ready cover's) */
    private static View readyMark(Activity a, int dp) {
        TextView ok = PUi.text(a, "✓", Math.max(9, dp / 2 + 2), R.color.pn_on_leaf, 700);
        ok.setGravity(Gravity.CENTER);
        ok.setIncludeFontPadding(false);
        ok.setBackground(PUi.round(PUi.col(a, R.color.pn_leaf), PUi.dp(a, 999), 0, 0));
        ok.setImportantForAccessibility(View.IMPORTANT_FOR_ACCESSIBILITY_NO);
        return ok;
    }

    /** The numbers of the build that runs, in place: its percent, the time left, each step's time or percent, why it waits */
    private static void live() {
        Activity a = owner;
        if (a == null || nowBar == null) return;
        BuildSteps.Now n = BuildSteps.now(a);
        if (n == null) return;
        nowPct.setText(n.percent + " %");
        Motion.progress(nowBar, Math.max(0, Math.min(100, n.percent)), false);
        nowLeft.setText(n.mods ? "" : BuildTime.leftWords(n.left));
        for (int s = 0; s < BuildHistory.STEPS; s++) {
            TextView t = stepRight[s];
            if (t == null) continue;
            if (s < n.stage) t.setText(BuildSteps.took(n.times[s]));
            else if (s == n.stage) t.setText(n.stagePercent >= 0 ? n.stagePercent + " %" : "");
            else t.setText("");
        }
        boolean hot = BuildPipeline.goOnOffered(n.titleId);
        String paused = hot ? "Waiting: the phone is hot. It goes on from where it stopped when it has cooled down. If it does not feel hot, tap Go on anyway." : null;
        if (nowWait != null) { nowWait.setText(paused); nowWait.setVisibility(paused == null ? View.GONE : View.VISIBLE); }
        if (nowGoOn != null) nowGoOn.setVisibility(hot ? View.VISIBLE : View.GONE);
    }

    private static void stopAsk(Activity a, BuildSteps.Now n) {
        PUi.confirmDanger(a, ui(a, R.string.home_stop_the_build), ui(a, R.string.home_the_build_of_stops_what_it, n.name), ui(a, R.string.label_stop), () -> {
            Haptics.play(a.getWindow().getDecorView(), Haptics.Word.CLICK);
            if (n.mods) ModBuildPipeline.cancel(a); else BuildPipeline.cancel(a);
        });
    }

    /** The queue is paused: who goes on first, Resume and Stop all */
    private static void paused(Activity a, LinearLayout c, BuildQueue.Item first) {
        LinearLayout card = card(a);
        card.addView(PUi.text(a, ui(a, R.string.build_the_build_queue_is_paused), 16, R.color.pn_text, 700));
        PUi.add(card, PUi.small(a, ui(a, R.string.build_resume_goes_on_with_where_it, first.name())), 4);
        LinearLayout b = PUi.row(a);
        Button go = PUi.button(a, ui(a, R.string.label_resume), PUi.Kind.TONAL, v -> { Haptics.play(v, Haptics.Word.HEAVY); BuildPipeline.release(a); });
        b.addView(go, PUi.wrap());
        Button stop = PUi.button(a, ui(a, R.string.build_stop_all), PUi.Kind.SOFT, v -> stopAllAsk(a));
        LinearLayout.LayoutParams sl = PUi.wrap();
        sl.setMarginStart(PUi.dp(a, 10));
        b.addView(stop, sl);
        PUi.add(card, b, 12);
        keyed.add(go);
        keyed.add(stop);
        rowOf.put("now", go);
        PUi.add(c, card, 14);
        explain(card, () -> show(a, start("paused", "pause", ui(a, R.string.build_the_build_queue_is_paused), ui(a, R.string.build_nothing_starts_until_resume_goes_on, first.name()), null),
                keys(new String[] {"A", ui(a, R.string.label_resume)}, new String[] {"B", ui(a, R.string.look_home_short)})));
    }

    /** The queue waits before its next game: why, in words, and that it goes on by itself (Go on anyway for heat) */
    private static void waits(Activity a, LinearLayout c, BuildQueue.Item next) {
        String w = BuildPipeline.waitReason();
        LinearLayout card = card(a);
        card.addView(PUi.text(a, BuildQueue.WAIT_HEAT.equals(w) ? ui(a, R.string.build_waiting_the_phone_is_hot) : BuildQueue.WAIT_BATTERY.equals(w) ? ui(a, R.string.build_waiting_the_battery_is_low)
                : BuildQueue.WAIT_GAME.equals(w) ? ui(a, R.string.build_waiting_a_game_is_running) : BuildQueue.WAIT_CHARGER.equals(w) ? ui(a, R.string.build_waiting_for_the_charger)
                : BuildQueue.WAIT_NIGHT.equals(w) ? ui(a, R.string.build_waiting_for_the_night) : ui(a, R.string.build_waiting), 16, R.color.pn_text, 700));
        PUi.add(card, PUi.small(a, BuildQueue.waitText(w)), 4);
        PUi.add(card, PUi.small(a, ui(a, R.string.build_builds_next, next.name())), 4);
        View first;
        if (BuildQueue.WAIT_HEAT.equals(w)) {
            Button go = PUi.button(a, ui(a, R.string.home_go_on_anyway), PUi.Kind.TONAL, v -> { Haptics.play(v, Haptics.Word.HEAVY); BuildPipeline.goOnAnyway(a); });
            PUi.add(card, go, 12, PUi.wrap());
            keyed.add(go);
            first = go;
        } else if (BuildQueue.WAIT_CHARGER.equals(w) || BuildQueue.WAIT_NIGHT.equals(w)) {   // the player's own wait: where to turn it off
            Button set = PUi.button(a, ui(a, R.string.look_settings), PUi.Kind.TONAL, Haptics.on(Haptics.Word.CLICK, v -> dev.peanuts.app.GamePagePort.showSettings(a, "Builds")));
            PUi.add(card, set, 12, PUi.wrap());
            keyed.add(set);
            first = set;
        } else {
            card.setFocusable(true);
            keyed.add(card);
            first = card;
        }
        rowOf.put("now", first);
        PUi.add(c, card, 14);
        explain(card, () -> show(a, start("wait", "hourglass", ui(a, R.string.build_waiting), BuildQueue.waitText(w), null), keys(new String[] {"B", ui(a, R.string.look_home_short)})));
    }

    /** The games that wait, in their order: each with its place and time; A or a tap: Build next, Move up, Move down, Remove from queue, Game page */
    private static void upNext(Activity a, LinearLayout c, BuildSteps.Now n, BuildQueue q, List<BuildQueue.Item> waiting) {
        LinearLayout card = card(a);
        LinearLayout head = PUi.row(a);
        head.setGravity(Gravity.CENTER_VERTICAL);
        head.addView(PUi.text(a, ui(a, R.string.build_up_next), 16, R.color.pn_text, 700), PUi.weight());
        long wait = BuildQueue.startsIn(BuildPipeline.waitReason(), java.util.Calendar.getInstance());   // a queue that waits for the night starts then, not now
        long total = (n == null || n.left < 0 ? 0 : n.left) + Math.max(0, wait);
        List<Long> each = new ArrayList<>();
        for (BuildQueue.Item i : waiting) { long t = estimate(a, i).total; each.add(t); total += t; }
        if (wait >= 0) head.addView(PUi.small(a, ui(a, R.string.build_all_done_at_about, android.text.format.DateFormat.getTimeFormat(a).format(new java.util.Date(System.currentTimeMillis() + total)))), PUi.wrap());
        card.addView(head);
        for (int k = 0; k < waiting.size(); k++) {
            BuildQueue.Item i = waiting.get(k);
            LinearLayout r = PUi.row(a);
            r.setGravity(Gravity.CENTER_VERTICAL);
            r.setMinimumHeight(PUi.dp(a, 56));
            r.setPadding(PUi.dp(a, 6), PUi.dp(a, 6), PUi.dp(a, 6), PUi.dp(a, 6));
            r.setBackground(PUi.ripple(a, PUi.round(Color.TRANSPARENT, PUi.dp(a, 14), 0, 0)));
            r.addView(cover(a, i.titleId(), i.name(), 44));
            LinearLayout col = new LinearLayout(a);
            col.setOrientation(LinearLayout.VERTICAL);
            col.setPadding(PUi.dp(a, 12), 0, PUi.dp(a, 8), 0);
            TextView name = PUi.text(a, i.name(), 15, R.color.pn_text, 600);
            name.setSingleLine(true);
            name.setEllipsize(android.text.TextUtils.TruncateAt.END);
            col.addView(name);
            String place = q.placeText(i);
            col.addView(PUi.small(a, (place.isEmpty() ? ui(a, R.string.build_waits) : place) + ", " + aboutShort(each.get(k))));
            r.addView(col, PUi.weight());
            moreMark(a, r);
            r.setFocusable(true);
            r.setClickable(true);
            r.setContentDescription(ui(a, R.string.build_build_next_move_or_remove, i.name(), (place.isEmpty() ? "waits" : place)));
            r.setOnClickListener(Haptics.on(Haptics.Word.CLICK, v -> menu(a, q, i)));
            r.setOnLongClickListener(v -> { menu(a, q, i); return true; });
            yOf.put(r, () -> removeAsk(a, i));
            keyed.add(r);
            rowOf.put(i.titleId().toUpperCase(Locale.ROOT), r);
            PUi.add(card, r, k == 0 ? 8 : 2);
            String before = k == 0 ? (n != null ? n.name : null) : waiting.get(k - 1).name();
            long t = each.get(k);
            explain(r, () -> show(a, start("queue:" + i.id, "hourglass", i.name(), ui(a, R.string.build_it_takes_build_next_puts_it, (before == null ? ui(a, R.string.build_it_builds_first) : ui(a, R.string.game_it_builds_after, before)), BuildTime.about(t).toLowerCase(Locale.ROOT)), place.isEmpty() ? null : ui(a, R.string.build_queued, place)),
                    keys(new String[] {"A", ui(a, R.string.build_build_next_move_or_remove_2)}, new String[] {"Y", ui(a, R.string.label_remove_from_queue)}, new String[] {"B", ui(a, R.string.look_home_short)}, new String[] {"L", ""}, new String[] {"R", ui(a, R.string.build_tabs)})));
        }
        LinearLayout foot = PUi.row(a);
        Button all = PUi.button(a, ui(a, R.string.build_build_all), PUi.Kind.QUIET, Haptics.on(Haptics.Word.TICK, v -> Library.buildAll(a)));
        foot.addView(all, PUi.wrap());
        Button stopAll = PUi.button(a, ui(a, R.string.build_stop_all), PUi.Kind.QUIET, v -> stopAllAsk(a));
        LinearLayout.LayoutParams sl = PUi.wrap();
        sl.setMarginStart(PUi.dp(a, 12));
        foot.addView(stopAll, sl);
        keyed.add(all);
        keyed.add(stopAll);
        PUi.add(card, foot, 8);
        PUi.add(c, card, 14);
    }

    /** "about 9 min", "about 1 hour 20 minutes" */
    private static String aboutShort(long ms) {
        long min = Math.max(1, Math.round(ms / 60_000.0));
        return min < 60 ? "about " + min + " min" : BuildTime.about(ms).replace("About ", "about ");
    }

    /** A waiting game's menu: Build next, Move up, Move down, Remove from queue, its game page (only what it can do now) */
    private static void menu(Activity a, BuildQueue q, BuildQueue.Item i) {
        List<BuildQueue.Item> w = q.waiting();
        int at = -1;
        for (int k = 0; k < w.size(); k++) if (w.get(k).id == i.id) at = k;
        List<String> labels = new ArrayList<>();
        List<Runnable> acts = new ArrayList<>();
        if (at > 0) { labels.add(ui(a, R.string.build_build_next)); acts.add(() -> BuildPipeline.first(a, i.id)); }
        if (at > 1) { labels.add(ui(a, R.string.build_move_up)); acts.add(() -> BuildPipeline.move(a, i.id, -1)); }   // second in line: Build next is the same move
        if (at >= 0 && at < w.size() - 1) { labels.add(ui(a, R.string.build_move_down)); acts.add(() -> BuildPipeline.move(a, i.id, 1)); }
        labels.add(ui(a, R.string.label_remove_from_queue));
        acts.add(() -> removeAsk(a, i));
        labels.add(ui(a, R.string.label_game_page));
        acts.add(() -> GameSheet.open(a, i.titleId()));
        focusOn = i.titleId().toUpperCase(Locale.ROOT);
        AlertDialog d = new Sheet(a).setTitle(i.name()).setItems(labels.toArray(new String[0]), (x, k) -> {
            Haptics.play(a.getWindow().getDecorView(), Haptics.Word.TICK);
            acts.get(k).run();
        }).setNegativeButton(ui(a, R.string.look_close), null).create();
        Feel.dialog(d);
        d.show();
    }

    private static void removeAsk(Activity a, BuildQueue.Item i) {
        PUi.confirmDanger(a, ui(a, R.string.home_remove_from_the_queue), ui(a, R.string.home_leaves_the_build_queue_and_is, i.name()), ui(a, R.string.cheats_remove), () -> {
            boolean ok = BuildPipeline.remove(a, i.id);
            Haptics.play(a.getWindow().getDecorView(), ok ? Haptics.Word.CLICK : Haptics.Word.REJECT);
            if (!ok) Toasts.makeText(a, ui(a, R.string.home_is_being_built_now, i.name()), Toast.LENGTH_LONG).show();
        });
    }

    private static void stopAllAsk(Activity a) {
        BuildQueue q = BuildPipeline.queue(a);
        BuildQueue.Item r = q.running();
        List<BuildQueue.Item> w = q.waiting();
        String now = r != null ? ui(a, R.string.build_the_build_of_stops_and, r.name()) : "";
        String rest = w.size() == 1 ? ui(a, R.string.build_leaves_the_queue, w.get(0).name()) : ui(a, R.string.build_waiting_games_leave_the_queue, w.size());
        PUi.confirmDanger(a, ui(a, R.string.build_stop_the_build_queue), now + rest + ui(a, R.string.build_what_is_built_so_far_is), ui(a, R.string.build_stop_all), () -> {
            Haptics.play(a.getWindow().getDecorView(), Haptics.Word.CLICK);
            BuildPipeline.cancelAll(a);
        });
    }

    /** How long a waiting game's build takes here, by its request */
    private static BuildTime.Estimate estimate(Activity a, BuildQueue.Item i) {
        BuildRequest r = i.request;
        return BuildSteps.estimate(a, i.titleId(), r.needsImport() ? BuildPipeline.importBytes(r) : 0, r.companionPackage != null);
    }

    // ---- History ----

    private static void history(Activity a, LinearLayout c) {
        BuildHistory h = BuildPipeline.history(a);
        List<BuildHistory.Record> list = h == null ? new ArrayList<>() : h.list();
        if (list.isEmpty()) {
            LinearLayout e = card(a);
            e.addView(PUi.text(a, ui(a, R.string.build_no_builds_yet), 16, R.color.pn_text, 700));
            PUi.add(e, PUi.small(a, ui(a, R.string.build_the_builds_that_end_on_this)), 4);
            e.setFocusable(true);
            keyed.add(e);
            PUi.add(c, e, 14);
            return;
        }
        String day = null;
        LinearLayout group = null;
        for (int k = 0; k < list.size(); k++) {
            BuildHistory.Record r = list.get(k);
            String d = dayWords(a, r.ended);
            if (!d.equals(day)) {
                day = d;
                int ready = 0, all = 0;
                for (BuildHistory.Record x : list) if (dayWords(a, x.ended).equals(d)) { all++; if (x.ready() || x.companionOnly()) ready++; }   // a game that plays without its companion is ready
                LinearLayout gh = PUi.row(a);
                gh.setGravity(Gravity.BOTTOM);
                gh.addView(PUi.section(a, d), PUi.weight());
                gh.addView(PUi.small(a, all == 1 ? (ready == 1 ? ui(a, R.string.label_ready) : ui(a, R.string.build_stopped)) : ui(a, R.string.build_of_ready, ready, all)), PUi.wrap());
                PUi.add(c, gh, k == 0 ? 14 : 18);
                group = PUi.add(c, PUi.listCard(a), 6);
            }
            group.addView(historyRow(a, r));
        }
    }

    /** "Today", "Yesterday", the weekday this week, else the date */
    private static String dayWords(Activity a, long t) {
        Calendar now = Calendar.getInstance(), then = Calendar.getInstance();
        then.setTimeInMillis(t);
        int days = (int) Math.round((startOfDay(now) - startOfDay(then)) / 86_400_000.0);
        if (days <= 0) return ui(a, R.string.build_today);
        if (days == 1) return ui(a, R.string.build_yesterday);
        if (days < 7) return then.getDisplayName(Calendar.DAY_OF_WEEK, Calendar.LONG, Locale.getDefault());
        return android.text.format.DateFormat.getMediumDateFormat(a).format(new java.util.Date(t));
    }

    private static long startOfDay(Calendar c) {
        Calendar x = (Calendar) c.clone();
        x.set(Calendar.HOUR_OF_DAY, 0); x.set(Calendar.MINUTE, 0); x.set(Calendar.SECOND, 0); x.set(Calendar.MILLISECOND, 0);
        return x.getTimeInMillis();
    }

    /** One build that ended: the game, ready with its time or stopped with why; a stopped one opens to say what helps */
    private static View historyRow(Activity a, BuildHistory.Record r) {
        String key = r.id + ":" + r.ended;
        boolean open = key.equals(expanded);
        LinearLayout box = new LinearLayout(a);
        box.setOrientation(LinearLayout.VERTICAL);
        LinearLayout row = PUi.row(a);
        row.setGravity(Gravity.CENTER_VERTICAL);
        row.setMinimumHeight(PUi.dp(a, 60));
        row.setPadding(PUi.dp(a, 10), PUi.dp(a, 8), PUi.dp(a, 12), PUi.dp(a, 8));
        row.setBackground(PUi.ripple(a, PUi.round(open ? PUi.col(a, R.color.pn_tint) : Color.TRANSPARENT, PUi.dp(a, 14), 0, 0)));
        row.addView(cover(a, r.titleId, r.name(), 42));
        LinearLayout col = new LinearLayout(a);
        col.setOrientation(LinearLayout.VERTICAL);
        col.setPadding(PUi.dp(a, 12), 0, PUi.dp(a, 8), 0);
        TextView name = PUi.text(a, r.mods ? ui(a, R.string.build_with_mods, r.name()) : r.name(), 15, R.color.pn_text, 600);
        name.setSingleLine(true);
        name.setEllipsize(android.text.TextUtils.TruncateAt.END);
        col.addView(name);
        long took = r.ended - r.started;
        String line = r.ready() ? (took > 0 && r.started > 0 ? ui(a, R.string.build_ready_in, BuildTime.about(took).replace("About ", "about ")) : ui(a, R.string.label_ready))
                : r.companionOnly() ? ui(a, R.string.build_ready_without_its_companion) : BuildSteps.shortCause(r.code);
        LinearLayout status = PUi.row(a);
        status.setGravity(Gravity.CENTER_VERTICAL);
        if (r.ready() || r.companionOnly()) {
            status.addView(readyMark(a, 16), new LinearLayout.LayoutParams(PUi.dp(a, 16), PUi.dp(a, 16)));
            TextView t = PUi.text(a, line, 13, r.ready() ? R.color.pn_leaf : R.color.pn_text_2, 600);
            LinearLayout.LayoutParams tl = PUi.wrap();
            tl.setMarginStart(PUi.dp(a, 6));
            status.addView(t, tl);
        } else status.addView(PUi.text(a, line, 13, r.cancelled() ? R.color.pn_text_2 : R.color.pn_danger, 600));
        col.addView(status);
        row.addView(col, PUi.weight());
        row.addView(PUi.small(a, android.text.format.DateFormat.getTimeFormat(a).format(new java.util.Date(r.ended))), PUi.wrap());
        row.setFocusable(true);
        row.setClickable(true);
        row.setContentDescription(r.name() + ", " + line);
        LibraryScanner.Title t = GameSheet.titleOf(r.titleId);
        row.setOnClickListener(Haptics.on(Haptics.Word.TICK, v -> {
            if (r.ready()) { GameSheet.open(a, r.titleId); return; }
            expanded = open ? null : key;
            reveal = !open;
            focusOn = key;
            render();
        }));
        keyed.add(row);
        rowOf.put(key, row);
        if (focusOn != null && focusOn.equalsIgnoreCase(r.titleId) && !rowOf.containsKey(r.titleId.toUpperCase(Locale.ROOT))) rowOf.put(r.titleId.toUpperCase(Locale.ROOT), row);
        box.addView(row);
        explain(row, () -> show(a, start("history:" + key, r.ready() ? "check" : "warning", r.name(), r.ready() ? line + "." : BuildSteps.cause(r.code, r.message),
                null), keys(new String[] {"A", r.ready() ? ui(a, R.string.label_game_page) : open ? ui(a, R.string.look_close) : ui(a, R.string.build_what_helps)}, new String[] {"B", ui(a, R.string.look_home_short)}, new String[] {"L", ""}, new String[] {"R", ui(a, R.string.build_tabs)})));
        if (open) {
            LinearLayout more = new LinearLayout(a);
            more.setOrientation(LinearLayout.VERTICAL);
            more.setPadding(PUi.dp(a, 14), PUi.dp(a, 2), PUi.dp(a, 14), PUi.dp(a, 12));
            more.addView(PUi.body(a, BuildSteps.cause(r.code, r.message)));
            LinearLayout acts = new LinearLayout(a);
            acts.setOrientation(LinearLayout.VERTICAL);
            stopActions(a, acts, r, t, false);
            PUi.add(more, acts, 10);
            box.addView(more);
            if (reveal) {   // just opened: its why and its buttons into view
                reveal = false;
                more.post(() -> more.requestRectangleOnScreen(new android.graphics.Rect(0, 0, more.getWidth(), more.getHeight()), false));
            }
        }
        return box;
    }

    /**
     * What helps after a build stopped, by why (as the build card's buttons were): Resume after a stop by the player or a build that made no progress; Free up
     * space and Retry after a full storage; Allow build kit downloads (or Try again) and Use a kit file… for a missing build kit;
     * Import again with DLC, Add a DLC folder or the game page, and Try anyway, when its shaders need DLC; the game page
     * for a file that is gone, damaged or of an untested version; Retry otherwise. Then Share build log, and outside the game's page its page and Dismiss.
     * inArea: the game's own Build area (no game page button, no Dismiss)
     */
    static void stopActions(Activity a, LinearLayout into, BuildHistory.Record r, LibraryScanner.Title t, boolean inArea) {
        Library lib = Library.now();
        List<View> main = new ArrayList<>();
        boolean pageThere = false;
        String code = r.code == null ? "" : r.code;
        boolean nup = t != null && t.base != null && t.base.canReimport();
        if (t != null && lib != null && !r.mods) switch (code) {
            case BuildListener.CANCELLED:
            case BuildListener.STALLED:
                main.add(PUi.button(a, ui(a, R.string.label_resume), PUi.Kind.TONAL, v -> lib.resumeBuild(t)));
                break;
            case BuildListener.OUT_OF_SPACE:
                main.add(PUi.button(a, ui(a, R.string.setting_library_free_up_space_title), PUi.Kind.TONAL, v -> {
                    Haptics.play(v, Haptics.Word.CLICK);
                    try { a.startActivity(new Intent(android.provider.Settings.ACTION_INTERNAL_STORAGE_SETTINGS)); }
                    catch (RuntimeException e) { Toasts.makeText(a, ui(a, R.string.home_open_settings_library_storage_to_free), Toast.LENGTH_LONG).show(); }
                }));
                main.add(PUi.button(a, ui(a, R.string.home_retry), PUi.Kind.TONAL, v -> lib.resumeBuild(t)));
                break;
            case BuildListener.ADDON_MISSING:
                if (nup && PeanutsPrefs.addonDirs(a).isEmpty() && !GameSheet.dlcFound(t))
                    main.add(PUi.button(a, ui(a, R.string.home_add_a_dlc_folder), PUi.Kind.TONAL, Haptics.on(Haptics.Word.TICK, v -> LibraryFolders.pick(a, dev.peanuts.folders.FolderKinds.ADDONS, false))));
                else if (nup && GameSheet.dlcFound(t))
                    main.add(PUi.button(a, ui(a, R.string.home_import_again_with_dlc), PUi.Kind.TONAL, Haptics.on(Haptics.Word.TICK, v -> GameSheet.importAgain(a, lib, t, CompanionPort.forTitle(Library.catalogNow(), t.titleId), null))));
                else if (!inArea) { main.add(PUi.button(a, ui(a, R.string.home_open_the_game_page), PUi.Kind.TONAL, Haptics.on(Haptics.Word.CLICK, v -> GameSheet.open(a, t.titleId)))); pageThere = true; }
                main.add(PUi.button(a, ui(a, R.string.home_try_anyway), PUi.Kind.SOFT, v -> PUi.confirmDanger(a, ui(a, R.string.home_try_anyway_2), ui(a, R.string.home_this_builds_without_the_shaders_that, t.name), ui(a, R.string.home_try_anyway), () -> lib.tryAnyway(t))));
                break;
            case BuildListener.NO_KIT:   // the build card's buttons: the stop's notification opens this page
                for (View k : Library.kitButtons(a, () -> lib.resumeBuild(t), t.titleId)) main.add(k);
                break;
            case BuildListener.FILE_MISSING:
            case BuildListener.FILE_DAMAGED:
            case BuildListener.WRONG_VERSION:
            case BuildListener.INVALID_DUMP:
            case BuildListener.VERSION_UNPLAYABLE:   // PEANUTS: not Retry, which would resume the job and stop the same way (#2184)
                if (!inArea) { main.add(PUi.button(a, ui(a, R.string.home_open_the_game_page), PUi.Kind.TONAL, Haptics.on(Haptics.Word.CLICK, v -> GameSheet.open(a, t.titleId)))); pageThere = true; }
                break;
            default:
                main.add(PUi.button(a, ui(a, R.string.home_retry), PUi.Kind.TONAL, Haptics.on(Haptics.Word.CLICK, v -> lib.resumeBuild(t))));
        }
        if (!main.isEmpty()) {
            LinearLayout row = PUi.row(a);
            row.setGravity(Gravity.CENTER_VERTICAL);
            for (int k = 0; k < main.size(); k++) {
                LinearLayout.LayoutParams lp = PUi.wrap();
                if (k > 0) lp.setMarginStart(PUi.dp(a, 10));
                row.addView(main.get(k), lp);
                if (!inArea) keyed.add(main.get(k));
            }
            into.addView(row);
        }
        LinearLayout quiet = PUi.row(a);
        quiet.setGravity(Gravity.CENTER_VERTICAL);
        List<View> q = new ArrayList<>();
        q.add(PUi.button(a, ui(a, R.string.build_share_build_log), PUi.Kind.QUIET, Haptics.on(Haptics.Word.TICK, v -> BuildLogUi.shareLog(a, r.titleId, r.name(), null, null))));
        if (!inArea && t != null && !pageThere) q.add(PUi.button(a, ui(a, R.string.label_game_page), PUi.Kind.QUIET, Haptics.on(Haptics.Word.CLICK, v -> GameSheet.open(a, r.titleId))));
        if (!inArea) q.add(PUi.button(a, ui(a, R.string.home_dismiss), PUi.Kind.QUIET, Haptics.on(Haptics.Word.TICK, v -> { expanded = null; BuildPipeline.dismiss(a, r); })));
        for (int k = 0; k < q.size(); k++) {
            LinearLayout.LayoutParams lp = PUi.wrap();
            if (k > 0) lp.setMarginStart(PUi.dp(a, 12));
            quiet.addView(q.get(k), lp);
            if (!inArea) keyed.add(q.get(k));
        }
        PUi.add(into, quiet, main.isEmpty() ? 0 : 6);
    }

    // ---- Pieces ----

    private static LinearLayout card(Activity a) {
        LinearLayout c = PUi.card(a);
        int p = PUi.dp(a, 16);
        c.setPadding(p, p, p, p);
        return c;
    }

    /** A game's cover at this size: the library's icon once it has it, its letter before */
    private static View cover(Activity a, String titleId, String name, int dp) {
        TextView tile = PUi.tile(a, name, dp);
        Bitmap b = Library.iconNow(titleId);
        if (b != null) PUi.tileIcon(tile, b);
        tile.setImportantForAccessibility(View.IMPORTANT_FOR_ACCESSIBILITY_NO);
        return tile;
    }

    /** The ⋯ at the end of a waiting game's row (its menu: the row's own tap) */
    private static void moreMark(Activity a, LinearLayout row) {
        android.widget.ImageView m = new android.widget.ImageView(a);
        m.setImageDrawable(PUi.icon(a, R.drawable.ic_more, R.color.pn_text_2));
        m.setImportantForAccessibility(View.IMPORTANT_FOR_ACCESSIBILITY_NO);
        row.addView(m, new LinearLayout.LayoutParams(PUi.dp(a, 22), PUi.dp(a, 22)));
    }

    // ---- The second screen ----

    private static void explain(View v, Runnable r) {
        explains.put(v, r);
        View.OnFocusChangeListener was = v.getOnFocusChangeListener();
        v.setOnFocusChangeListener((x, f) -> { if (was != null) was.onFocusChange(x, f); if (f) r.run(); });
        v.setOnTouchListener((x, ev) -> { if (ev.getActionMasked() == android.view.MotionEvent.ACTION_UP) r.run(); return false; });
    }

    /** The page itself: what builds, what waits, what History holds */
    private static void explainPage() {
        Activity a = owner;
        if (a == null) return;
        BuildSteps.Now n = BuildSteps.now(a);
        int waiting = BuildPipeline.queue(a).waiting().size();
        String text = n != null ? n.name + " builds now" + (waiting == 0 ? "." : waiting == 1 ? ", and 1 game waits." : ", and " + waiting + " games wait.")
                : waiting > 0 ? waiting + (waiting == 1 ? " game waits." : " games wait.") : "Nothing builds now. History shows the builds that ended.";
        show(a, start("page", "build", "Builds", text, null), keys(new String[] {"B", "Home"}, new String[] {"L", ""}, new String[] {"R", "Tabs"}));
    }

    private static void explainRunning(Activity a) {
        BuildSteps.Now n = BuildSteps.now(a);
        if (n == null) { explainPage(); return; }
        String step = n.stage >= 0 ? BuildSteps.NAMES[n.stage] : ui(a, R.string.game_starting);
        String left = BuildTime.leftWords(n.left);
        BottomScreen.Explain e = start("running", "build", n.mods ? ui(a, R.string.build_with_mods, n.name) : n.name, n.mods ? n.detail
                : step + (n.stagePercent >= 0 ? ui(a, R.string.build_of_this_step, n.stagePercent) : "") + ". " + (left.isEmpty() ? "" : left + ". ")
                + ui(a, R.string.build_before_each_game_the_queue_waits), n.percent + " %");
        show(a, e, keys(new String[] {"A", ui(a, R.string.label_game_page)}, new String[] {"Y", ui(a, R.string.label_stop)}, new String[] {"B", ui(a, R.string.look_home_short)}, new String[] {"L", ""}, new String[] {"R", ui(a, R.string.build_tabs)}));
    }

    private static BottomScreen.Explain start(Object key, String icon, String title, String text, CharSequence value) {
        BottomScreen.Explain e = new BottomScreen.Explain();
        e.key = "builds:" + key;
        e.icon = icon;
        e.title = title;
        e.place = NOW.equals(tab) ? "Builds, now" : "Builds, history";
        e.text = text == null ? "" : text;
        e.value = value;
        return e;
    }

    private static List<String[]> keys(String[]... k) {
        List<String[]> out = new ArrayList<>();
        for (String[] x : k) if (x != null) out.add(x);
        return out;
    }

    private static void show(Activity a, BottomScreen.Explain e, List<String[]> keys) {
        e.keys = keys;
        BottomScreen.explain(a, e);
    }
}
