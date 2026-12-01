// dmhost-linux: game launcher for arm64 Linux (Wayland + SDL2 gamepad input).
// Opens a Wayland window, passes it to the NVN → Vulkan replay, starts the
// game host on a background thread, then pumps SDL events for input.
//
// Usage:  dmhost-linux <pack-dir>  [DM_ROMFS=<romfs> DM_SAVE=<save> DM_TEMP=<tmp>]
//   The pack-dir must contain *.patched.bin / *.fixups.tsv / pack.tsv / game.tsv
//   and shaders/v-<chain>/dmsh_vk.lib.
#define _GNU_SOURCE
#include <SDL2/SDL.h>
#include <SDL2/SDL_syswm.h>
#include <pthread.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <unistd.h>
#include "../../dm/host/android/input_android.h"
#include "../../dm/host/android/input_map.h"
#include "../../dm/host/hle.h"

// plat_win_t (vka_present.c / plat_win.h): kind=0 Wayland {display=wl_display*, surface=wl_surface*}, kind=1 X11 {display=Display*, xwindow=Window}
typedef struct { int kind; void *display; void *surface; unsigned long xwindow; int width, height; } plat_win_t;

// nxhost API (vk_android.h, via dmhost)
void nxhost_set_window(void *w);
int  nxhost_main(int argc, char **argv);
int  nxhost_overlay_set(int slot, const void *px, int w, int h, int stride);

// Global definitions from dm/host/main.c (included in the dmhost-linux link)
// g_flag and g_t0_ns are defined in main.c, which is linked alongside this file.
// (They are NOT defined here — main.c is in HOST_MAIN_C for this target.)

// ---- Gamehost thread -------------------------------------------------------
static struct { int argc; char **argv; int rc; } g_host;
static void *host_thread(void *arg) {
    (void)arg;
    g_host.rc = nxhost_main(g_host.argc, g_host.argv);
    SDL_Event quit; quit.type = SDL_QUIT;
    SDL_PushEvent(&quit);
    return NULL;
}

// ---- Software keyboard (swkbd applet): SDL text input on the main thread ----
// The host's swkbd applet reaches here via front_text_input → android_text_input →
// this callback, which runs on the *guest* thread. SDL_StartTextInput() (and the
// Steam on-screen keyboard it triggers under Steam) must run on the *main* thread,
// so the request is marshalled to the SDL event loop and the guest thread blocks
// until the box is confirmed or cancelled. Mirrors Android's nxlaunch.c text_input.
typedef struct {
    const char *initial;
    int max_chars, min_chars;
    char *out; int out_cap;
    int ok, done;
    pthread_mutex_t mu; pthread_cond_t cv;
} text_req;
static Uint32 g_ev_textinput;   // SDL_RegisterEvents id: a keyboard request is pending (user.data1 = text_req *)

// Count UTF-8 codepoints in the first n bytes (lead bytes: top two bits != 10).
static int utf8_count(const char *s, int n) {
    int c = 0; for (int i = 0; i < n; i++) if (((unsigned char)s[i] & 0xC0) != 0x80) c++; return c;
}

// Guest-thread entry registered with nxhost_text_input_callback.
static int text_input_cb(void *ctx, const char *title, const char *sub, const char *guide,
                         const char *initial, int max_chars, int min_chars, char *out, int out_cap) {
    (void)ctx; (void)title; (void)sub; (void)guide;
    text_req req = { initial ? initial : "", max_chars, min_chars, out, out_cap, 0, 0,
                     PTHREAD_MUTEX_INITIALIZER, PTHREAD_COND_INITIALIZER };
    SDL_Event ev; SDL_memset(&ev, 0, sizeof ev); ev.type = g_ev_textinput; ev.user.data1 = &req;
    SDL_PushEvent(&ev);   // thread-safe; wakes the main SDL_WaitEvent loop
    pthread_mutex_lock(&req.mu);
    while (!req.done) pthread_cond_wait(&req.cv, &req.mu);
    pthread_mutex_unlock(&req.mu);
    return req.ok;
}

