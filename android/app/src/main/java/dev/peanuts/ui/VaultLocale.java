package dev.peanuts.ui;

import android.app.Activity;
import android.app.AlertDialog;
import android.content.Context;
import android.content.DialogInterface;
import android.content.SharedPreferences;
import android.graphics.Rect;
import android.text.Spanned;
import android.text.method.TransformationMethod;
import android.text.style.ClickableSpan;
import android.view.View;
import android.widget.EditText;
import android.widget.TextView;
import java.io.BufferedReader;
import java.io.InputStreamReader;
import java.nio.charset.StandardCharsets;
import java.util.Collections;
import java.util.HashMap;
import java.util.Map;

/** Display-only localization. The upstream English strings are also routing keys.
 * Never translate stored settings, paths, game names, build IDs or native logs. */
public final class VaultLocale {
    private VaultLocale() {}
    private static final String PREF = "vault_interface";
    private static final String KEY = "language";
    private static volatile Map<String, String> dictionary;
    private static volatile String selected;

    @SuppressWarnings("deprecation")
    private static SharedPreferences prefs(Context c) {
        return c.getSharedPreferences(PREF, Context.MODE_MULTI_PROCESS);
    }

    public static boolean portuguese(Context c) {
        if (!VaultStyle.active()) return false;
        String lang = selected;
        if (lang == null) selected = lang = prefs(c).getString(KEY, "pt-BR");
        return !"en".equals(lang);
    }

    public static void refresh(Context c) {
        if (VaultStyle.active()) selected = prefs(c).getString(KEY, "pt-BR");
    }

    public static String label(Context c) {
        return portuguese(c) ? "Português (Brasil)" : "English";
    }

    public static void choose(Activity a) {
        new AlertDialog.Builder(a)
                .setTitle("Idioma do aplicativo / App language")
                .setSingleChoiceItems(new String[]{"Português (Brasil)", "English"}, portuguese(a) ? 0 : 1,
                    (d, which) -> {
                        boolean changed = portuguese(a) != (which == 0);
                        String lang = which == 0 ? "pt-BR" : "en";
                        if (changed && prefs(a).edit().putString(KEY, lang).commit()) {
                            selected = lang;
                            d.dismiss();
                            a.recreate();
                        } else d.dismiss();
                    }).setNegativeButton(portuguese(a) ? "Cancelar" : "Cancel", null).show();
    }

    private static Map<String, String> words(Context c) {
        Map<String, String> result = dictionary;
        if (result != null) return result;
        synchronized (VaultLocale.class) {
            if (dictionary != null) return dictionary;
            Map<String, String> map = new HashMap<>();
            int id = c.getResources().getIdentifier("vault_pt_br", "raw", c.getPackageName());
            if (id != 0) try (BufferedReader r = new BufferedReader(new InputStreamReader(
                    c.getResources().openRawResource(id), StandardCharsets.UTF_8))) {
                for (String line; (line = r.readLine()) != null;) {
                    int tab = line.indexOf('\t');
                    if (tab > 0) map.put(line.substring(0, tab), line.substring(tab + 1));
                }
            } catch (java.io.IOException e) {
                android.util.Log.w("VaultLocale", "Cannot read UI translations", e);
            }
            dictionary = Collections.unmodifiableMap(map);
            return dictionary;
        }
    }

    public static CharSequence tr(Context c, CharSequence source) {
        if (source == null || !portuguese(c) || source.length() == 0) return source;
        if (source instanceof Spanned && ((Spanned) source).getSpans(0, source.length(), ClickableSpan.class).length > 0) return source;
        String s = source.toString();
        Map<String, String> map = words(c);
        String match = map.get(s);
        if (match != null) return match;
        if (s.startsWith("Supported update: ")) return "Atualização compatível: " + s.substring("Supported update: ".length());
        if (s.startsWith("Title ID: ")) return "ID do jogo: " + s.substring("Title ID: ".length());
        if (s.startsWith("Finding the shaders: ")) return "Localizando shaders: " + progress(s.substring("Finding the shaders: ".length()));
        if (s.startsWith("Making shaders for this phone: ")) return "Preparando shaders para este celular: " + progress(s.substring("Making shaders for this phone: ".length()));
        if (s.startsWith("Converting the game's code: ")) return "Convertendo o código do jogo: " + progress(s.substring("Converting the game's code: ".length()));
        if (s.startsWith("Importing the game: ")) return "Importando o jogo: " + progress(s.substring("Importing the game: ".length()));
        if (s.startsWith("Stopped at making shaders for this phone: ")) return "Preparação de shaders interrompida: " + progress(s.substring("Stopped at making shaders for this phone: ".length()));
        if (s.startsWith("About ") && s.endsWith(" left")) return progress(s);
        if (s.matches("[0-9.,]+ shaders (left|to make).*")) return progress(s);
        if (s.matches("[0-9.,]+ %.*shaders.*")) return progress(s);
        if (s.matches("(All|Building|Ready|Hidden|New) +[0-9]+")) {
            int at = s.indexOf(' '); return map.getOrDefault(s.substring(0, at), s.substring(0, at)) + s.substring(at);
        }
        if (s.startsWith("Default (") && s.endsWith(")")) return "Padrão (" + tr(c, s.substring(9, s.length()-1)) + ")";
        if (s.startsWith("Recommended (") && s.endsWith(")")) return "Recomendado (" + tr(c, s.substring("Recommended (".length(), s.length()-1)) + ")";
        if (s.startsWith("this game\'s: ")) return "do jogo: " + tr(c, s.substring("this game\'s: ".length()));
        if (s.startsWith("Restart the game to apply ") && s.endsWith(".")) return "Reinicie o jogo para aplicar " + tr(c, s.substring("Restart the game to apply ".length(), s.length()-1)) + ".";
        if (s.endsWith(", unavailable for this game")) return tr(c, s.substring(0, s.length()-", unavailable for this game".length())) + ", indisponível para este jogo";
        if (s.startsWith("Settings: ")) return "Configurações: " + tr(c, s.substring("Settings: ".length()));
        if (s.startsWith("Build with update ")) return "Preparar com atualização " + s.substring("Build with update ".length());
        if (s.startsWith("Added by you: ")) return "Adicionado por você: " + s.substring("Added by you: ".length());
        if (s.startsWith("●  ")) return "●  " + tr(c, s.substring("●  ".length()));
        // Joined UI summaries: translate individual known phrases without rewriting paths or identifiers.
        for (String delimiter : new String[]{" · ", ", ", "\n"}) {
            if (!s.contains(delimiter)) continue;
            String[] parts = s.split(java.util.regex.Pattern.quote(delimiter), -1);
            boolean changed = false;
            for (int i = 0; i < parts.length; i++) {
                String p = map.get(parts[i]);
                if (p != null) { parts[i] = p; changed = true; }
            }
            if (changed) return String.join(delimiter, parts);
        }
        return source;
    }

