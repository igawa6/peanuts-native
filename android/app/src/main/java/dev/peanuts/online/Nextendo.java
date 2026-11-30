package dev.peanuts.online;

import android.app.Activity;
import android.app.Application;
import android.content.Context;
import android.content.Intent;
import android.net.Uri;
import android.os.Handler;
import android.os.Looper;
import android.security.keystore.KeyGenParameterSpec;
import android.security.keystore.KeyProperties;
import android.util.Base64;
import android.util.Log;

import org.json.JSONObject;

import java.io.BufferedReader;
import java.io.ByteArrayOutputStream;
import java.io.File;
import java.io.FileOutputStream;
import java.io.InputStream;
import java.io.InputStreamReader;
import java.io.OutputStream;
import java.net.HttpURLConnection;
import java.net.InetAddress;
import java.net.ServerSocket;
import java.net.Socket;
import java.net.SocketTimeoutException;
import java.net.URL;
import java.net.URLEncoder;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.security.KeyStore;
import java.security.MessageDigest;
import java.security.SecureRandom;
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.atomic.AtomicBoolean;
import java.util.function.Consumer;

import javax.crypto.Cipher;
import javax.crypto.KeyGenerator;
import javax.crypto.SecretKey;
import javax.crypto.spec.GCMParameterSpec;

/**
 * PEANUTS: the Nextendo Network account, Online's side of Play together (peanuts/docs/PLAY-TOGETHER.md; dm/peanuts/net/README.md). No UI here (contract 2):
 * the frontend shows {@link #status}, calls {@link #signIn}, {@link #signOut} and shows {@link #CONSENT}; PlayMode calls {@link #prepare} before a start and
 * takes {@link #envLines} for it (contract 1).
 *
 * The sign-in is OAuth 2.0 Authorization Code with PKCE in the browser (the password is only ever typed on nextendo.network), with a loopback redirect on a free
 * port picked at each sign-in (Nextendo does not compare a loopback redirect's port: its integration guide, wiki.nextendo.network/integration). It asks for
 * game.matchmaking, the only scope that gives a game token, and identity (the account's name). The client is the builder's own public application from
 * nextendo.network/developers (-PnxNextendoClientId, registered with the redirect http://127.0.0.1/callback); a build without one has no sign-in.
 *
 * Tokens: an access token lasts 1 h, the refresh token 30 days and is replaced at each use, the game token 24 h. Every refresh runs under one lock and only in the
 * launcher's process; the game's process (:game) only reads what was stored. A start gets the game token only with at least 4 h left (OnlineStatus.MIN_TOKEN_MS),
 * else it starts offline. A 429 is honoured: nothing is asked again before its Retry-After. The refresh token and the game token are kept in this app's files,
 * encrypted with a key in the Android Keystore; with the PID they are credentials: never logged, never shown. Sign-out revokes the refresh token.
 */
public final class Nextendo {
    static final String TAG = "peanuts-online";
    private static final String CLIENT_ID = dev.nxnative.android.BuildConfig.NEXTENDO_CLIENT_ID;   // public (PKCE, no secret); empty: no application in this build
    private static final String BASE = "https://nextendo.network";
    static final String SCOPES = "game.matchmaking identity";
    private static final int SIGN_IN_TIMEOUT_MS = 5 * 60 * 1000, HTTP_TIMEOUT_MS = 20_000;
    private static final long REFRESH_BELOW_MS = 12 * 3600_000L;   // prepare() gets a new game token when the kept one has less than this left
    private static final String DIR = "nextendo", K_REFRESH = "refresh", K_GAME = "game", K_REFUSED = "refused", K_WAIT = "wait", K_COUNTRY = "country", KEY_ALIAS = "peanuts_nextendo";
    private static final Handler UI = new Handler(Looper.getMainLooper());
    private static final AtomicBoolean busy = new AtomicBoolean();
    private static final Object TOKENS = new Object();   // every refresh, and every write of the tokens, under this