// Main-thread text entry: pops the Steam OSK (or accepts a physical keyboard) and
// collects the string, then releases the waiting guest thread.
static void run_text_entry(text_req *req) {
    int len = 0;
    if (req->out_cap > 0) {
        req->out[0] = 0;
        if (req->initial && *req->initial) {               // seed with the initial text, bounded
            len = (int)strlen(req->initial);
            if (len > req->out_cap - 1) len = req->out_cap - 1;
            memcpy(req->out, req->initial, len); req->out[len] = 0;
        }
    }
    SDL_StartTextInput();
    int ok = 0, finished = 0;
    SDL_Event ev;
    while (!finished && SDL_WaitEvent(&ev)) {
        switch (ev.type) {
        case SDL_TEXTINPUT: {
            int add = (int)strlen(ev.text.text);           // max_chars is a hint (hle_swkbd.c truncates); only bound the buffer
            if (len + add > req->out_cap - 1) add = req->out_cap - 1 - len;
            if (add > 0) { memcpy(req->out + len, ev.text.text, add); len += add; req->out[len] = 0; }
            break;
        }
        case SDL_KEYDOWN:
            switch (ev.key.keysym.sym) {
            case SDLK_BACKSPACE:
                if (len > 0) { int step = 1;               // drop one UTF-8 codepoint
                    while (len - step > 0 && ((unsigned char)req->out[len - step] & 0xC0) == 0x80) step++;
                    len -= step; req->out[len] = 0; }
                break;
            case SDLK_RETURN: case SDLK_KP_ENTER:
                if (utf8_count(req->out, len) >= req->min_chars) { ok = 1; finished = 1; }  // OK gated by min length
                break;
            case SDLK_ESCAPE:
                finished = 1;                              // cancel
                break;
            default: break;
            }
            break;
        case SDL_QUIT:
            finished = 1;                                  // cancel, then re-post so the outer loop exits
            { SDL_Event q; q.type = SDL_QUIT; SDL_PushEvent(&q); }
            break;
        default: break;
        }
    }
    SDL_StopTextInput();
    pthread_mutex_lock(&req->mu);
    req->ok = ok; req->done = 1; pthread_cond_signal(&req->cv);
    pthread_mutex_unlock(&req->mu);
}

// ---- In-game toast notification (overlay slot 2, top-center) ---------------
// Renders text into an RGBA8 bitmap and pushes it to nxhost_overlay_set(2,...).
// An SDL timer clears it after 2.5 s. Uses an embedded 8×8 pixel font.

// 8×8 bitmaps, MSB=leftmost pixel, one byte per row top-to-bottom.
static const uint8_t g_toast_font[][8] = {
    /* ' ' */ {0x00,0x00,0x00,0x00,0x00,0x00,0x00,0x00},
    /* '(' */ {0x0C,0x18,0x30,0x30,0x30,0x18,0x0C,0x00},
    /* ')' */ {0x30,0x18,0x0C,0x0C,0x0C,0x18,0x30,0x00},
    /* '0' */ {0x3C,0x66,0x66,0x66,0x66,0x66,0x3C,0x00},
    /* '1' */ {0x18,0x38,0x18,0x18,0x18,0x18,0x7E,0x00},
    /* '2' */ {0x3C,0x66,0x06,0x0C,0x18,0x30,0x7E,0x00},
    /* '7' */ {0x7E,0x66,0x06,0x0C,0x18,0x18,0x18,0x00},
    /* '8' */ {0x3C,0x66,0x66,0x3C,0x66,0x66,0x3C,0x00},
    /* 'D' */ {0x7C,0x66,0x66,0x66,0x66,0x66,0x7C,0x00},
    /* 'H' */ {0x66,0x66,0x66,0x7E,0x66,0x66,0x66,0x00},
    /* 'a' */ {0x00,0x00,0x3C,0x06,0x3E,0x66,0x3E,0x00},
    /* 'c' */ {0x00,0x00,0x3C,0x66,0x60,0x66,0x3C,0x00},
    /* 'd' */ {0x06,0x06,0x3E,0x66,0x66,0x66,0x3E,0x00},
    /* 'e' */ {0x00,0x00,0x3C,0x66,0x7E,0x60,0x3C,0x00},
    /* 'g' */ {0x00,0x00,0x3E,0x66,0x66,0x3E,0x06,0x3C},
    /* 'h' */ {0x60,0x60,0x6C,0x76,0x66,0x66,0x66,0x00},
    /* 'k' */ {0x60,0x60,0x66,0x6C,0x78,0x6C,0x66,0x00},
    /* 'l' */ {0x38,0x18,0x18,0x18,0x18,0x18,0x0E,0x00},
    /* 'n' */ {0x00,0x00,0x76,0x66,0x66,0x66,0x66,0x00},
    /* 'o' */ {0x00,0x00,0x3C,0x66,0x66,0x66,0x3C,0x00},
    /* 'p' */ {0x00,0x00,0x7C,0x66,0x66,0x7C,0x60,0x60},
};
// Map ASCII → index into g_toast_font; unrecognised chars → 0 (space).
static const int8_t g_toast_map[128] = {
    [' ']=0, ['(']=1, [')']=2,
    ['0']=3, ['1']=4, ['2']=5, ['7']=6, ['8']=7,
    ['D']=8, ['H']=9,
    ['a']=10,['c']=11,['d']=12,['e']=13,['g']=14,
    ['h']=15,['k']=16,['l']=17,['n']=18,['o']=19,['p']=20,
};
static const uint8_t *toast_glyph(unsigned char c) {
    int idx = (c < 128) ? g_toast_map[c] : 0;
    return g_toast_font[idx < 0 ? 0 : idx];
}