    private static String progress(String s) {
        return s.replace("looking for packed files among ", "buscando arquivos compactados entre ")
            .replace("reading all ", "lendo os ")
            .replace("of the game's files", "arquivos do jogo")
            .replace("files", "arquivos").replace("shaders to make", "shaders a preparar")
            .replace("shaders left", "shaders restantes").replace(" of ", " de ")
            .replace("step ", "etapa ").replace("Tap Resume to go on from there.", "Toque em Retomar para continuar.")
            .replace("under a minute left", "menos de um minuto restante")
            .replace("About ", "Cerca de ").replace("about ", "cerca de ")
            .replace(" minutes left", " minutos restantes").replace(" minute left", " minuto restante")
            .replace(" min left", " min restantes").replace(" left", " restantes");
    }

    public static CharSequence[] choices(Context c, CharSequence[] items) {
        if (items == null || !portuguese(c)) return items;
        CharSequence[] out = items.clone();
        for (int i = 0; i < out.length; i++) out[i] = tr(c, out[i]);
        return out;
    }

    /** Keep getText() in English for SettingsSections, GameAreas and existing comparisons.
     * Install after single-line/all-caps setup, which may replace transformations. */
    public static void localize(TextView t) {
        if (!VaultStyle.active() || t instanceof EditText || t.getTransformationMethod() instanceof Display) return;
        t.addOnAttachStateChangeListener(new View.OnAttachStateChangeListener() {
            @Override public void onViewAttachedToWindow(View v) { install(t); }
            @Override public void onViewDetachedFromWindow(View v) {}
        });
        if (t.isAttachedToWindow()) install(t);
    }

    private static void install(TextView t) {
        if (t.isTextSelectable() || !portuguese(t.getContext())) return;
        TransformationMethod old = t.getTransformationMethod();
        if (old instanceof Display) return;
        t.setTransformationMethod(new Display(old));
    }

    private static final class Display implements TransformationMethod {
        private final TransformationMethod original;
        Display(TransformationMethod original) { this.original = original; }
        @Override public CharSequence getTransformation(CharSequence source, View view) {
            CharSequence translated = tr(view.getContext(), source);
            return original == null ? translated : original.getTransformation(translated, view);
        }
        @Override public void onFocusChanged(View v, CharSequence s, boolean focused, int direction, Rect previous) {
            if (original != null) original.onFocusChanged(v, s, focused, direction, previous);
        }
    }

    /** Dialog labels are presentation strings; keep the caller's original option indices. */
    public static class Builder extends AlertDialog.Builder {
        public Builder(Context c) { super(c); }
        public Builder(Context c, int theme) { super(c, theme); }
        @Override public Builder setTitle(CharSequence s) { super.setTitle(tr(getContext(), s)); return this; }
        @Override public Builder setMessage(CharSequence s) { super.setMessage(tr(getContext(), s)); return this; }
        @Override public Builder setPositiveButton(CharSequence s, DialogInterface.OnClickListener l) { super.setPositiveButton(tr(getContext(), s), l); return this; }
        @Override public Builder setNegativeButton(CharSequence s, DialogInterface.OnClickListener l) { super.setNegativeButton(tr(getContext(), s), l); return this; }
        @Override public Builder setNeutralButton(CharSequence s, DialogInterface.OnClickListener l) { super.setNeutralButton(tr(getContext(), s), l); return this; }
        @Override public Builder setItems(CharSequence[] s, DialogInterface.OnClickListener l) { super.setItems(choices(getContext(), s), l); return this; }
        @Override public Builder setSingleChoiceItems(CharSequence[] s, int at, DialogInterface.OnClickListener l) { super.setSingleChoiceItems(choices(getContext(), s), at, l); return this; }
        @Override public Builder setMultiChoiceItems(CharSequence[] s, boolean[] checked, DialogInterface.OnMultiChoiceClickListener l) { super.setMultiChoiceItems(choices(getContext(), s), checked, l); return this; }
    }
}
