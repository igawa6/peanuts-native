package dev.peanuts.ui;

import dev.peanuts.app.R;
import static dev.peanuts.ui.AppText.ui;

import android.app.Activity;
import android.view.View;
import android.widget.LinearLayout;
import android.widget.TextView;

import java.util.Collection;

import dev.peanuts.PeanutsPrefs;
import dev.peanuts.build.BuildLogBundle;
import dev.peanuts.build.KitNotes;
import dev.peanuts.build.Kits;
import dev.peanuts.build.KitsAhead;
import dev.peanuts.build.ModKits;

/**
 * Settings › App › Updates › Build kits (peanuts-docs/development/BUILD-KITS.md): which kits the phone keeps ready ahead (KitsAhead), whether that may use mobile data,
 * a check now, and Use a kit file… for a phone without internet. Only an APK that downloads kits (Kits.remote) has the row.
 */
final class KitsUi {
    private KitsUi() {}

    private static final String[] MODES = {"mine", "all", "build"};
    private static final String[] LABELS = {"For my games", "For all games", "Only when I build"};

    static View row(Activity a) {
        PUi.Setting r = new PUi.Setting(a, "", "Build kits", null).chevron(a);
        r.value(line(a));
        r.view.setOnClickListener(Haptics.on(Haptics.Word.TICK, v -> sheet(a, () -> r.value(line(a)))));
        return r.view;
    }

    /** The row's value: the choice, and where it downloads */
    private static String line(Activity a) {
        if (!Kits.allowed(a)) return ui(a, R.string.label_off_nothing_is_downloaded);
        String m = PeanutsPrefs.kitsAhead(a);
        if (m.equals("build")) return ui(a, R.string.build_each_games_kit_when_you_build);
        return LABELS[m.equals("all") ? 1 : 0] + (PeanutsPrefs.kitsMobile(a) ? ui(a, R.string.build_on_wi_fi_or_mobile_data) : ui(a, R.string.build_on_wi_fi));
    }

    /**
     * The game sheet's row (GameSheet): which build kit the game builds with and, when its pack was built with an older one, that a newer one is there;
     * a tap shows What's new. null in a bundled APK and for a game with no kit
     */
    static View sheetRow(Activity a, String titleId, String name, java.io.File pack) {
        if (!Kits.remote()) return null;
        String now = Kits.version(a, titleId);
        String mark = Kits.mark(a, titleId, pack);
        if (mark != null) {   // an unsigned kit: no release names it, so no version and no What's new
            PUi.Setting r = new PUi.Setting(a, "", "Build kit", null).value(mark.equals(Kits.MARK)
                    ? ui(a, R.string.build_unsigned_kit_not_checked_by_the) : ui(a, R.string.build_built_with_an_unsigned_kit_allow));
            Icons.tile((TextView) r.view.getChildAt(0), "kit");
            return r.view;
        }
        if (now.isEmpty()) return null;
        String built = Kits.keptVersion(pack);
        java.util.List<KitNotes.Version> h = Kits.history(a, titleId);
        String date = h.isEmpty() || !h.get(0).version.equals(now) ? null : day(h.get(0).date);
        String value = !built.isEmpty() && KitNotes.compare(built, now) < 0 ? ui(a, R.string.build_built_with_version_is_ready_rebuild, built, now)
                : Kits.isUnchecked(a, titleId) ? ui(a, R.string.build_not_checked_your_own_file) : now + (date == null ? "" : ", " + date) + (h.isEmpty() ? "" : ui(a, R.string.build_whats_new));
        PUi.Setting r = new PUi.Setting(a, "", "Build kit", null).value(value);
        if (!h.isEmpty()) { r.chevron(a); r.view.setOnClickListener(Haptics.on(Haptics.Word.TICK, v -> history(a, titleId, name, built))); }
        Icons.tile((TextView) r.view.getChildAt(0), "kit");
        return r.view;
    }