#define TOAST_SLOT  2
#define TOAST_SCALE 4   // 4× scale → 32×32 px per glyph
#define TOAST_PAD   16

static SDL_TimerID   g_toast_timer;
static Uint32        g_ev_toast_clear;

static Uint32 toast_timer_cb(Uint32 interval, void *userdata) {
    (void)interval; (void)userdata;
    SDL_Event e; SDL_memset(&e, 0, sizeof e); e.type = g_ev_toast_clear;
    SDL_PushEvent(&e);
    return 0;
}

static void toast_show(const char *msg) {
    int len = 0; for (const char *p = msg; *p; p++) len++;
    int tw = len * 8 * TOAST_SCALE;
    int bw = tw + 2 * TOAST_PAD;
    int bh = 8 * TOAST_SCALE + 2 * TOAST_PAD;
    uint8_t *buf = calloc((size_t)bw * bh, 4);
    if (!buf) return;
    // Dark semi-transparent background (premultiplied alpha).
    for (int i = 0; i < bw * bh; i++) {
        buf[i*4+0] = 0; buf[i*4+1] = 0; buf[i*4+2] = 0; buf[i*4+3] = 180;
    }
    // White text glyphs.
    for (int g = 0; g < len; g++) {
        const uint8_t *glyph = toast_glyph((unsigned char)msg[g]);
        for (int gy = 0; gy < 8; gy++) {
            uint8_t row = glyph[gy];
            for (int gx = 0; gx < 8; gx++) {
                if (!(row & (0x80u >> gx))) continue;
                int px0 = TOAST_PAD + g * 8 * TOAST_SCALE + gx * TOAST_SCALE;
                int py0 = TOAST_PAD + gy * TOAST_SCALE;
                for (int sy = 0; sy < TOAST_SCALE; sy++)
                    for (int sx = 0; sx < TOAST_SCALE; sx++) {
                        int idx = ((py0 + sy) * bw + (px0 + sx)) * 4;
                        buf[idx+0]=255; buf[idx+1]=255; buf[idx+2]=255; buf[idx+3]=255;
                    }
            }
        }
    }
    nxhost_overlay_set(TOAST_SLOT, buf, bw, bh, bw * 4);
    free(buf);
    if (g_toast_timer) { SDL_RemoveTimer(g_toast_timer); g_toast_timer = 0; }
    g_toast_timer = SDL_AddTimer(2500, toast_timer_cb, NULL);
}

