package dev.peanuts.app;

import android.annotation.SuppressLint;
import android.app.Dialog;
import android.graphics.Color;
import android.os.Handler;
import android.os.Looper;
import android.view.InputDevice;
import android.view.KeyEvent;
import android.view.MotionEvent;
import android.view.ViewGroup;
import android.view.WindowInsets;
import android.view.WindowInsetsController;
import android.webkit.RenderProcessGoneDetail;
import android.webkit.WebResourceRequest;
import android.webkit.WebResourceResponse;
import android.webkit.WebSettings;
import android.webkit.WebView;
import android.webkit.WebViewClient;

import java.io.ByteArrayInputStream;
import java.io.File;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.util.regex.Matcher;
import java.util.regex.Pattern;

/**
 * The offline HTML page applet (nn::web::ShowOfflineHtmlPage, through nxlaunch.c), for a game whose profile turns on DM_HTML_PAGES: shows a page of the game's own HTML document over
 * the game and gives back how it ended, with the address for one that ends on http://localhost/. The page runs in a WebView that reads nothing but the document's folder: every request
 * is answered from it, and its policy (POLICY) leaves it no other place to ask. assets/offline-page.js stands in for what the pages expect of the console's browser (window.nx) and lets
 * the controller move over the page's links; its A and B are the game's (InGamePanel.keys). {@link #ask} runs on a host thread and blocks until the page ends; it shows on the game's
 * screen as UserPicker's list does.
 */
final class OfflinePage {
    private OfflinePage() {}

    private static final String HOST = "offline.peanuts.invalid", END = "end.peanuts.invalid", SHIM = "offline-page.js";
    /** Nothing but the document, web sockets included, which shouldInterceptRequest never sees */
    private static final String POLICY = "default-src 'self' data: blob: 'unsafe-inline' 'unsafe-eval'";
    /** How a page ended, as the applet's exit reason (hle_offline.c), an address after LAST_URL */
    private static final String APPLET = "0", BACK = "1", LAST_URL = "3", NO_PAGES = "";
    private static final Handler UI = new Handler(Looper.getMainLooper());
    private static final Pattern VIEWPORT = Pattern.compile("<meta[^>]*name\\s*=\\s*[\"']?viewport[^>]*>", Pattern.CASE_INSENSITIVE);
    /** What a page starts with, before which nothing may go: a byte order mark (its bytes as ISO-8859-1), the document type */
    private static final Pattern START = Pattern.compile("(?:\u00ef\u00bb\u00bf)?\\s*(?:<!doctype[^>]*>)?", Pattern.CASE_INSENSITIVE);
    private static final Pattern CHARSET = Pattern.compile("charset\\s*=\\s*[\"']?([A-Za-z0-9_-]+)", Pattern.CASE_INSENSITIVE);
    /** The folder of this game's document, null for none (GameActivity, HtmlDocument.folder): asked for with each page */
    static volatile java.util.function.Supplier<File> document = () -> null;
    private static String shim;      // UI thread: the asset, read once
    private static boolean suffix;   // UI thread: WebView's data folder is named once per process
    private static boolean told;     // UI thread: noDocument

    private static final class Request {
        final File root; final String page; final boolean clear;
        String result; boolean done; Dialog dialog; WebView web;
        Request(File root, String page, boolean clear) { this.root = root; this.page = page; this.clear = clear; }
    }

    private static GameActivity screen;   // UI thread
    private static Request pending;       // guarded by the class

    /** Called by nxlaunch.c on a thread of its own: the page (with its query), whether the game shows through it. The exit reason's digit, with the last address after it for LAST_URL; empty
     *  when no page can be shown here (none in the game, no WebView) and the host answers by itself */
    static byte[] ask(byte[] pageName, boolean clear) {
        String page = new String(pageName, StandardCharsets.UTF_8);
        File root = document.get();
        if (root == null) UI.post(OfflinePage::noDocument);
        if (root == null || !new File(root, page.split("[?#]", 2)[0]).isFile()) return new byte[0];
        Request r = new Request(root, page, clear);
        synchronized (OfflinePage.class) { pending = r; }
        UI.post(OfflinePage::show);
        synchronized (r) {
            while (!r.done) {
                try { r.wait(); } catch (InterruptedException e) { Thread.currentThread().interrupt(); break; }
            }
        }
        synchronized (OfflinePage.class) { if (pending == r) pending = null; }
        return (r.result == null ? BACK : r.result).getBytes(StandardCharsets.UTF_8);
    }