    /** What's new in the build kit: the game's versions, newest first, the one its pack was built with marked in use. Three show, the older ones on a tap */
    static void history(Activity a, String titleId, String name, String inUse) {
        java.util.List<KitNotes.Version> h = Kits.history(a, titleId);
        String now = Kits.version(a, titleId);
        Sheet.Body wrap = new Sheet.Body(a);
        wrap.text(name);
        Sheet.Body older = new Sheet.Body(a);
        int n = 0;
        for (KitNotes.Version v : h) {
            String d = day(v.date);
            View e = version(a, v.version + (v.version.equals(inUse) ? ui(a, R.string.build_in_use) : v.version.equals(now) && !inUse.isEmpty() && KitNotes.compare(inUse, now) < 0 ? ui(a, R.string.build_ready) : ""),
                    ui(a, R.string.build_since, (d == null ? "" : d + ", "), v.app), v.notes, false);
            (n++ < SHOWN ? wrap : older).group(e);
        }
        if (n > SHOWN) {
            android.widget.Button more = PUi.button(a, n == SHOWN + 1 ? ui(a, R.string.build_show_the_older_version) : ui(a, R.string.build_show_older_versions, (n - SHOWN)), PUi.Kind.QUIET, null);
            more.setOnClickListener(Haptics.on(Haptics.Word.TICK, v -> {
                more.setVisibility(View.GONE);
                older.setVisibility(View.VISIBLE);
                older.requestFocus();   // a controller goes on reading where the button was
            }));
            more.setLayoutParams(PUi.wrap());
            wrap.add(more, Sheet.NOTE);   // a quiet line of the list above
            older.setVisibility(View.GONE);
            older.setFocusable(true);
            wrap.group(older);
        }
        if (h.isEmpty()) wrap.text(ui(a, R.string.build_no_history_for_this_games_build));
        PUi.sheet(a, ui(a, R.string.build_whats_new_in_the_build_kit), wrap).setPositiveButton(ui(a, R.string.look_close), null).show();
    }

    private static final int SHOWN = 3;

    /**
     * A version as What's new shows it, of a build kit or a mod kit: its number and the line below it (null: without), where it comes from, then each kind's heading
     * with its sentences, and who made it, once below the sentences of the same people
     */
    static LinearLayout version(Activity a, String title, String below, java.util.List<KitNotes.Note> notes, boolean mod) {
        LinearLayout e = new LinearLayout(a);
        e.setOrientation(LinearLayout.VERTICAL);
        e.setBackground(PUi.round(PUi.col(a, dev.peanuts.app.R.color.pn_tint), PUi.dp(a, 16), 0, 0));
        e.setPadding(PUi.dp(a, 16), PUi.dp(a, 12), PUi.dp(a, 16), PUi.dp(a, 12));
        if (title != null) e.addView(PUi.text(a, title, 15, dev.peanuts.app.R.color.pn_text, 700), PUi.wrap());
        if (below != null) e.addView(PUi.small(a, below), PUi.wrap());
        java.util.List<KitNotes.Note> told = new java.util.ArrayList<>();
        for (KitNotes.Note n : notes) if (n.kind.equals(KitNotes.ABOUT)) PUi.add(e, PUi.text(a, n.text, 15, dev.peanuts.app.R.color.pn_text_2, 400), 3); else told.add(n);
        String kind = "";
        for (int i = 0; i < told.size(); i++) {
            KitNotes.Note n = told.get(i);
            String head = heading(n.kind, mod);
            if (!n.kind.equals(kind) && !head.isEmpty()) PUi.add(e, PUi.text(a, head, 13, dev.peanuts.app.R.color.pn_accent, 700), 8);
            kind = n.kind;
            PUi.add(e, PUi.body(a, n.text), head.isEmpty() ? 8 : 3);
            String by = KitNotes.by(n.authors);
            if (!by.isEmpty() && (i + 1 == told.size() || !told.get(i + 1).authors.equals(n.authors))) PUi.add(e, PUi.small(a, by), 3);
        }
        return e;
    }

