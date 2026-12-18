package dev.peanuts.ui;

import static dev.peanuts.ui.AppText.ui;

import android.app.Activity;
import android.content.ClipData;
import android.content.ClipboardManager;
import android.content.Intent;
import android.graphics.Bitmap;
import android.graphics.BitmapFactory;
import android.graphics.Insets;
import android.graphics.Outline;
import android.os.Bundle;
import android.text.TextUtils;
import android.util.Log;
import android.view.Gravity;
import android.view.KeyEvent;
import android.view.View;
import android.view.ViewGroup;
import android.view.ViewOutlineProvider;
import android.view.WindowInsets;
import android.widget.Button;
import android.widget.FrameLayout;
import android.widget.ImageView;
import android.widget.LinearLayout;
import android.widget.ScrollView;
import android.widget.TextView;
import android.widget.Toast;

import java.io.File;
import java.lang.ref.WeakReference;
import java.util.ArrayList;
import java.util.List;
import java.util.Locale;

import dev.peanuts.app.PeanutBackgroundView;
import dev.peanuts.app.R;
import dev.peanuts.build.KitNotes;
import dev.peanuts.build.Kits;
import dev.peanuts.build.ModKits;
import dev.peanuts.local.LdnGames;

/**
 * A game of Settings › About › Games as a page of its own: everything a player wants to know before they dump it, from what the app carries (no network).
 * <ul>
 * <li>At the left (a phone: at the top): the cover the library shows or the game's letter, its name, the versions this app builds and its title ID, whether it
 *     is in the library and in which state (Home's words), and one button: Open game page for a game in the library, else Add game files (Settings › Library's
 *     Add folder sheet).</li>
 * <li>At the right (a phone: below), each section only when it has something to say: What you need (the base game, the update, DLC, the player's own files),
 *     How it runs (the build kit's own sentence, its newest version, what the profile says of Android and memory), Supported (companion, Play together, mod
 *     kits, cheats, Link Play, the frame rate, Display Fill, game options), Known issues (the build kit's known rows, Kits.known, and the reports on
 *     GitHub), Changelog (the build kit's versions, as the game page's What's new draws them) and Brought by.</li>
 * </ul>
 * On a device with a second screen, that screen explains the section the focus is on, What you need first, with the keys while a controller is connected: A
 * the button, X copies the title ID, B back.
 */
public final class GameCatalogPage extends Activity {
    private static final String TAG = "peanuts", ID = "title_id";
    private static WeakReference<Activity> owner = new WeakReference<>(null);   // Settings' activity: the game page and the folder picker open there

    static void open(Activity a, String titleId) {
        owner = new WeakReference<>(a);
        a.startActivity(new Intent(a, GameCatalogPage.class).putExtra(ID, titleId));
    }

    private GameCatalog.Entry game;
    private LibraryScanner.Title mine;   // the scan's title (its files), null for a game only in upstream's list
    private String state;                // Home's state of the game, null when it is not in the library
    private String primaryWord = "";
    private Runnable primary;
    private Button primaryButton;
    private boolean aPressed;   // A went down here with nothing in focus: its release presses the button (the release of the A that opened the page does not)
    private final List<Section> sections = new ArrayList<>();

    /** A section: its label, its rows ({title, line}) for the second screen too, and the card that shows them */
    private static final class Section {
        final String label;
        final List<CharSequence[]> rows = new ArrayList<>();
        View card;
        Section(String label) { this.label = label; }
        Section row(CharSequence title, CharSequence line) { rows.add(new CharSequence[] {title, line}); return this; }
    }

    @Override protected void onCreate(Bundle saved) {
        super.onCreate(saved);
        game = GameCatalog.of(this, getIntent().getStringExtra(ID));
        if (game == null) { finish(); return; }
        getWindow().setDecorFitsSystemWindows(false);
        FrameLayout frame = new FrameLayout(this);
        frame.setBackgroundColor(PUi.col(this, R.color.pn_bg));
        setContentView(frame);
        try { build(frame); }
        catch (RuntimeException | LinkageError e) {   // a page of reading: nothing in it may close the app
            Log.e(TAG, "games: the page of " + game.titleId + " did not open", e);
            finish();
            return;
        }
        try {   // a controller: Settings' focus frame (PadFocus, package-private)
            java.lang.reflect.Method m = Class.forName("dev.peanuts.app.PadFocus").getDeclaredMethod("watch", android.view.Window.class);
            m.setAccessible(true);
            m.invoke(null, getWindow());
        } catch (ReflectiveOperationException | RuntimeException e) { Log.w(TAG, "focus frame: " + e); }
    }