    /** What the frontend shows before the first online start (Play together's online consent screen) */
    public static final String CONSENT = "Online play connects this game to Nextendo Network (nextendo.network), an independent community service that is not "
            + "affiliated with Peanuts Native or Nintendo. Nextendo receives your Nextendo account, the game and its version, and your internet address. In a match, "
            + "the other players' consoles and phones connect to yours directly and see your player name and internet address. Nextendo's own rules and privacy "
            + "policy apply to what you do there. Only games verified for online play go online; every other game stays offline.";

    private Nextendo() {}

    // ---------- what the frontend asks ----------
    /** This build has a Nextendo application to sign in with (-PnxNextendoClientId) */
    public static boolean configured() { return !CLIENT_ID.isEmpty(); }
    /** A sign-in or a refresh is running */
    public static boolean working() { return busy.get(); }
    /** The signed-in account's Nextendo username (from its last game token), "" when not known yet, null when signed out */
    public static String username(Context c) {
        if (load(c, K_REFRESH) == null) return null;
        JSONObject g = gameToken(c);
        return g == null ? "" : g.optString("username", "");
    }

    /**
     * The account's country for online play, an ISO 3166-1 alpha-2 code (PN_NEXTENDO_COUNTRY: the flag Mario Kart 8 Deluxe shows by a player's name; it goes to
     * verified builds only, with the account): the one chosen, else the phone's, else null. The player's name is not here: games take it from Settings › Users
     */
    public static String country(Context c) {
        String cc = load(c, K_COUNTRY);
        if (cc == null) cc = java.util.Locale.getDefault().getCountry();
        return cc != null && cc.matches("[A-Z]{2}") ? cc : null;
    }
    /** Whether a country was chosen (else the phone's is used) */
    public static boolean countryChosen(Context c) { return load(c, K_COUNTRY) != null; }
    /** Chooses the country (two capital letters); null or anything else goes back to the phone's */
    public static void country(Context c, String cc) {
        try { if (cc != null && cc.matches("[A-Z]{2}")) store(c, K_COUNTRY, cc); else remove(c, K_COUNTRY); }
        catch (Exception e) { Log.w(TAG, "country: " + e.getClass().getSimpleName()); }
    }

    /** Whether the title can start online now, and why not (contract 2). Reads only what is stored: never the network, fine on the UI thread */
    public static OnlineStatus status(Context c, String titleId) {
        JSONObject refused = json(load(c, K_REFUSED));
        OnlineStatus.Reason r = null;
        if (refused != null) try { r = OnlineStatus.Reason.valueOf(refused.optString("reason")); } catch (IllegalArgumentException ignored) { /* an older value */ }
        String detail = refused == null ? null : refused.optString("words", null);
        long wait = waitLeft(c);
        if (wait > 0) detail = "Nextendo asked to wait " + (wait + 999) / 1000 + " s before asking again";
        return OnlineStatus.decide(configured(), load(c, K_REFRESH) != null, titleId, buildOf(c, titleId), tokenMsLeft(c), r, detail);
    }

    /** main's build ID as the launcher records it for the title (PN_BUILD_ID, dev.peanuts.build.GameEnv.ensureBuildId), or null */
    static String buildOf(Context c, String titleId) { return dev.peanuts.build.GameEnv.buildId(c, titleId); }

    // ---------- a start (PlayMode) ----------
    /**
     * Before an online start, in the launcher's process: a new game token when the kept one has less than 12 h left, then done gets the title's status on the UI
     * thread. A start whose status is not available afterwards starts offline. Outside the launcher's process nothing is refreshed: done gets the status as it is.
     */
    public static void prepare(Context c, String titleId, Consumer<OnlineStatus> done) {
        Context app = c.getApplicationContext();
        if (!launcherProcess(app) || load(app, K_REFRESH) == null || tokenMsLeft(app) > REFRESH_BELOW_MS || waitLeft(app) > 0 || !busy.compareAndSet(false, true)) {
            OnlineStatus s = status(app, titleId); UI.post(() -> done.accept(s)); return;
        }
        new Thread(() -> {
            try { synchronized (TOKENS) { String a = refreshLocked(app); if (a != null) fetchGameToken(app, a); } }
            catch (Exception e) { Log.w(TAG, "refresh: " + e.getClass().getSimpleName()); }
            busy.set(false);
            OnlineStatus s = status(app, titleId);
            Log.i(TAG, "online status for " + titleId + ": " + s.reason);
            UI.post(() -> done.accept(s));
        }, "nextendo-refresh").start();
    }