    /** A kind's heading; "" for a kind this app does not know: its sentences stand without one */
    private static String heading(String kind, boolean mod) {
        switch (kind) {
            case KitNotes.NEW: return "New";
            case KitNotes.GAME: return "Game version";
            case KitNotes.FIXED: return "Fixed";
            case KitNotes.CHANGED: return "Changed";
            case KitNotes.SHADERS: return "Shaders";
            case KitNotes.NOT: return mod ? "Not in it" : "No longer in it";
            default: return "";
        }
    }

    /** "2026-11-30" as "30 November" (this year) or "30 November 2025" */
    static String day(String iso) {
        try {
            java.time.LocalDate d = java.time.LocalDate.parse(iso);
            String f = d.getYear() == java.time.LocalDate.now().getYear() ? "d MMMM" : "d MMMM yyyy";
            return d.format(java.time.format.DateTimeFormatter.ofPattern(f, java.util.Locale.ENGLISH));
        } catch (RuntimeException e) { return null; }
    }

    /** Settings › App › Updates › Mod kits, in an APK that brings its build kits: downloads of newer mod kits, a check now, and Use a kit file… */
    static View modRow(Activity a) {
        PUi.Setting r = new PUi.Setting(a, "", "Mod kits", null).chevron(a);
        Runnable line = () -> r.value(Kits.allowed(a) ? ui(a, R.string.build_newer_ones_are_downloaded_on_wi) : ui(a, R.string.label_off_nothing_is_downloaded));
        line.run();
        r.view.setOnClickListener(Haptics.on(Haptics.Word.TICK, v -> modSheet(a, line)));
        return r.view;
    }

    private static void modSheet(Activity a, Runnable changed) {
        Sheet.Body wrap = new Sheet.Body(a);
        wrap.text(ui(a, R.string.build_a_mod_kit_converts_a_whole));
        android.widget.Switch allow = new android.widget.Switch(a);
        allow.setText(PUi.joined(ui(a, R.string.build_download_mod_kits), ui(a, R.string.build_from_peanuts_natives_releases_on_github)));
        allow.setChecked(Kits.allowed(a));
        allow.setMinHeight(PUi.dp(a, 48));
        wrap.group(allow);
        TextView state = PUi.body(a, "");
        state.setVisibility(View.GONE);
        wrap.add(state, Sheet.NOTE);
        PUi.Setting check = new PUi.Setting(a, "", "Check now", null).chevron(a);
        Runnable show = () -> { boolean on = Kits.allowed(a); check.view.setEnabled(on); check.view.setAlpha(on ? 1f : 0.4f); };
        Runnable look = () -> {
            state.setText(ui(a, R.string.build_checking));
            state.setVisibility(View.VISIBLE);
            android.content.Context app = a.getApplicationContext();
            new Thread(() -> {
                int before = ModKits.count(app);
                boolean ok = ModKits.refresh(app, s -> android.util.Log.i("peanuts", s));
                boolean more = ModKits.count(app) > before;
                a.runOnUiThread(() -> state.setText(!ok ? ui(a, R.string.build_the_list_of_mod_kits_could)
                        : more ? ui(a, R.string.build_checked_there_is_a_newer_mod) : ui(a, R.string.build_checked_there_is_no_newer_mod)));
            }, "mod-kits").start();
        };
        check.view.setOnClickListener(Haptics.on(Haptics.Word.TICK, v -> look.run()));
        show.run();
        allow.setOnCheckedChangeListener((x, on) -> {
            Haptics.play(x, Haptics.Word.CLICK);
            boolean now = Kits.allow(a, on);
            KitsAhead.schedule(a);   // off: cancels the checks
            if (now) look.run(); else state.setVisibility(View.GONE);
            show.run(); changed.run();
        });
        Icons.tile((TextView) check.view.getChildAt(0), "update");
        wrap.row(check.view);
        PUi.Setting file = new PUi.Setting(a, "", "Use a kit file…", Haptics.on(Haptics.Word.TICK, v -> KitImportUi.pick(a, null)))
                .value(ui(a, R.string.build_a_mod_kit_downloaded_on_another)).chevron(a);
        Icons.tile((TextView) file.view.getChildAt(0), "folder");
        wrap.row(file.view);
        PUi.sheet(a, ui(a, R.string.setting_app_mod_kits_title), wrap).setPositiveButton(ui(a, R.string.label_done), null).show();
    }