    @Override protected void onStart() {
        super.onStart();
        if (game != null) explain(null, primaryWord);
    }

    @Override protected void onStop() {
        BottomScreen.pageExplain(null);
        super.onStop();
    }

    @Override public boolean onKeyUp(int code, KeyEvent e) {
        if (code == KeyEvent.KEYCODE_BUTTON_B) { finish(); return true; }
        if (code == KeyEvent.KEYCODE_BUTTON_X) { copyId(); return true; }
        if (code == KeyEvent.KEYCODE_BUTTON_A && aPressed) { aPressed = false; if (primaryButton != null) primaryButton.performClick(); return true; }
        return super.onKeyUp(code, e);
    }

    /**
     * X acts when it comes up. A with nothing in focus is the button the second screen names for it: the page opens in touch mode with no focus (AYN Thor),
     * where A's fallback (the D-pad's centre) only left touch mode and the first A was lost
     */
    @Override public boolean onKeyDown(int code, KeyEvent e) {
        if (code == KeyEvent.KEYCODE_BUTTON_A && getCurrentFocus() == null) { if (e.getRepeatCount() == 0) aPressed = true; return true; }
        return code == KeyEvent.KEYCODE_BUTTON_X || super.onKeyDown(code, e);
    }

    private void copyId() {
        ClipboardManager cm = getSystemService(ClipboardManager.class);
        if (cm != null) cm.setPrimaryClip(ClipData.newPlainText(ui(GameCatalogPage.this, R.string.build_title_id), game.titleId));
        Haptics.play(getWindow().getDecorView(), Haptics.Word.TICK);
        Toasts.makeText(this, ui(GameCatalogPage.this, R.string.build_title_id_copied, game.titleId), Toast.LENGTH_SHORT).show();
    }

    // ---- The page