    /**
     * The environment lines that put one start of the title online (contract 1: PlayMode writes them; dm/peanuts/net reads them): PN_ONLINE=1 and the account,
     * only when {@link #status} is available, so with a verified build, an account and a game token with at least 4 h left. Otherwise none: the start is offline.
     * Reads only what is stored (the game's process may call it).
     */
    public static List<String> envLines(Context c, String titleId) {
        List<String> out = new ArrayList<>();
        OnlineStatus s = status(c, titleId);
        if (!s.available()) { Log.i(TAG, "this start is offline: " + s.reason); return out; }
        JSONObject g = gameToken(c);
        if (g == null) return out;
        out.add("PN_ONLINE=1");
        out.add("PN_NEXTENDO_PID=" + g.optLong("pid"));
        out.add("PN_NEXTENDO_TOKEN=" + g.optString("token"));
        String cc = country(c);
        if (cc != null) out.add("PN_NEXTENDO_COUNTRY=" + cc);
        return out;
    }

    // ---------- sign in / out ----------
    /** Opens the sign-in page in the browser and waits for its answer on a loopback port; done gets null or why not, on the UI thread */
    public static void signIn(Activity a, Consumer<String> done) {
        if (!configured()) { done.accept("this build has no Nextendo application (build it with -PnxNextendoClientId)"); return; }
        if (!launcherProcess(a)) { done.accept("the sign-in runs in the launcher only"); return; }
        if (!busy.compareAndSet(false, true)) { done.accept("a sign-in or a refresh is already running"); return; }
        Context app = a.getApplicationContext();
        new Thread(() -> {
            String r;
            try { r = runSignIn(a, app); } catch (Exception e) { r = e.getClass().getSimpleName(); Log.w(TAG, "sign-in: " + e.getClass().getSimpleName()); }
            busy.set(false);
            String why = r;
            UI.post(() -> done.accept(why));
        }, "nextendo-signin").start();
    }

    /** Forgets the account here, and revokes its refresh token at Nextendo in the background */
    public static void signOut(Context c) {
        Context app = c.getApplicationContext();
        String rt;
        synchronized (TOKENS) { rt = load(app, K_REFRESH); for (String k : new String[] {K_REFRESH, K_GAME, K_REFUSED, K_WAIT}) remove(app, k); }
        if (rt != null) new Thread(() -> {
            try { form("/api/oauth/revoke", "token=" + enc(rt) + "&token_type_hint=refresh_token&client_id=" + enc(CLIENT_ID), "revoke", app); }   // always 200 (Nextendo's guide)
            catch (Exception e) { Log.w(TAG, "revoke: " + e.getClass().getSimpleName()); }
        }, "nextendo-revoke").start();
    }