    private static void sheet(Activity a, Runnable changed) {
        Sheet.Body wrap = new Sheet.Body(a);
        wrap.text(ui(a, R.string.build_a_games_build_kit_holds_its));
        android.widget.Switch allow = new android.widget.Switch(a);
        allow.setText(PUi.joined(ui(a, R.string.build_download_build_kits), ui(a, R.string.build_from_peanuts_natives_releases_on_github_2)));
        allow.setChecked(Kits.allowed(a));
        allow.setMinHeight(PUi.dp(a, 48));
        wrap.group(allow);
        long[] every = Kits.status(a, Kits.all(a));
        String[] hints = {ui(a, R.string.build_the_games_in_your_library_kept), ui(a, R.string.build_all_games_once, every[1], BuildLogBundle.size(every[3])), ui(a, R.string.build_a_games_kit_downloads_when_you)};
        android.widget.RadioGroup g = new android.widget.RadioGroup(a);
        String cur = PeanutsPrefs.kitsAhead(a);
        for (int i = 0; i < MODES.length; i++) {
            android.widget.RadioButton rb = new android.widget.RadioButton(a);
            rb.setId(View.generateViewId());
            rb.setText(PUi.joined(LABELS[i], hints[i]));
            rb.setMinHeight(PUi.dp(a, 48));
            rb.setTag(MODES[i]);
            g.addView(rb);
            if (MODES[i].equals(cur)) rb.setChecked(true);
        }
        wrap.group(g);
        android.widget.Switch mobile = new android.widget.Switch(a);
        mobile.setText(ui(a, R.string.build_use_mobile_data));
        mobile.setChecked(PeanutsPrefs.kitsMobile(a));
        mobile.setMinHeight(PUi.dp(a, 48));
        wrap.group(mobile);
        TextView state = PUi.body(a, "");
        wrap.add(state, Sheet.NOTE);
        Runnable[] after = new Runnable[1];   // the dialog's end: this sheet's line and the row's
        PUi.Setting check = new PUi.Setting(a, "", "Check now", Haptics.on(Haptics.Word.TICK, v -> { KitsAhead.now(a); download(a, after[0]); })).chevron(a);
        Runnable show = () -> {
            boolean on = Kits.allowed(a);
            Collection<String> want = KitsAhead.wanted(a);
            long[] s = Kits.status(a, want);
            state.setText(!on ? ui(a, R.string.build_nothing_is_downloaded_until_you_turn) : PeanutsPrefs.kitsAhead(a).equals("build") || s[1] == 0 ? ""
                    : s[0] == 0 ? ui(a, R.string.build_none_of_these_build_kits_is, s[1]) : s[0] + ui(a, R.string.build_of) + s[1] + ui(a, R.string.build_build_kits_on_this_phone) + BuildLogBundle.size(s[2]) + ".");
            state.setVisibility(state.length() == 0 ? View.GONE : View.VISIBLE);
            for (int i = 0; i < g.getChildCount(); i++) g.getChildAt(i).setEnabled(on);
            boolean ahead = on && !PeanutsPrefs.kitsAhead(a).equals("build");   // Only when I build: nothing to download now
            mobile.setEnabled(ahead);
            check.view.setEnabled(ahead);
            check.view.setAlpha(ahead ? 1f : 0.4f);
        };
        after[0] = () -> { show.run(); changed.run(); };
        show.run();
        allow.setOnCheckedChangeListener((x, on) -> {
            Haptics.play(x, Haptics.Word.CLICK);
            if (Kits.allow(a, on)) { KitsAhead.schedule(a); KitsAhead.now(a); if (!PeanutsPrefs.kitsAhead(a).equals("build")) download(a, after[0]); }
            else KitsAhead.schedule(a);   // off: schedule cancels the checks, and a run stops before its next kit (Kits.ahead)
            show.run(); changed.run();
        });
        g.setOnCheckedChangeListener((x, id) -> {
            View v = g.findViewById(id);
            if (v == null) return;
            Haptics.play(v, Haptics.Word.CLICK);
            PeanutsPrefs.kitsAhead(a, (String) v.getTag());
            KitsAhead.schedule(a);
            KitsAhead.now(a);
            if (v.getTag().equals("build")) KitsAhead.stop(a); else download(a, after[0]);
            show.run(); changed.run();
        });
        mobile.setOnCheckedChangeListener((x, on) -> {
            Haptics.play(x, Haptics.Word.CLICK);
            PeanutsPrefs.kitsMobile(a, on);
            KitsAhead.schedule(a);
            KitsAhead.now(a);
            if (on) download(a, after[0]);   // off: a run goes on only on Wi-Fi from its next kit (KitsAhead's network)
            show.run(); changed.run();
        });
        Icons.tile((TextView) check.view.getChildAt(0), "update");
        wrap.row(check.view);
        PUi.Setting file = new PUi.Setting(a, "", "Use a kit file…", Haptics.on(Haptics.Word.TICK, v -> KitImportUi.pick(a, show)))
                .value(ui(a, R.string.build_a_kit_downloaded_on_another_device)).chevron(a);
        Icons.tile((TextView) file.view.getChildAt(0), "folder");
        wrap.row(file.view);
        if (Kits.uncheckedCount(a) > 0) {
            PUi.Setting stop = new PUi.Setting(a, "", "Stop using kit files that are not checked", null).chevron(a)
                    .value(Kits.uncheckedCount(a) == 1 ? ui(a, R.string.build_1_game_builds_with_one) : ui(a, R.string.build_games_build_with_one, Kits.uncheckedCount(a)));
            Icons.tile((TextView) stop.view.getChildAt(0), "close");
            stop.view.setOnClickListener(Haptics.on(Haptics.Word.TICK, v -> { Kits.removeUnchecked(a); stop.view.setVisibility(View.GONE); show.run(); }));
            wrap.row(stop.view);
        }
        unsignedRows(a, wrap, changed);
        PUi.sheet(a, ui(a, R.string.setting_app_build_kits_title), wrap).setPositiveButton(ui(a, R.string.label_done), null).show();
        if (KitsAhead.running()) progress(a, after[0]);   // a download goes on: its dialog again, as it is now
    }