    /** The switch is on, and the game file has no pages: made before they were kept, or an NSP or XCI played directly. Said once: a game can ask again and again */
    private static void noDocument() {   // UI thread
        if (told || screen == null) return;
        told = true;
        android.widget.Toast.makeText(screen, "This game shows a page of its own here, and this game file was made without its pages. Import the game again, then start it.", android.widget.Toast.LENGTH_LONG).show();
    }

    private static void finish(Request r, String how) {   // UI thread
        if (r.done) return;
        close(r);
        synchronized (OfflinePage.class) { if (pending == r) pending = null; }
        synchronized (r) { r.result = how; r.done = true; r.notifyAll(); }
    }

    private static void close(Request r) {
        if (r.dialog != null) { r.dialog.setOnDismissListener(null); r.dialog.dismiss(); r.dialog = null; }
        if (r.web != null) { WebView w = r.web; r.web = null; w.stopLoading(); UI.post(w::destroy); }   // after the WebView's own call that may have ended the page
    }

    static void screen(GameActivity a) { screen = a; show(); }

    static void gone(GameActivity a) {
        if (screen != a) return;
        screen = null;
        Request r;
        synchronized (OfflinePage.class) { r = pending; }
        if (r == null) return;
        close(r);
        if (a.isFinishing()) { Native.note("[RED] offline page: the game's screen closed while it was up: the game gets back"); finish(r, BACK); }
    }