    private static String runSignIn(Activity a, Context app) throws Exception {
        String verifier = random(32), state = random(24);
        String challenge = b64url(MessageDigest.getInstance("SHA-256").digest(verifier.getBytes(StandardCharsets.US_ASCII)));
        try (ServerSocket server = new ServerSocket(0, 4, InetAddress.getByName("127.0.0.1"))) {   // a free port, picked now
            String redirect = "http://127.0.0.1:" + server.getLocalPort() + "/callback";
            server.setSoTimeout(SIGN_IN_TIMEOUT_MS);
            Uri url = Uri.parse(BASE + "/api/oauth/authorize").buildUpon()
                    .appendQueryParameter("response_type", "code").appendQueryParameter("client_id", CLIENT_ID)
                    .appendQueryParameter("redirect_uri", redirect).appendQueryParameter("scope", SCOPES)
                    .appendQueryParameter("state", state).appendQueryParameter("code_challenge", challenge)
                    .appendQueryParameter("code_challenge_method", "S256").build();
            UI.post(() -> a.startActivity(new Intent(Intent.ACTION_VIEW, url)));
            while (true) {
                Socket s;
                try { s = server.accept(); } catch (SocketTimeoutException e) { return "no answer from the browser within 5 minutes"; }
                Uri cb;
                try { cb = readCallback(s, state); } finally { s.close(); }
                if (cb == null) continue;   // /favicon.ico and the like
                if (cb.getQueryParameter("error") != null) return "Nextendo refused: " + cb.getQueryParameter("error");
                if (!state.equals(cb.getQueryParameter("state"))) return "the answer did not match this sign-in";
                String code = cb.getQueryParameter("code");
                if (code == null) return "no code in Nextendo's answer";
                synchronized (TOKENS) {
                    JSONObject t = form("/api/oauth/token", "grant_type=authorization_code&code=" + enc(code) + "&client_id=" + enc(CLIENT_ID)
                            + "&redirect_uri=" + enc(redirect) + "&code_verifier=" + enc(verifier), "sign-in", app);
                    if (t == null || t.optString("refresh_token").isEmpty() || t.optString("access_token").isEmpty()) return "Nextendo gave no tokens";
                    store(app, K_REFRESH, t.getString("refresh_token"));
                    remove(app, K_REFUSED);
                    return fetchGameToken(app, t.getString("access_token")) ? null : "signed in, but Nextendo gave no game token" + refusedWords(app);
                }
            }
        }
    }

    /** The callback's URI (null for any other request), after answering the browser with a short page */
    private static Uri readCallback(Socket s, String state) throws Exception {
        s.setSoTimeout(10_000);
        String line = new BufferedReader(new InputStreamReader(s.getInputStream(), StandardCharsets.UTF_8)).readLine();
        String target = line == null ? null : line.split(" ").length > 1 ? line.split(" ")[1] : null;
        Uri u = target == null ? null : Uri.parse("http://127.0.0.1" + target);
        boolean cb = u != null && "/callback".equals(u.getPath()), ok = cb && u.getQueryParameter("code") != null && state.equals(u.getQueryParameter("state"));
        String page = "<!doctype html><html><head><meta charset=\"utf-8\"><meta name=\"viewport\" content=\"width=device-width\"></head>"
                + "<body style=\"font-family:sans-serif;text-align:center;padding:40px\">"
                + (ok ? "<h2>Peanuts Native: signed in</h2><p>You can go back to Peanuts Native now.</p>" : cb ? "<h2>Peanuts Native: sign-in not completed</h2>" : "")
                + "</body></html>";
        byte[] body = page.getBytes(StandardCharsets.UTF_8);
        OutputStream o = s.getOutputStream();
        o.write(((cb ? "HTTP/1.1 200 OK" : "HTTP/1.1 404 Not Found") + "\r\nContent-Type: text/html; charset=utf-8\r\nContent-Length: " + body.length
                + "\r\nConnection: close\r\n\r\n").getBytes(StandardCharsets.US_ASCII));
        o.write(body); o.flush();
        return cb ? u : null;
    }

    // ---------- tokens (callers hold TOKENS) ----------
    /** A new access token from the refresh token, which Nextendo replaces at each use; null when there is none or Nextendo refused (an expired refresh token signs out) */
    private static String refreshLocked(Context app) throws Exception {
        String rt = load(app, K_REFRESH);
        if (rt == null) return null;
        int[] http = new int[1];
        JSONObject t = form("/api/oauth/token", "grant_type=refresh_token&refresh_token=" + enc(rt) + "&client_id=" + enc(CLIENT_ID), "refresh", app, http);
        if (t == null) {
            if (http[0] == 400 || http[0] == 401) { Log.w(TAG, "the refresh token was refused: signed out"); remove(app, K_REFRESH); remove(app, K_GAME); }   // invalid_grant: expired, or an older one reused
            return null;
        }
        if (!t.optString("refresh_token").isEmpty()) store(app, K_REFRESH, t.getString("refresh_token"));
        return t.optString("access_token", null);
    }