    /** Allow unsigned build kits' words: what it means, under the switch and in the question before it turns on */
    static final String UNSIGNED_WARNING = "An unsigned build kit is a kit file no Peanuts Native release names, from someone else or made by you. The project has not checked it. "
            + "It can make that game build or play wrongly. It cannot bring code or code patches, but it can change where the app's own hooks sit in that game's code, "
            + "for that game only. Each kit file asks before it is used, "
            + "and games that use one say Unsigned kit on their card, their page and in their logs.";

    /**
     * Allow unsigned build kits (BUILD-KITS.md, "Unsigned kits"): off by default; on asks once more with the warning. Off again deletes nothing: the kits stay,
     * unused. Remove unsigned kits when there are any. Only here and in Use a kit file…'s question: the control interface has no way to either
     */
    private static void unsignedRows(Activity a, Sheet.Body wrap, Runnable changed) {
        android.widget.Switch sw = new android.widget.Switch(a);
        sw.setText(PUi.joined(ui(a, R.string.build_allow_unsigned_build_kits), ui(a, R.string.build_off_only_kits_a_release_names, UNSIGNED_WARNING)));
        sw.setChecked(Kits.unsignedAllowed(a));
        sw.setMinHeight(PUi.dp(a, 48));
        wrap.group(sw);
        java.util.List<String> games = Kits.unsignedGames(a);
        PUi.Setting remove = new PUi.Setting(a, "", "Remove unsigned kits", null).chevron(a)
                .value(games.size() == 1 ? ui(a, R.string.build_1_game_has_one) : ui(a, R.string.build_games_have_one, games.size()));
        Icons.tile((TextView) remove.view.getChildAt(0), "close");
        remove.view.setVisibility(games.isEmpty() ? View.GONE : View.VISIBLE);
        remove.view.setOnClickListener(Haptics.on(Haptics.Word.TICK, v -> new Sheet(a).setTitle(ui(a, R.string.build_remove_unsigned_kits))
                .setMessage(ui(a, R.string.build_games_that_build_with_one_take))
                .setPositiveButton(ui(a, R.string.cheats_remove), (d, w) -> { Kits.removeUnsigned(a); remove.view.setVisibility(View.GONE); changed.run(); Library.kitsChanged(); })
                .setNegativeButton(ui(a, R.string.look_cancel), null).show()));
        wrap.row(remove.view);
        boolean[] quiet = {false};
        sw.setOnCheckedChangeListener((x, on) -> {
            if (quiet[0]) return;
            Haptics.play(x, Haptics.Word.CLICK);
            if (!on) {
                Kits.allowUnsigned(a, false);
                if (!Kits.unsignedGames(a).isEmpty())
                    new Sheet(a).setTitle(ui(a, R.string.build_unsigned_build_kits_off))
                            .setMessage(ui(a, R.string.build_the_unsigned_kits_stay_on_this)).setPositiveButton(ui(a, R.string.label_ok), null).show();
                changed.run();
                Library.kitsChanged();
                return;
            }
            new Sheet(a).setTitle(ui(a, R.string.build_allow_unsigned_build_kits_2)).setMessage(UNSIGNED_WARNING)
                    .setPositiveButton(ui(a, R.string.home_allow), (d, w) -> { Kits.allowUnsigned(a, true); changed.run(); Library.kitsChanged(); })
                    .setNegativeButton(ui(a, R.string.look_cancel), null)
                    .setOnDismissListener(d -> { quiet[0] = true; sw.setChecked(Kits.unsignedAllowed(a)); quiet[0] = false; })
                    .show();
        });
    }