// ---- SDL2 → Android keycode / axis mapping ---------------------------------
// SDL uses an Xbox-layout controller; Android's BUTTON_A/B/X/Y are also Xbox-
// positioned, so the mapping is 1-to-1. The labelled parameter passed to
// nxhost_input_device_added handles Nintendo vs Xbox/PlayStation layout per-controller.
static int sdl_button_to_ak(SDL_GameControllerButton b) {
    switch (b) {
    case SDL_CONTROLLER_BUTTON_A: return AK_BUTTON_A;
    case SDL_CONTROLLER_BUTTON_B: return AK_BUTTON_B;
    case SDL_CONTROLLER_BUTTON_X: return AK_BUTTON_X;
    case SDL_CONTROLLER_BUTTON_Y: return AK_BUTTON_Y;
    case SDL_CONTROLLER_BUTTON_BACK:          return AK_BUTTON_SELECT;
    case SDL_CONTROLLER_BUTTON_GUIDE:         return AK_BUTTON_MODE;
    case SDL_CONTROLLER_BUTTON_START:         return AK_BUTTON_START;
    case SDL_CONTROLLER_BUTTON_LEFTSTICK:     return AK_BUTTON_THUMBL;
    case SDL_CONTROLLER_BUTTON_RIGHTSTICK:    return AK_BUTTON_THUMBR;
    case SDL_CONTROLLER_BUTTON_LEFTSHOULDER:  return AK_BUTTON_L1;
    case SDL_CONTROLLER_BUTTON_RIGHTSHOULDER: return AK_BUTTON_R1;
    case SDL_CONTROLLER_BUTTON_DPAD_UP:       return AK_DPAD_UP;
    case SDL_CONTROLLER_BUTTON_DPAD_DOWN:     return AK_DPAD_DOWN;
    case SDL_CONTROLLER_BUTTON_DPAD_LEFT:     return AK_DPAD_LEFT;
    case SDL_CONTROLLER_BUTTON_DPAD_RIGHT:    return AK_DPAD_RIGHT;
    default:                                   return -1;
    }
}

// SDL2 axis → (Android axis id, normalised value -1..1 or 0..1 for triggers)
static void sdl_axis_send(int device, SDL_GameControllerAxis a, int16_t raw) {
    int aa; float v;
    switch (a) {
    case SDL_CONTROLLER_AXIS_LEFTX:        aa = AA_X;        v = raw / 32767.0f; break;
    case SDL_CONTROLLER_AXIS_LEFTY:        aa = AA_Y;        v = raw / 32767.0f; break;
    // Right stick: Android expects Z/RZ for a gamepad (input_map.h comment)
    case SDL_CONTROLLER_AXIS_RIGHTX:       aa = AA_Z;        v = raw / 32767.0f; break;
    case SDL_CONTROLLER_AXIS_RIGHTY:       aa = AA_RZ;       v = raw / 32767.0f; break;
    case SDL_CONTROLLER_AXIS_TRIGGERLEFT:  aa = AA_LTRIGGER; v = raw / 32767.0f; break;
    case SDL_CONTROLLER_AXIS_TRIGGERRIGHT: aa = AA_RTRIGGER; v = raw / 32767.0f; break;
    default: return;
    }
    nxhost_input_axis(device, aa, v);
}

// ---- Controller registry (SDL joystick id → host device id) ----------------
#define MAX_CTRLS 8
static struct { SDL_GameController *gc; SDL_JoystickID jid; int device; float acc[3]; int have_acc; } g_ctrl[MAX_CTRLS];
static uint32_t g_hotkeys;   // bit N = SDL button N currently held on any controller

static int ctrl_slot_for_jid(SDL_JoystickID jid) {
    for (int i = 0; i < MAX_CTRLS; i++)
        if (g_ctrl[i].gc && g_ctrl[i].jid == jid) return i;
    return -1;
}