    private static boolean fetchGameToken(Context app, String access) throws Exception {
        if (access == null || access.isEmpty()) return false;
        HttpURLConnection h = open("/api/nex-token");
        h.setRequestProperty("Authorization", "Bearer " + access);
        int[] http = new int[1]; String[] words = new String[1];
        JSONObject j = answer(h, "game token", app, http, words);
        if (j == null || j.optString("nex_token").isEmpty() || j.optLong("pid") == 0) {
            OnlineStatus.Reason r = OnlineStatus.refusal(http[0], words[0]);
            if (r != null) store(app, K_REFUSED, new JSONObject().put("reason", r.name()).put("words", words[0] == null ? "" : words[0]).toString());
            return false;
        }
        long ttl = j.optLong("expires_in", 24 * 3600);
        store(app, K_GAME, new JSONObject().put("pid", j.getLong("pid")).put("token", j.getString("nex_token")).put("username", j.optString("username"))
                .put("exp", System.currentTimeMillis() + ttl * 1000).toString());
        remove(app, K_REFUSED);
        Log.i(TAG, "game token received, valid " + ttl / 3600 + " h");
        return true;
    }

    private static JSONObject gameToken(Context c) { return json(load(c, K_GAME)); }
    private static long tokenMsLeft(Context c) { JSONObject g = gameToken(c); return g == null ? 0 : Math.max(0, g.optLong("exp") - System.currentTimeMillis()); }
    private static String refusedWords(Context c) { JSONObject r = json(load(c, K_REFUSED)); return r == null ? "" : " (" + r.optString("reason") + ")"; }

    /** The refreshes and the sign-in run in the launcher's own process only (#1195): the game's process (:game) reads what the launcher stored */
    static boolean launcherProcess(Context c) { return c.getPackageName().equals(Application.getProcessName()); }

    // ---------- HTTP ----------
    private static HttpURLConnection open(String path) throws Exception {
        HttpURLConnection h = (HttpURLConnection) new URL(BASE + path).openConnection();
        h.setConnectTimeout(HTTP_TIMEOUT_MS); h.setReadTimeout(HTTP_TIMEOUT_MS);
        h.setRequestProperty("X-Nextendo-Client-Id", CLIENT_ID);
        h.setRequestProperty("Accept", "application/json");
        return h;
    }
    private static JSONObject form(String path, String body, String what, Context app) throws Exception { return form(path, body, what, app, new int[1]); }
    private static JSONObject form(String path, String body, String what, Context app, int[] http) throws Exception {
        if (waitLeft(app) > 0) { Log.w(TAG, what + ": not asked, Nextendo's Retry-After has not passed"); return null; }
        HttpURLConnection h = open(path);
        h.setRequestMethod("POST"); h.setDoOutput(true);
        h.setRequestProperty("Content-Type", "application/x-www-form-urlencoded");
        try (OutputStream o = h.getOutputStream()) { o.write(body.getBytes(StandardCharsets.UTF_8)); }
        return answer(h, what, app, http, new String[1]);
    }
    /** The answer as JSON, or null with its HTTP status in http[0] and Nextendo's error words in words[0]. A 429 keeps its Retry-After (K_WAIT) */
    private static JSONObject answer(HttpURLConnection h, String what, Context app, int[] http, String[] words) throws Exception {
        int code = h.getResponseCode(); http[0] = code;
        if (code == 429) {
            long s = 60; try { s = Math.max(1, Long.parseLong(h.getHeaderField("Retry-After").trim())); } catch (RuntimeException ignored) { /* no or a date: a minute */ }
            store(app, K_WAIT, Long.toString(System.currentTimeMillis() + s * 1000));
            Log.w(TAG, what + ": Nextendo's rate limit (429), asked to wait " + s + " s");
        }
        InputStream in = code < 400 ? h.getInputStream() : h.getErrorStream();
        ByteArrayOutputStream b = new ByteArrayOutputStream();
        if (in != null) { byte[] buf = new byte[4096]; int n; while ((n = in.read(buf)) > 0) b.write(buf, 0, n); in.close(); }
        h.disconnect();
        if (code >= 400) {
            JSONObject e = json(b.toString("UTF-8"));   // only its error and message words are kept: an error can echo what was sent
            words[0] = e == null ? null : (e.optString("error", "") + " " + e.optString("error_description", e.optString("message", ""))).trim();
            Log.w(TAG, what + " request refused (HTTP " + code + ")");
            return null;
        }
        return json(b.toString("UTF-8"));
    }
    private static long waitLeft(Context c) { String w = load(c, K_WAIT); try { return w == null ? 0 : Math.max(0, Long.parseLong(w) - System.currentTimeMillis()); } catch (NumberFormatException e) { return 0; } }
    private static JSONObject json(String s) { try { return s == null || s.isEmpty() ? null : new JSONObject(s); } catch (Exception e) { return null; } }
    private static String enc(String s) throws Exception { return URLEncoder.encode(s, "UTF-8"); }