    private void build(FrameLayout frame) {
        boolean wide = getResources().getConfiguration().screenWidthDp >= GamePage.WIDE_DP;
        mine = GameCatalog.owned(game.titleId);
        state = GameCatalog.state(game.titleId);
        frame.addView(new PeanutBackgroundView(this), new FrameLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.MATCH_PARENT));
        LinearLayout root = new LinearLayout(this);
        root.setOrientation(wide ? LinearLayout.HORIZONTAL : LinearLayout.VERTICAL);
        ScrollView scroll = new ScrollView(this);
        scroll.setClipToPadding(false);
        scroll.setScrollBarStyle(View.SCROLLBARS_OUTSIDE_OVERLAY);
        scroll.setFocusable(false);
        LinearLayout column = new LinearLayout(this);
        column.setOrientation(LinearLayout.VERTICAL);
        scroll.addView(column, new FrameLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT));
        View button = button();
        if (wide) {
            LinearLayout side = new LinearLayout(this);
            side.setOrientation(LinearLayout.VERTICAL);
            side.addView(PUi.back(this, v -> finish()), new LinearLayout.LayoutParams(PUi.dp(this, 40), PUi.dp(this, 40)));
            LinearLayout.LayoutParams cp = new LinearLayout.LayoutParams(PUi.dp(this, 140), PUi.dp(this, 140));
            cp.topMargin = PUi.dp(this, 10);
            side.addView(cover(140), cp);
            PUi.add(side, name(18), 10);
            PUi.add(side, chips(), 6);
            View st = state();
            if (st != null) PUi.add(side, st, 8);
            side.addView(new View(this), new LinearLayout.LayoutParams(1, 0, 1));
            LinearLayout.LayoutParams bp = new LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, PUi.dp(this, 48));
            bp.topMargin = PUi.dp(this, 12);
            side.addView(button, bp);
            root.addView(side, new LinearLayout.LayoutParams(PUi.dp(this, GamePage.PANEL_DP), ViewGroup.LayoutParams.MATCH_PARENT));
            LinearLayout.LayoutParams rp = new LinearLayout.LayoutParams(0, ViewGroup.LayoutParams.MATCH_PARENT, 1);
            rp.leftMargin = PUi.dp(this, GamePage.GAP_DP);
            root.addView(scroll, rp);
        } else {
            LinearLayout bar = PUi.row(this);
            bar.setMinimumHeight(PUi.dp(this, 48));
            bar.addView(PUi.back(this, v -> finish()));
            column.addView(bar);
            LinearLayout head = PUi.row(this);
            head.addView(cover(96), new LinearLayout.LayoutParams(PUi.dp(this, 96), PUi.dp(this, 96)));
            LinearLayout col = new LinearLayout(this);
            col.setOrientation(LinearLayout.VERTICAL);
            col.setPadding(PUi.dp(this, 14), 0, 0, 0);
            col.addView(name(20));
            PUi.add(col, chips(), 6);
            View st = state();
            if (st != null) PUi.add(col, st, 6);
            head.addView(col, PUi.weight());
            PUi.add(column, head, 8);
            PUi.add(column, button, 14, new LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, PUi.dp(this, 48)));
            root.addView(scroll, new LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, 0, 1));
        }
        sections(column, wide);
        frame.addView(root, new FrameLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.MATCH_PARENT));
        root.setOnApplyWindowInsetsListener((v, in) -> {
            Insets i = in.getInsets(WindowInsets.Type.systemBars() | WindowInsets.Type.displayCutout());
            int g = PUi.dp(this, 20), w = getResources().getDisplayMetrics().widthPixels;
            int edge = Math.max(g, (w - i.left - i.right - PUi.dp(this, wide ? 1040 : SettingsPage.PAGE_DP)) / 2);
            if (wide) {
                root.setPadding(i.left + edge, i.top + PUi.dp(this, 8), i.right + edge, 0);
                ((View) button.getParent()).setPadding(0, 0, 0, i.bottom + PUi.dp(this, 16));
                scroll.setPadding(0, 0, 0, i.bottom + PUi.dp(this, 24));
            } else {
                root.setPadding(0, i.top, 0, 0);
                scroll.setPadding(i.left + edge, PUi.dp(this, 8), i.right + edge, i.bottom + PUi.dp(this, 24));
            }
            return in;
        });
        root.requestApplyInsets();
        button.setFocusedByDefault(true);
    }

    private TextView name(float sp) {
        TextView t = PUi.text(this, game.name, sp, R.color.pn_text, 800);
        t.setMaxLines(3);
        t.setEllipsize(TextUtils.TruncateAt.END);
        t.setAccessibilityHeading(true);
        return t;
    }

    /** The versions this app builds and the title ID, as chips */
    private View chips() {
        AboutPage.Flow f = new AboutPage.Flow(this, PUi.dp(this, 6));
        for (String v : game.versions) if (!v.isEmpty()) f.addView(PUi.chip(this, v));
        TextView id = PUi.chip(this, game.titleId);
        id.setFontFeatureSettings("tnum");
        f.addView(id);
        return f;
    }

    /** In your library, and its state in Home's words; null when it is not in the library */
    private View state() {
        String s = state;
        if (s == null) return PUi.small(this, ui(GameCatalogPage.this, R.string.build_not_in_your_library));
        boolean ready = s.equals("Ready");
        TextView t = PUi.status(this, ui(GameCatalogPage.this, R.string.build_in_your_library, s.toLowerCase(Locale.ROOT)), ready ? R.color.pn_leaf : s.equals("Build needed") ? R.color.pn_text_2 : R.color.pn_danger);
        t.setMaxLines(2);
        return t;
    }

    /** The cover the library shows, else the one kept in files/icons, else the game's letter */
    private View cover(int sizeDp) {
        if (state == null) return PUi.tile(this, game.name, sizeDp);   // the player's own cover, only for a game they have
        Bitmap b = GameCatalog.cover(game.titleId);
        File kept = new File(dev.peanuts.PeanutsPrefs.iconsDir(this), game.titleId + ".png");
        ImageView v = new ImageView(this);
        v.setScaleType(ImageView.ScaleType.CENTER_CROP);
        v.setBackground(PUi.round(PUi.col(this, R.color.pn_tint), PUi.dp(this, 16), 0, 0));
        v.setOutlineProvider(new ViewOutlineProvider() {
            @Override public void getOutline(View x, Outline o) { o.setRoundRect(0, 0, x.getWidth(), x.getHeight(), PUi.dp(x.getContext(), 16)); }
        });
        v.setClipToOutline(true);
        v.setImportantForAccessibility(View.IMPORTANT_FOR_ACCESSIBILITY_NO);
        if (b != null) v.setImageBitmap(b);
        else new Thread(() -> {
            Bitmap k = kept.isFile() ? BitmapFactory.decodeFile(kept.getPath()) : null;
            if (k != null) runOnUiThread(() -> v.setImageBitmap(k));
        }, "peanuts-catalog-cover").start();
        return v;
    }

    /** Open game page for a game in the library, else Add game files: both on Settings' activity, which this page goes back to */
    private View button() {
        Activity o = owner.get();
        boolean have = state != null;
        primaryWord = have ? ui(GameCatalogPage.this, R.string.label_open_game_page) : ui(GameCatalogPage.this, R.string.build_add_game_files);
        primary = () -> {
            finish();
            if (o == null || o.isFinishing() || o.isDestroyed()) return;
            String area = ui(GameCatalogPage.this, R.string.label_ready).equals(state) ? null : GameAreas.BUILD;   // ready: the page's tiles; else its Build area says what the files need
            if (have) o.getWindow().getDecorView().post(() -> dev.peanuts.app.GamePagePort.open(o, game.titleId, area));
            else o.getWindow().getDecorView().post(() -> LibraryFolders.addSheet(o));
        };
        Button b = PUi.button(this, primaryWord, PUi.Kind.PRIMARY, Feel.heavy(v -> primary.run()));
        b.setGravity(Gravity.CENTER);
        b.setOnFocusChangeListener((v, has) -> { if (has) explain(null, primaryWord); });
        primaryButton = b;
        return b;
    }

    // ---- The sections

    private void sections(LinearLayout column, boolean wide) {
        sections.clear();
        List<KitNotes.Version> history = Kits.history(this, game.titleId);
        Section need = need();
        Section runs = runs(history);
        Section supported = supported();
        boolean first = true;
        for (Section s : new Section[] {need, runs, supported}) {
            if (s.rows.isEmpty()) continue;
            PUi.add(column, PUi.section(this, s.label), first ? (wide ? 4 : 18) : PUi.SECTION_GAP);
            s.card = card(s);
            PUi.add(column, s.card, 8);
            sections.add(s);
            first = false;
        }
        if ("Wrong version".equals(state)) {   // the files are a version this app does not build
            LinearLayout w = PUi.inner(this, R.color.pn_warn_tint);
            w.addView(PUi.text(this, ui(GameCatalogPage.this, R.string.build_your_files_have_an_update_this), 15, R.color.pn_text, 700));
            PUi.add(w, PUi.body(this, ui(GameCatalogPage.this, R.string.build_dump_update_title_id_and_add, GameCatalog.or(game.updates()), game.updateId())), 4);
            LinearLayout.LayoutParams lp = PUi.fill();
            if (wide) lp.bottomMargin = PUi.dp(this, 10); else lp.topMargin = PUi.dp(this, 14);
            column.addView(w, wide ? 0 : column.indexOfChild(need.card) - 1, lp);
        }
        known(column);
        if (!history.isEmpty()) changelog(column, history);
        if (!game.contributors.isEmpty()) {
            PUi.add(column, PUi.section(this, ui(GameCatalogPage.this, R.string.build_brought_by)), PUi.SECTION_GAP);
            AboutPage.Flow names = new AboutPage.Flow(this, PUi.dp(this, 8));
            for (String c : game.contributors) names.addView(AboutPage.person(this, c));
            PUi.add(column, names, 8);
        }
    }

    /** What you need: the base game, the update this app builds, DLC, and the player's own files */
    private Section need() {
        Section s = new Section("What you need");
        List<String> ups = game.updates();
        String base = ui(GameCatalogPage.this, R.string.build_title_id_2, game.titleId);
        if (ups.isEmpty()) {
            String v = game.versions.isEmpty() ? "" : game.versions.get(0);
            s.row(ui(GameCatalogPage.this, R.string.build_the_base_game), base + (v.isEmpty() ? ui(GameCatalogPage.this, R.string.build_no_update) : ui(GameCatalogPage.this, R.string.build_version_no_update, v)));
        } else {
            s.row(ui(GameCatalogPage.this, R.string.build_the_base_game), base);
            String newest = ups.get(ups.size() - 1);
            String more = (ups.size() > 1 ? ui(GameCatalogPage.this, R.string.build_is_the_newest, newest) : "") + (game.baseAlone() ? ui(GameCatalogPage.this, R.string.build_without_it_the_base_game_builds) : "");
            s.row(ui(GameCatalogPage.this, R.string.game_update, GameCatalog.or(ups)), ui(GameCatalogPage.this, R.string.build_title_id_3, game.updateId(), (more.isEmpty() ? "" : "." + more)));   // a title ID alone ends as the base game's does
        }
        s.row("DLC", ui(GameCatalogPage.this, R.string.build_optional_dlc_you_own_goes_with));
        if (state != null) s.row(ui(GameCatalogPage.this, R.string.build_your_files), yours(state));
        return s;
    }

    private String yours(String state) {
        if (mine == null) return state + ".";   // only in upstream's list: no files the scan read
        String v = mine.updates.isEmpty() ? ui(GameCatalogPage.this, R.string.build_the_base_game) : ui(GameCatalogPage.this, R.string.build_the_base_game_and_an_update);
        if (!mine.dlcs.isEmpty()) v += ui(GameCatalogPage.this, R.string.build_dlc, mine.dlcs.size());
        return v + ". " + state + ".";
    }

    /** How it runs: the build kit's sentence of what it builds, the game versions it added, its newest version, Android's status and memory */
    private Section runs(List<KitNotes.Version> h) {
        Section s = new Section("How it runs");
        if (!h.isEmpty()) {
            KitNotes.Version first = h.get(h.size() - 1), newest = h.get(0);
            String said = null;
            for (KitNotes.Note n : first.notes) if (n.kind.equals(KitNotes.NEW) && n.text.startsWith("Builds")) { said = n.text; break; }
            String day = KitsUi.day(newest.date);
            String kit = ui(GameCatalogPage.this, R.string.build_build_kit, newest.version, (day == null ? "" : ", " + day));
            if (said != null) s.row(stripDot(said), kit);
            for (KitNotes.Version v : h) for (KitNotes.Note n : v.notes) if (n.kind.equals(KitNotes.GAME)) s.row(stripDot(n.text), ui(GameCatalogPage.this, R.string.build_build_kit_2, v.version));
            if (said == null) s.row(kit, null);
        }
        GameCatalog.Facts f = GameCatalog.facts(game.titleId);
        if (f.status.equals("bring-up")) s.row(ui(GameCatalogPage.this, R.string.build_still_being_brought_up_on_android), ui(GameCatalogPage.this, R.string.build_it_may_stop_or_draw_wrongly));
        String mem = GameCatalog.memory(f.reqs);
        if (mem != null) s.row(mem, ui(GameCatalogPage.this, R.string.build_the_readiness_check_in_settings_help));
        return s;
    }

    private static String stripDot(String s) { return s.endsWith(".") ? s.substring(0, s.length() - 1) : s; }

    /** Supported: what comes with the game here, only what it has */
    private Section supported() {
        Section s = new Section("Supported");
        GameCatalog.Facts f = GameCatalog.facts(game.titleId);
        if (game.companion) s.row(ui(GameCatalogPage.this, R.string.home_dual_screen_companion), ui(GameCatalogPage.this, R.string.build_on_the_second_screen_while_you));
        if (LdnGames.tested(game.titleId)) s.row(ui(GameCatalogPage.this, R.string.home_play_together), ui(GameCatalogPage.this, R.string.build_tested_between_two_devices_on_the));
        for (ModKits.Mod m : ModKits.mods(this, game.titleId)) {
            ModKits.Kit k = ModKits.newest(this, game.titleId, m.port, false);
            s.row(ui(GameCatalogPage.this, R.string.build_mod_kit_2, m.name, (k == null ? "" : " " + k.version)), ui(GameCatalogPage.this, R.string.build_add_the_mod_in_the_games));
        }
        if (f.cheats) s.row(ui(GameCatalogPage.this, R.string.build_cheats_come_with_it), ui(GameCatalogPage.this, R.string.build_turn_them_on_in_the_games));
        if (f.linkPlay) s.row(ui(GameCatalogPage.this, R.string.game_link_play), ui(GameCatalogPage.this, R.string.build_plays_together_with_a_pc_that));
        if (f.fpsMax > 60) s.row(ui(GameCatalogPage.this, R.string.build_up_to_fps, f.fpsMax), ui(GameCatalogPage.this, R.string.build_frame_rate_cap_in_the_games));
        if (f.fill) s.row(ui(GameCatalogPage.this, R.string.build_display_fill), f.fillUntested ? ui(GameCatalogPage.this, R.string.build_not_tested_on_this_game_yet) : ui(GameCatalogPage.this, R.string.build_the_picture_takes_the_shape_of));
        if (f.options > 0) s.row(f.options == 1 ? ui(GameCatalogPage.this, R.string.build_a_game_option_of_its_own) : ui(GameCatalogPage.this, R.string.build_game_options_of_its_own, f.options), ui(GameCatalogPage.this, R.string.build_in_the_games_game_options));
        return s;
    }

    /** A section's card: its rows, title over line; the card takes the focus, so a controller reads down the page and the second screen explains it */
    private View card(Section s) {
        LinearLayout c = PUi.listCard(this);
        for (int i = 0; i < s.rows.size(); i++) {
            if (i > 0) c.addView(PUi.divider(this));
            LinearLayout r = new LinearLayout(this);
            r.setOrientation(LinearLayout.VERTICAL);
            r.setPadding(PUi.dp(this, 10), PUi.dp(this, 8), PUi.dp(this, 10), PUi.dp(this, 8));
            r.addView(PUi.text(this, s.rows.get(i)[0], 15, R.color.pn_text, 600));
            CharSequence line = s.rows.get(i)[1];
            if (line != null && line.length() > 0) PUi.add(r, PUi.small(this, line), 2);
            c.addView(r, PUi.fill());
        }
        focusable(c, s);
        return c;
    }

    private void focusable(View c, Section s) {
        c.setFocusable(true);
        c.setOnFocusChangeListener((v, has) -> { if (has) explain(s, null); });
    }

    /** Known issues: the build kit's known rows (none: that none is listed), and the players' reports on GitHub, found by the title ID */
    private void known(LinearLayout column) {
        Section s = new Section("Known issues");
        for (KitNotes.Note n : Kits.known(this, game.titleId)) s.row(n.text, KitNotes.by(n.authors));
        if (s.rows.isEmpty()) s.row(ui(GameCatalogPage.this, R.string.build_none_listed), ui(GameCatalogPage.this, R.string.build_reports_from_players_are_on_github));
        PUi.add(column, PUi.section(this, s.label), PUi.SECTION_GAP);
        s.card = card(s);
        PUi.add(column, s.card, 8);
        Button reports = PUi.button(this, ui(GameCatalogPage.this, R.string.build_reports_on_github), PUi.Kind.QUIET, Haptics.on(Haptics.Word.TICK, v -> AboutPage.open(this, AboutData.REPO + "/issues?q=" + game.titleId)));
        reports.setCompoundDrawablesRelativeWithIntrinsicBounds(null, null, Icons.get(this, "external", Icons.Ink.NORMAL), null);
        reports.setCompoundDrawablePadding(PUi.dp(this, 6));
        reports.setContentDescription(ui(GameCatalogPage.this, R.string.build_reports_on_github_opens_the_browser));
        reports.setOnFocusChangeListener((v, has) -> { if (has) explain(s, ui(GameCatalogPage.this, R.string.build_reports_on_github)); });
        PUi.add(column, reports, 4, PUi.wrap());
        sections.add(s);
    }

    /** The build kit's versions, newest first, two of them open, the rest behind a button (the game page's What's new draws them the same) */
    private void changelog(LinearLayout column, List<KitNotes.Version> h) {
        Section s = new Section("Changelog");
        PUi.add(column, PUi.section(this, s.label), PUi.SECTION_GAP);
        LinearLayout box = new LinearLayout(this);
        box.setOrientation(LinearLayout.VERTICAL);
        LinearLayout older = new LinearLayout(this);
        older.setOrientation(LinearLayout.VERTICAL);
        for (int i = 0; i < h.size(); i++) {
            KitNotes.Version v = h.get(i);
            String d = KitsUi.day(v.date);
            View e = KitsUi.version(this, v.version, d, v.notes, false);
            if (i < SHOWN) { focusable(e, s); PUi.add(box, e, i == 0 ? 0 : 8); }
            else PUi.add(older, e, 8);
            if (i < SHOWN && !v.notes.isEmpty()) s.row(v.version + (d == null ? "" : ", " + d), v.notes.get(0).text);
        }
        column.addView(box, PUi.fill());
        ((LinearLayout.LayoutParams) box.getLayoutParams()).topMargin = PUi.dp(this, 8);
        if (h.size() > SHOWN) {
            int rest = h.size() - SHOWN;
            Button more = PUi.button(this, rest == 1 ? ui(GameCatalogPage.this, R.string.build_show_the_older_version) : ui(GameCatalogPage.this, R.string.build_show_older_versions, rest), PUi.Kind.QUIET, null);
            more.setOnClickListener(Haptics.on(Haptics.Word.TICK, v -> {
                more.setVisibility(View.GONE);
                older.setVisibility(View.VISIBLE);
                for (int i = 0; i < older.getChildCount(); i++) focusable(older.getChildAt(i), s);
                if (older.getChildCount() > 0) older.getChildAt(0).requestFocus();   // a controller goes on reading where the button was
            }));
            more.setOnFocusChangeListener((v, has) -> { if (has) explain(s, more.getText().toString()); });
            PUi.add(column, more, 4, PUi.wrap());
            older.setVisibility(View.GONE);
            column.addView(older, PUi.fill());
        }
        sections.add(s);
    }

    private static final int SHOWN = 2;

    // ---- The second screen

    /** What the focus is on: a section, or (null) What you need with what the two title IDs mean; press: what A does there, null when nothing */
    private void explain(Section s, String press) {
        BottomScreen.Explain e = new BottomScreen.Explain();
        Section need = sections.isEmpty() ? null : sections.get(0);
        if (s == null) {
            e.icon = "dlc";
            e.title = ui(GameCatalogPage.this, R.string.home_what_you_need);
            e.text = game.updates().isEmpty() ? ui(GameCatalogPage.this, R.string.build_dump_the_base_game_this_app)
                    : ui(GameCatalogPage.this, R.string.build_dump_the_base_game_and_one);
            e.rows = need == null ? new ArrayList<>() : need.rows;
            e.key = "need";
        } else {
            e.icon = s.label.equals("Changelog") ? "history" : s.label.equals("Supported") ? "check" : s.label.equals("How it runs") ? "gauge" : s.label.equals("Known issues") ? "warning" : "dlc";
            e.title = s.label;
            e.rows = s.rows;
            e.key = s.label;
            if (s.label.equals("Known issues")) {   // whole sentences: a row's title on the second screen is one line
                StringBuilder t = new StringBuilder();
                for (CharSequence[] r : s.rows) t.append(t.length() == 0 ? "" : "\n").append(r[0]).append(r[1] == null || r[1].length() == 0 ? "" : "\n" + r[1]);
                e.text = t.toString();
                e.rows = new ArrayList<>();
            }
        }
        e.place = game.name;
        List<String[]> keys = new ArrayList<>();
        if (press != null) keys.add(new String[] {"A", press});   // a section's card has nothing to press
        keys.add(new String[] {"X", ui(GameCatalogPage.this, R.string.build_copy_title_id)});
        keys.add(new String[] {"B", ui(GameCatalogPage.this, R.string.look_back)});
        e.keys = keys;
        BottomScreen.pageExplain(e);
    }
}