static void ctrl_added(int idx) {
    if (!SDL_IsGameController(idx)) return;
    SDL_GameController *gc = SDL_GameControllerOpen(idx);
    if (!gc) return;
    SDL_JoystickID jid = SDL_JoystickInstanceID(SDL_GameControllerGetJoystick(gc));
    // find a free slot
    for (int i = 0; i < MAX_CTRLS; i++) {
        if (!g_ctrl[i].gc) {
            g_ctrl[i].gc = gc;
            g_ctrl[i].jid = jid;
            g_ctrl[i].have_acc = 0;
            // labelled=0: physical/positional (Nintendo layout, A=right B=bottom).
            // labelled=1: label-based (Xbox/PlayStation bottom=confirm=Switch A).
            // Check SDL type first; fall back to name matching because InputPlumber can
            // mask the type (e.g. presenting a Switch Pro as Xbox) while keeping the name.
            SDL_GameControllerType ct = SDL_GameControllerGetType(gc);
            int is_nintendo = (ct == SDL_CONTROLLER_TYPE_NINTENDO_SWITCH_PRO ||
                               ct == SDL_CONTROLLER_TYPE_NINTENDO_SWITCH_JOYCON_LEFT ||
                               ct == SDL_CONTROLLER_TYPE_NINTENDO_SWITCH_JOYCON_RIGHT ||
                               ct == SDL_CONTROLLER_TYPE_NINTENDO_SWITCH_JOYCON_PAIR);
            if (!is_nintendo) {
                const char *nm = SDL_GameControllerName(gc);
                if (nm && (strstr(nm, "Nintendo") || strstr(nm, "Switch Pro") || strstr(nm, "Joy-Con")))
                    is_nintendo = 1;
            }
            int labelled = is_nintendo ? 0 : 1;
            int player = nxhost_input_device_added(jid, SDL_GameControllerName(gc), labelled);
            g_ctrl[i].device = jid;
            if (player >= 0) nxhost_rumble_route(player, true);
            // Enable six-axis motion if the pad (or InputPlumber DualShock/DualSense target) exposes sensors
            int has_gyro = SDL_GameControllerHasSensor(gc, SDL_SENSOR_GYRO);
            if (SDL_GameControllerHasSensor(gc, SDL_SENSOR_ACCEL))
                SDL_GameControllerSetSensorEnabled(gc, SDL_SENSOR_ACCEL, SDL_TRUE);
            if (has_gyro)
                SDL_GameControllerSetSensorEnabled(gc, SDL_SENSOR_GYRO, SDL_TRUE);
            fprintf(stderr, "[dmhost] controller %d connected: %s (host device %d)%s\n",
                    i, SDL_GameControllerName(gc), (int)jid,
                    has_gyro ? " [six-axis]" : "");
            return;
        }
    }
    SDL_GameControllerClose(gc);
}

static void ctrl_removed(SDL_JoystickID jid) {
    int s = ctrl_slot_for_jid(jid);
    if (s < 0) return;
    int player = nxhost_input_device_player(g_ctrl[s].device);
    if (player >= 0) nxhost_rumble_route(player, false);
    nxhost_input_device_removed(jid);
    SDL_GameControllerClose(g_ctrl[s].gc);
    g_ctrl[s].gc = NULL;
    fprintf(stderr, "[dmhost] controller disconnected\n");
}

// ---- Rumble ----------------------------------------------------------------
// Implements nxhost_rumble_fn: maps player → open SDL pad and rumbles it.
// intensity 0..1, sharpness 0..1 (0=low freq, 1=high freq).
// Duration is kept short (250 ms) so stopping works promptly; the rumble
// thread re-calls on every change, keeping continuous effects alive.
static void rumble(void *ctx, int player, float intensity, float sharpness) {
    (void)ctx;
    if (intensity < 0) intensity = 0;
    if (intensity > 1) intensity = 1;
    // Split into low-frequency (left motor) and high-frequency (right motor)
    Uint16 lo = (Uint16)((intensity * (1.0f - sharpness * 0.5f)) * 0xFFFF);
    Uint16 hi = (Uint16)((intensity * (0.5f + sharpness * 0.5f)) * 0xFFFF);
    for (int i = 0; i < MAX_CTRLS; i++) {
        if (!g_ctrl[i].gc) continue;
        if (nxhost_input_device_player(g_ctrl[i].device) != player) continue;
        SDL_GameControllerRumble(g_ctrl[i].gc, lo, hi, 250);
        break;
    }
}