    /** The player's download (KitsAhead.start; the run going on when there is one), in its dialog; after (or null): when the dialog closes. Every tap that starts
     * kit downloads comes here (this sheet, SmallerApp's yes); the daily check and a library scan stay in the background */
    static void download(Activity a, Runnable after) {
        KitsAhead.start(a, false);
        progress(a, after);
    }

    private static android.app.AlertDialog shown;   // the download's dialog while it shows: one at a time

    /**
     * The download as it is: the kits on the phone of the kits wanted, their megabytes, the game whose kit downloads now. Hide leaves it running (Build kits
     * shows it again while it runs), Cancel stops it. At its end what came, or what stopped it and the way on. after: when it closes
     */
    private static void progress(Activity a, Runnable after) {
        if (shown != null && shown.isShowing() && shown.getWindow().getDecorView().isAttachedToWindow()) return;   // (not one of an activity Android made again)
        Sheet.Body box = new Sheet.Body(a);
        TextView head = box.text("");
        head.setAccessibilityLiveRegion(View.ACCESSIBILITY_LIVE_REGION_POLITE);
        android.widget.ProgressBar bar = PUi.progress(a);
        bar.setMax(1000);
        box.group(bar);
        TextView amount = box.note(""), game = box.note("");
        android.app.AlertDialog d = PUi.sheet(a, ui(a, R.string.build_downloading_build_kits), box).setPositiveButton(ui(a, R.string.label_hide), null).setNegativeButton(ui(a, R.string.look_cancel), null).show();
        shown = d;
        android.widget.Button yes = d.getButton(android.app.AlertDialog.BUTTON_POSITIVE), no = d.getButton(android.app.AlertDialog.BUTTON_NEGATIVE);
        Runnable[] fill = new Runnable[1];
        fill[0] = () -> {
            Kits.Tally t = KitsAhead.run();
            if (a.isDestroyed() || t == null) { KitsAhead.unlisten(fill[0]); return; }
            boolean on = t.end == null;
            Sheet.title(d, on ? ui(a, R.string.build_downloading_build_kits) : ui(a, R.string.setting_app_build_kits_title));
            amount.setVisibility(on && t.of > 0 ? View.VISIBLE : View.GONE);
            game.setVisibility(on && t.now != null ? View.VISIBLE : View.GONE);
            bar.setIndeterminate(on && t.of == 0);
            bar.setProgress(t.permille());
            bar.setVisibility(on || t.end != Kits.Tally.End.OFF && t.of > 0 ? View.VISIBLE : View.GONE);
            if (on) {
                head.setText(t.stop ? ui(a, R.string.build_stopping) : t.of == 0 ? ui(a, R.string.build_checking_which_build_kits_are_missing) : ui(a, R.string.build_of_build_kits_on_this_phone, t.have, t.of));
                amount.setText(ui(a, R.string.game_of, BuildLogBundle.size(t.bytes()), BuildLogBundle.size(t.ofBytes)));
                if (t.now != null) game.setText(ui(a, R.string.build_downloading, Upstream.profiles().getOrDefault(t.now, t.now)));
                button(yes, ui(a, R.string.label_hide), d::dismiss);
                button(no, ui(a, R.string.look_cancel), t.stop ? null : () -> { KitsAhead.stop(a); fill[0].run(); });
            } else {
                long[] s = t.of > 0 ? new long[] {t.have, t.of, t.haveBytes, t.ofBytes} : Kits.status(a, KitsAhead.wanted(a));
                String here = s[0] + ui(a, R.string.build_of) + s[1] + ui(a, R.string.build_build_kits_are_on_this_phone);
                Runnable again = () -> { KitsAhead.start(a, false); fill[0].run(); };
                switch (t.end) {
                    case ALL:
                        head.setText(s[1] == 0 ? ui(a, R.string.build_none_of_your_games_has_a) : ui(a, R.string.build_all_build_kits_are_on_this, s[1], BuildLogBundle.size(s[2])));
                        button(yes, ui(a, R.string.label_done), d::dismiss); button(no, null, null);
                        break;
                    case METERED:
                        head.setText(ui(a, R.string.build_there_is_no_wi_fi_and, here));
                        button(yes, ui(a, R.string.build_use_mobile_data_this_time), () -> { KitsAhead.start(a, true); fill[0].run(); });
                        button(no, ui(a, R.string.build_wait_for_wi_fi), () -> { KitsAhead.now(a); d.dismiss(); });
                        break;
                    case OFFLINE:
                        head.setText(ui(a, R.string.build_github_could_not_be_reached_so, here));
                        button(yes, ui(a, R.string.home_try_again), again); button(no, ui(a, R.string.look_close), d::dismiss);
                        break;
                    case STOPPED:
                        head.setText(ui(a, R.string.build_stopped_the_one_that_was_downloading, here));
                        button(yes, ui(a, R.string.build_go_on), again); button(no, ui(a, R.string.look_close), d::dismiss);
                        break;
                    case OFF:
                        head.setText(ui(a, R.string.build_download_build_kits_is_off_so));
                        button(yes, ui(a, R.string.look_close), d::dismiss); button(no, null, null);
                        break;
                    default:
                        head.setText(ui(a, R.string.build_could_not_be_downloaded, (t.failed == 1 ? ui(a, R.string.build_1_build_kit) : ui(a, R.string.build_build_kits, t.failed)), here));
                        button(yes, ui(a, R.string.home_retry), again); button(no, ui(a, R.string.look_close), d::dismiss);
                        break;
                }
            }
            View f = d.getCurrentFocus();
            if (f == null || !f.isShown() || !f.isEnabled()) yes.requestFocus();   // a controller keeps a button to press
        };
        KitsAhead.listen(fill[0]);
        d.setOnDismissListener(x -> { KitsAhead.unlisten(fill[0]); if (shown == d) shown = null; if (after != null) after.run(); });
        fill[0].run();
    }

    /** One of the dialog's buttons as the state wants it: its word and what it does; label null: hidden, r null: shown, not pressable */
    private static void button(android.widget.Button b, String label, Runnable r) {
        b.setVisibility(label == null ? View.GONE : View.VISIBLE);
        if (label != null) b.setText(label);
        b.setEnabled(r != null);
        b.setOnClickListener(r == null ? null : Haptics.on(Haptics.Word.TICK, v -> r.run()));
    }
}
