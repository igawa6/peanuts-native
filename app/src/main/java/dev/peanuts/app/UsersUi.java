package dev.peanuts.app;

import static dev.peanuts.ui.AppText.ui;

import android.app.Activity;
import android.text.InputType;
import android.widget.EditText;
import android.widget.FrameLayout;
import android.widget.Toast;

import java.util.List;

/**
 * Settings › Users: the console's users (Users) as a list; tap one to rename it, make it the user games start with, or remove it; Add user makes a new one.
 * A game that keeps a save per user (Super Mario Bros. Wonder's save files) offers them in its user selector (UserPicker), each with a save of its own.
 */
final class UsersUi {
    private UsersUi() {}

    /** The row's value: how many users and who games start with */
    static String summary(Activity a) {
        List<Users.User> l = Users.list(a); String def = Users.defaultUid(a);
        String name = l.get(0).name; for (Users.User u : l) if (u.uid.equals(def)) name = u.name;
        return l.size() == 1 ? name : ui(a, R.string.files_users_games_start_with, l.size(), name);
    }

    static void dialog(Activity a, Runnable changed) {
        List<Users.User> l = Users.list(a); String def = Users.defaultUid(a);
        String[] items = new String[l.size()];
        for (int i = 0; i < l.size(); i++) items[i] = l.get(i).name + (l.get(i).uid.equals(def) ? ui(a, R.string.files_games_start_with_this_user) : "");
        dev.peanuts.ui.Sheet b = new dev.peanuts.ui.Sheet(a);
        b.setTitle(ui(a, R.string.setting_users_users_title)).setItems(items, (d, w) -> user(a, l.get(w), changed)).setNegativeButton(ui(a, R.string.look_close), null);
        if (l.size() < Users.MAX) b.setPositiveButton(ui(a, R.string.files_add_user), (d, w) -> name(a, "Add user", "", n -> { Users.add(a, n); changed.run(); dialog(a, changed); }));
        b.show();
    }

    private static void user(Activity a, Users.User u, Runnable changed) {
        boolean first = u.uid.equals(Users.FIRST), isDef = u.uid.equals(Users.defaultUid(a));
        String[] items = first ? new String[] {ui(a, R.string.label_rename), ui(a, R.string.files_games_start_with_this_user_2)} : new String[] {ui(a, R.string.label_rename), ui(a, R.string.files_games_start_with_this_user_2), ui(a, R.string.cheats_remove)};
        new dev.peanuts.ui.Sheet(a).setTitle(u.name).setItems(items, (d, w) -> {
            if (w == 0) name(a, "Rename", u.name, n -> { Users.rename(a, u.uid, n); changed.run(); dialog(a, changed); });
            else if (w == 1) { if (!isDef) Users.setDefault(a, u.uid); changed.run(); dialog(a, changed); }
            else Ui.confirmDanger(a, ui(a, R.string.home_remove, u.name), ui(a, R.string.files_games_no_longer_offer_this_user, u.uid.substring(0, 8)), ui(a, R.string.cheats_remove), () -> { Users.remove(a, u.uid); changed.run(); dialog(a, changed); });
        }).setNegativeButton(ui(a, R.string.look_back), (d, w) -> dialog(a, changed)).show();
    }

    private static void name(Activity a, String title, String initial, java.util.function.Consumer<String> done) {
        EditText f = new EditText(a);
        f.setSingleLine(true); f.setInputType(InputType.TYPE_CLASS_TEXT | InputType.TYPE_TEXT_FLAG_CAP_WORDS);
        f.setText(initial); f.setSelection(f.getText().length()); f.setHint(ui(a, R.string.files_name));
        FrameLayout box = new FrameLayout(a);
        box.addView(f);
        new dev.peanuts.ui.Sheet(a).setTitle(title).setView(box).setPositiveButton(ui(a, R.string.label_ok), (d, w) -> {
            String n = Users.clean(f.getText().toString());
            if (n.isEmpty()) { dev.peanuts.ui.Toasts.makeText(a, ui(a, R.string.files_a_user_needs_a_name), Toast.LENGTH_SHORT).show(); return; }
            done.accept(n);
        }).setNegativeButton(ui(a, R.string.look_cancel), null).show();
    }
}