    @SuppressLint("SetJavaScriptEnabled")
    private static void show() {   // UI thread
        Request r;
        synchronized (OfflinePage.class) { r = pending; }
        GameActivity a = screen;
        if (r == null || r.done || r.dialog != null || a == null || a.isFinishing() || a.isDestroyed()) return;
        try {
            if (shim == null) { try (java.io.InputStream in = a.getAssets().open(SHIM)) { shim = new String(Streams.readAll(in), StandardCharsets.UTF_8); } }
            if (!suffix) { suffix = true; WebView.setDataDirectorySuffix("offline-page"); }
            WebView w = new WebView(a);
            WebSettings s = w.getSettings();
            s.setJavaScriptEnabled(true);
            s.setAllowFileAccess(false); s.setAllowContentAccess(false);
            s.setBlockNetworkLoads(false);   // the client answers every request itself
            s.setUseWideViewPort(true); s.setLoadWithOverviewMode(true);   // the console's page is 1280 wide (served()'s viewport)
            s.setSupportZoom(false); s.setTextZoom(100);
            w.setBackgroundColor(r.clear ? Color.TRANSPARENT : Color.WHITE);
            w.setWebViewClient(new Client(r));
            r.web = w;
            Dialog d = new PadDialog(a, r);
            d.setContentView(w, new ViewGroup.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.MATCH_PARENT));
            d.setCanceledOnTouchOutside(false);
            d.setOnDismissListener(x -> finish(r, BACK));
            if (d.getWindow() != null) {
                d.getWindow().setLayout(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.MATCH_PARENT);
                d.getWindow().setBackgroundDrawable(new android.graphics.drawable.ColorDrawable(r.clear ? 0xC0101010 : Color.WHITE));
            }
            r.dialog = d;
            d.show();
            WindowInsetsController c = d.getWindow() == null ? null : d.getWindow().getInsetsController();
            if (c != null) { c.setSystemBarsBehavior(WindowInsetsController.BEHAVIOR_SHOW_TRANSIENT_BARS_BY_SWIPE); c.hide(WindowInsets.Type.systemBars()); }
            w.requestFocus();
            w.loadUrl("https://" + HOST + "/" + r.page);
        } catch (IOException | RuntimeException e) {   // no WebView on this device, or it is being updated
            Native.note("[RED] offline page: " + e + ": the host answers by itself");
            android.widget.Toast.makeText(a, "This game shows a page of its own here, which needs Android System WebView. Turn it on or update it, then start the game again.", android.widget.Toast.LENGTH_LONG).show();
            finish(r, NO_PAGES);
        }
    }

    /** The document's files, and the address that ends the page */
    private static final class Client extends WebViewClient {
        private final Request r;
        Client(Request r) { this.r = r; }

        @Override public boolean shouldOverrideUrlLoading(WebView v, WebResourceRequest q) {
            String host = q.getUrl().getHost();
            if ("localhost".equalsIgnoreCase(host)) { finish(r, LAST_URL + q.getUrl()); return true; }
            if (END.equalsIgnoreCase(host)) { String how = q.getUrl().getPath(); finish(r, "/applet".equals(how) ? APPLET : BACK); return true; }
            return !HOST.equalsIgnoreCase(host);   // a link out of the document goes nowhere
        }

        /** The page's own process ended while it was up (a crash, or Android took its memory): without an answer Android ends the app with it, and the game */
        @Override public boolean onRenderProcessGone(WebView v, RenderProcessGoneDetail d) {
            if (r.web == v) {
                r.web = null; UI.post(v::destroy);   // nothing else may be asked of this WebView (close())
                Native.note("[RED] offline page: its process " + (d.didCrash() ? "crashed" : "was ended by Android") + ": the game gets back");
                finish(r, BACK);
            }
            return true;
        }

        @Override public WebResourceResponse shouldInterceptRequest(WebView v, WebResourceRequest q) {   // not the UI thread
            String path = q.getUrl().getPath();
            if (HOST.equalsIgnoreCase(q.getUrl().getHost()) && path != null && "GET".equals(q.getMethod()) && !path.equals("/favicon.ico")) {   // WebView asks for the icon by itself
                try { return served(path, q.isForMainFrame()); } catch (IOException e) { Native.note("[RED] offline page: " + path + ": " + e.getMessage()); }
            }
            return none();
        }

        private static WebResourceResponse none() { return new WebResourceResponse("text/plain", "utf-8", 404, "Not Found", null, new ByteArrayInputStream(new byte[0])); }

        private WebResourceResponse served(String path, boolean main) throws IOException {
            File f = new File(r.root, path).getCanonicalFile();
            if (!f.getPath().startsWith(r.root.getCanonicalPath() + File.separator)) throw new IOException("outside the document");
            byte[] b = Files.readAllBytes(f.toPath());
            String n = f.getName().toLowerCase(java.util.Locale.ROOT);
            String mime = n.endsWith(".html") || n.endsWith(".htm") ? "text/html" : n.endsWith(".js") ? "text/javascript" : n.endsWith(".css") ? "text/css" : n.endsWith(".png") ? "image/png"
                    : n.endsWith(".jpg") || n.endsWith(".jpeg") ? "image/jpeg" : n.endsWith(".gif") ? "image/gif" : n.endsWith(".webp") ? "image/webp" : n.endsWith(".svg") ? "image/svg+xml" : n.endsWith(".json") ? "application/json" : "application/octet-stream";
            String cs = "utf-8";
            if (mime.equals("text/html")) {
                Matcher m = CHARSET.matcher(new String(b, 0, Math.min(b.length, 2048), StandardCharsets.ISO_8859_1));
                if (m.find()) cs = m.group(1);
                if (main) {   // bytes kept as they are: ISO-8859-1 maps each to one character and back
                    String t = VIEWPORT.matcher(new String(b, StandardCharsets.ISO_8859_1)).replaceAll("");
                    Matcher start = START.matcher(t);
                    int at = start.lookingAt() ? start.end() : 0;
                    b = (t.substring(0, at) + "<meta name=\"viewport\" content=\"width=1280\"><script>" + shim + "</script>" + t.substring(at)).getBytes(StandardCharsets.ISO_8859_1);
                }
            }
            return new WebResourceResponse(mime, cs, 200, "OK", java.util.Map.of("Content-Security-Policy", POLICY), new ByteArrayInputStream(b));
        }
    }

    /** The page's window: it has the controller while it is up. The D-pad and the left stick move over the links or scroll; A, B, L and R go to the footer's keys */
    private static final class PadDialog extends Dialog {
        private final Request r;
        private int held;            // the stick's direction, -1 up, 1 down
        private final Runnable repeat = new Runnable() { @Override public void run() { if (held != 0) { move(held); UI.postDelayed(this, 130); } } };

        PadDialog(GameActivity a, Request r) { super(a, android.R.style.Theme_Translucent_NoTitleBar_Fullscreen); this.r = r; }

        private void js(String s) { if (r.web != null) r.web.evaluateJavascript("window.__pn&&__pn." + s, null); }
        private void move(int d) { js("move(" + d + ")"); }
        /** B, the way out: also where the page is none of ours (a missing file, a picture) or its scripts hang. The page answers that it took the key; if it does not, it ends here */
        private void back() {
            WebView w = r.web; if (w == null) return;
            Runnable end = () -> { if (r.web == w) { Native.note("[RED] offline page: no answer to Back: the game gets back"); finish(r, BACK); } };
            UI.postDelayed(end, 2000);
            w.evaluateJavascript("window.__pn?(__pn.key('B'),1):0", v -> { UI.removeCallbacks(end); if (!"1".equals(v)) end.run(); });
        }

        /** The footer key a key is, null for none: the game's own A, B, X and Y by the player's map */
        private String footer(KeyEvent e) {
            int k = e.getKeyCode(), ab[] = screen == null ? new int[] {KeyEvent.KEYCODE_BUTTON_B, KeyEvent.KEYCODE_BUTTON_A} : InGamePanel.keys(screen, e.getDeviceId());
            if (k == ab[0] || k == KeyEvent.KEYCODE_DPAD_CENTER || k == KeyEvent.KEYCODE_ENTER) return "A";
            if (k == ab[1] || k == KeyEvent.KEYCODE_BACK || k == KeyEvent.KEYCODE_ESCAPE) return "B";
            if (k == KeyEvent.KEYCODE_BUTTON_L1 || k == KeyEvent.KEYCODE_BUTTON_R1) return k == KeyEvent.KEYCODE_BUTTON_L1 ? "L" : "R";
            int t = screen == null ? PadMap.NONE : InGamePanel.button(screen, e.getDeviceId(), k);
            return t == 2 ? "X" : t == 3 ? "Y" : null;
        }

        @Override public boolean dispatchKeyEvent(KeyEvent e) {
            String b = footer(e);
            int k = e.getKeyCode(), d = k == KeyEvent.KEYCODE_DPAD_UP ? -1 : k == KeyEvent.KEYCODE_DPAD_DOWN ? 1 : 0;
            if (b == null && d == 0) return (e.getSource() & InputDevice.SOURCE_GAMEPAD) == InputDevice.SOURCE_GAMEPAD || super.dispatchKeyEvent(e);   // nothing else of a controller reaches the page or the game
            if (e.getAction() == KeyEvent.ACTION_DOWN) { if (d != 0) move(d); else if (e.getRepeatCount() == 0) { if ("B".equals(b)) back(); else js("key('" + b + "')"); } }
            return true;
        }

        @Override public boolean dispatchGenericMotionEvent(MotionEvent e) {
            if ((e.getSource() & InputDevice.SOURCE_JOYSTICK) != InputDevice.SOURCE_JOYSTICK || e.getAction() != MotionEvent.ACTION_MOVE) return super.dispatchGenericMotionEvent(e);
            float hy = e.getAxisValue(MotionEvent.AXIS_HAT_Y);
            float y = e.getAxisValue(MotionEvent.AXIS_Y);
            if (Math.abs(hy) > Math.abs(y)) y = hy;
            int d = y < -0.5f ? -1 : y > 0.5f ? 1 : 0;
            if (d != held) { held = d; UI.removeCallbacks(repeat); if (d != 0) { move(d); UI.postDelayed(repeat, 380); } }
            return true;
        }

        @Override public void onDetachedFromWindow() { held = 0; UI.removeCallbacks(repeat); super.onDetachedFromWindow(); }
    }
}