    // ---------- storage: one small file per value in the app's own files, AES-GCM with a key in the Android Keystore ----------
    // Files, not SharedPreferences: the game's process reads them fresh at each start, while a preferences object keeps the copy it read first
    private static File file(Context c, String k) { return new File(new File(c.getApplicationContext().getFilesDir(), DIR), k); }
    private static SecretKey key() throws Exception {
        KeyStore ks = KeyStore.getInstance("AndroidKeyStore"); ks.load(null);
        if (ks.containsAlias(KEY_ALIAS)) return ((KeyStore.SecretKeyEntry) ks.getEntry(KEY_ALIAS, null)).getSecretKey();
        KeyGenerator g = KeyGenerator.getInstance(KeyProperties.KEY_ALGORITHM_AES, "AndroidKeyStore");
        g.init(new KeyGenParameterSpec.Builder(KEY_ALIAS, KeyProperties.PURPOSE_ENCRYPT | KeyProperties.PURPOSE_DECRYPT)
                .setBlockModes(KeyProperties.BLOCK_MODE_GCM).setEncryptionPaddings(KeyProperties.ENCRYPTION_PADDING_NONE).build());
        return g.generateKey();
    }
    private static void store(Context c, String k, String v) throws Exception {
        Cipher ci = Cipher.getInstance("AES/GCM/NoPadding"); ci.init(Cipher.ENCRYPT_MODE, key());
        byte[] iv = ci.getIV(), ct = ci.doFinal(v.getBytes(StandardCharsets.UTF_8));
        File f = file(c, k), tmp = new File(f.getPath() + ".new");
        if (!f.getParentFile().isDirectory() && !f.getParentFile().mkdirs()) throw new java.io.IOException("cannot make " + f.getParent());
        try (FileOutputStream o = new FileOutputStream(tmp)) {
            o.write((Base64.encodeToString(iv, Base64.NO_WRAP) + ":" + Base64.encodeToString(ct, Base64.NO_WRAP)).getBytes(StandardCharsets.US_ASCII));
            o.getFD().sync();
        }
        if (!tmp.renameTo(f)) throw new java.io.IOException("cannot replace " + f);
    }
    private static String load(Context c, String k) {
        File f = file(c, k);
        if (!f.isFile()) return null;
        try {
            String s = new String(Files.readAllBytes(f.toPath()), StandardCharsets.US_ASCII);
            if (s.indexOf(':') < 0) return null;
            Cipher ci = Cipher.getInstance("AES/GCM/NoPadding");
            ci.init(Cipher.DECRYPT_MODE, key(), new GCMParameterSpec(128, Base64.decode(s.substring(0, s.indexOf(':')), Base64.NO_WRAP)));
            return new String(ci.doFinal(Base64.decode(s.substring(s.indexOf(':') + 1), Base64.NO_WRAP)), StandardCharsets.UTF_8);
        } catch (Exception e) {   // the key is gone (app data restored on another device): as signed out
            Log.w(TAG, "stored " + k + " unreadable: " + e.getClass().getSimpleName());
            return null;
        }
    }
    private static void remove(Context c, String k) { File f = file(c, k); if (f.exists() && !f.delete()) Log.w(TAG, "cannot remove " + k); }

    private static String random(int bytes) { byte[] b = new byte[bytes]; new SecureRandom().nextBytes(b); return b64url(b); }
    private static String b64url(byte[] b) { return Base64.encodeToString(b, Base64.URL_SAFE | Base64.NO_PADDING | Base64.NO_WRAP); }
}