// ---- main ------------------------------------------------------------------
int main(int argc, char **argv) {
    if (argc < 2) {
        fprintf(stderr, "Usage: %s <pack-dir>\n"
                        "  DM_ROMFS=<romfs-dir>  (the game's RomFS)\n"
                        "  DM_SAVE=<save-dir>    (writable save directory)\n"
                        "  DM_TEMP=<temp-dir>    (writable temp directory)\n", argv[0]);
        return 1;
    }

    // Change into the pack directory so the host finds pack.tsv / shaders/ / game.tsv
    if (chdir(argv[1]) != 0) { perror(argv[1]); return 1; }
    // Auto-set DM_PROFILE_PATH to <pack-dir>/profile.bin if not already set
    if (!getenv("DM_PROFILE_PATH")) setenv("DM_PROFILE_PATH", "./profile.bin", 0);
    // Build a new argv with pack-dir replaced by "." for nxhost_main
    char *new_argv[64]; int new_argc = 0;
    new_argv[new_argc++] = argv[0];
    new_argv[new_argc++] = (char *)".";
    for (int i = 2; i < argc && new_argc < 63; i++) new_argv[new_argc++] = argv[i];
    new_argv[new_argc] = NULL;

    // Read game name from game.tsv (already chdir'd into the pack directory)
    char game_title[256] = "dmhost-linux";
    { FILE *f = fopen("game.tsv", "r"); char line[512], key[64], val[256];
      while (f && fgets(line, sizeof line, f))
          if (sscanf(line, "%63s %255[^\n]", key, val) == 2 && !strcmp(key, "name"))
              { strlcpy(game_title, val, sizeof game_title); break; }
      if (f) fclose(f); }

    // Try Wayland first; fall back to X11 (gamescope exposes both).
    setenv("SDL_VIDEODRIVER", "wayland", 1);
    if (SDL_Init(SDL_INIT_VIDEO | SDL_INIT_GAMECONTROLLER) < 0) {
        SDL_ClearError();
        unsetenv("SDL_VIDEODRIVER");
        if (SDL_Init(SDL_INIT_VIDEO | SDL_INIT_GAMECONTROLLER) < 0) {
            fprintf(stderr, "SDL_Init: %s\n", SDL_GetError()); return 1;
        }
    }
    SDL_Window *win = SDL_CreateWindow(game_title,
        SDL_WINDOWPOS_CENTERED, SDL_WINDOWPOS_CENTERED, 1280, 720,
        SDL_WINDOW_SHOWN | SDL_WINDOW_RESIZABLE | SDL_WINDOW_FULLSCREEN_DESKTOP | SDL_WINDOW_VULKAN);
    if (!win) {
        SDL_ClearError();
        win = SDL_CreateWindow(game_title,
            SDL_WINDOWPOS_CENTERED, SDL_WINDOWPOS_CENTERED, 1280, 720,
            SDL_WINDOW_SHOWN | SDL_WINDOW_RESIZABLE | SDL_WINDOW_FULLSCREEN_DESKTOP);
    }
    if (!win) { fprintf(stderr, "SDL_CreateWindow: %s\n", SDL_GetError()); SDL_Quit(); return 1; }

    SDL_SysWMinfo wm; SDL_VERSION(&wm.version);
    if (!SDL_GetWindowWMInfo(win, &wm)) {
        fprintf(stderr, "SDL_GetWindowWMInfo: %s\n", SDL_GetError());
        SDL_DestroyWindow(win); SDL_Quit(); return 1;
    }

    plat_win_t pw = {0};
    if (wm.subsystem == SDL_SYSWM_WAYLAND) {
        pw.kind = 0;
        pw.display = wm.info.wl.display;
        pw.surface = wm.info.wl.surface;
    } else if (wm.subsystem == SDL_SYSWM_X11) {
        pw.kind = 1;
        pw.display = wm.info.x11.display;
        pw.xwindow = (unsigned long)wm.info.x11.window;
    } else {
        fprintf(stderr, "SDL_GetWindowWMInfo: unsupported subsystem %d (need Wayland or X11)\n", wm.subsystem);
        SDL_DestroyWindow(win); SDL_Quit(); return 1;
    }
    SDL_GetWindowSize(win, &pw.width, &pw.height);
    fprintf(stderr, "[dmhost] window %dx%d via %s\n", pw.width, pw.height, pw.kind == 0 ? "Wayland" : "X11");

    nxhost_set_window(&pw);

    // Register rumble callback before the host thread starts so the rumble
    // thread is live before any game vibration events fire.
    nxhost_rumble_callback(rumble, NULL);

    // Register the swkbd text-input box (SDL text input / Steam OSK on the main thread).
    g_ev_textinput = SDL_RegisterEvents(2);   // slot 0: textinput, slot 1: toast clear
    if (g_ev_textinput != (Uint32)-1) {
        nxhost_text_input_callback(text_input_cb, NULL);
        g_ev_toast_clear = g_ev_textinput + 1;
    } else {
        fprintf(stderr, "[dmhost] SDL_RegisterEvents failed: no software keyboard\n");
    }

    // Enumerate already-connected controllers (also calls nxhost_rumble_route via ctrl_added)
    SDL_GameControllerEventState(SDL_ENABLE);
    for (int i = 0; i < SDL_NumJoysticks(); i++) ctrl_added(i);

    // Set focus to OutOfFocus before the host thread starts so that the first
    // SDL FOCUS_GAINED event (fired by gamescope when the window is mapped) will
    // trigger a 2→1 state change and push MSG_FOCUS 1 (InFocus) to the game.
    // Without this, g_focus is already 1 at startup and dm_focus_set(1) is a no-op.
    dm_focus_set(2);

    // Start the host on a background thread (it runs the entire game)
    g_host.argc = new_argc;
    g_host.argv = new_argv;
    pthread_attr_t attr; pthread_attr_init(&attr);
    pthread_attr_setstacksize(&attr, 8 * 1024 * 1024);  // 8 MiB, as Android
    pthread_t th; pthread_create(&th, &attr, host_thread, NULL);
    pthread_attr_destroy(&attr);

    // SDL event loop — input pump for the host
    SDL_Event ev;
    while (SDL_WaitEvent(&ev)) {
        // Software keyboard request / toast clear (runtime event ids).
        if (g_ev_textinput && ev.type == g_ev_textinput) {
            run_text_entry((text_req *)ev.user.data1);
            continue;
        }
        if (g_ev_toast_clear && ev.type == g_ev_toast_clear) {
            g_toast_timer = 0;
            nxhost_overlay_set(TOAST_SLOT, NULL, 0, 0, 0);
            continue;
        }
        switch (ev.type) {
        case SDL_QUIT:
            goto done;

        case SDL_WINDOWEVENT:
            if (ev.window.event == SDL_WINDOWEVENT_RESIZED) {
                SDL_GetWindowSize(win, &pw.width, &pw.height);
                // Re-notify the replay of the new size
                nxhost_set_window(&pw);
            } else if (ev.window.event == SDL_WINDOWEVENT_FOCUS_GAINED ||
                       ev.window.event == SDL_WINDOWEVENT_RESTORED) {
                dm_focus_set(1);
            } else if (ev.window.event == SDL_WINDOWEVENT_FOCUS_LOST) {
                dm_focus_set(2);
            } else if (ev.window.event == SDL_WINDOWEVENT_MINIMIZED) {
                dm_focus_set(3);
            }
            break;

        case SDL_CONTROLLERDEVICEADDED:
            ctrl_added(ev.cdevice.which);
            break;
        case SDL_CONTROLLERDEVICEREMOVED:
            ctrl_removed(ev.cdevice.which);
            break;

        case SDL_CONTROLLERBUTTONDOWN:
        case SDL_CONTROLLERBUTTONUP: {
            int slot = ctrl_slot_for_jid(ev.cbutton.which);
            if (slot < 0) break;
            SDL_GameControllerButton btn = (SDL_GameControllerButton)ev.cbutton.button;
            int down = (ev.type == SDL_CONTROLLERBUTTONDOWN);
            if ((unsigned)btn < 32) {
                if (down) g_hotkeys |= 1u << btn;
                else      g_hotkeys &= ~(1u << btn);
            }
            if (down) {
                // L3 + R3 → toggle dock/undock
                if ((btn == SDL_CONTROLLER_BUTTON_LEFTSTICK  && (g_hotkeys >> SDL_CONTROLLER_BUTTON_RIGHTSTICK & 1u)) ||
                    (btn == SDL_CONTROLLER_BUTTON_RIGHTSTICK && (g_hotkeys >> SDL_CONTROLLER_BUTTON_LEFTSTICK  & 1u))) {
                    dm_set_opmode(1 - dm_opmode());
                    toast_show(dm_opmode() ? "Docked (1080p)" : "Handheld (720p)");
                    break;
                }
                // Select + Start → quit (EmuDeck standard)
                if ((btn == SDL_CONTROLLER_BUTTON_BACK  && (g_hotkeys >> SDL_CONTROLLER_BUTTON_START & 1u)) ||
                    (btn == SDL_CONTROLLER_BUTTON_START && (g_hotkeys >> SDL_CONTROLLER_BUTTON_BACK  & 1u))) {
                    exit(0);
                }
            }
            int ak = sdl_button_to_ak(btn);
            if (ak >= 0) nxhost_input_key(g_ctrl[slot].device, ak, down);
            break;
        }

        case SDL_CONTROLLERAXISMOTION: {
            int slot = ctrl_slot_for_jid(ev.caxis.which);
            if (slot < 0) break;
            sdl_axis_send(g_ctrl[slot].device,
                          (SDL_GameControllerAxis)ev.caxis.axis, ev.caxis.value);
            break;
        }

        case SDL_CONTROLLERSENSORUPDATE: {
            // Forward controller gyro/accel to the host motion path.
            // SDL delivers accel and gyro as separate events; buffer the latest accel and
            // call nxhost_input_motion only when both are available (mirrors the Android have_a gate).
            // Units: SDL_SENSOR_ACCEL → m/s², SDL_SENSOR_GYRO → rad/s (Android sensor frame) —
            // exactly what nxhost_input_motion expects. Use DM_MOTION_AXES / DM_MOTION_ACC_SIGN
            // at runtime if the Odin's axes need remapping; set DualShock mode in Armada to expose
            // the built-in IMU to SDL (default Xbox target hides it).
            int slot = ctrl_slot_for_jid(ev.csensor.which);
            if (slot < 0) break;
            if (ev.csensor.sensor == SDL_SENSOR_ACCEL) {
                memcpy(g_ctrl[slot].acc, ev.csensor.data, sizeof g_ctrl[slot].acc);
                g_ctrl[slot].have_acc = 1;
            } else if (ev.csensor.sensor == SDL_SENSOR_GYRO && g_ctrl[slot].have_acc) {
                nxhost_input_motion(g_ctrl[slot].device, g_ctrl[slot].acc, ev.csensor.data);
            }
            break;
        }

        case SDL_KEYDOWN:
        case SDL_KEYUP:
            // Keyboard fallback: map common keys to controller buttons on device 0
            if (ev.key.repeat) break;
            switch (ev.key.keysym.sym) {
            case SDLK_RETURN: nxhost_input_key(0, AK_BUTTON_A, ev.type==SDL_KEYDOWN); break;
            case SDLK_ESCAPE: nxhost_input_key(0, AK_BUTTON_B, ev.type==SDL_KEYDOWN); break;
            case SDLK_UP:     nxhost_input_key(0, AK_DPAD_UP,    ev.type==SDL_KEYDOWN); break;
            case SDLK_DOWN:   nxhost_input_key(0, AK_DPAD_DOWN,  ev.type==SDL_KEYDOWN); break;
            case SDLK_LEFT:   nxhost_input_key(0, AK_DPAD_LEFT,  ev.type==SDL_KEYDOWN); break;
            case SDLK_RIGHT:  nxhost_input_key(0, AK_DPAD_RIGHT, ev.type==SDL_KEYDOWN); break;
            case SDLK_q:      goto done;
            default: break;
            }
            break;
        }
    }

done:
    nxhost_set_window(NULL);
    pthread_join(th, NULL);
    SDL_DestroyWindow(win);
    SDL_Quit();
    return g_host.rc;
}
