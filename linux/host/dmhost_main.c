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

// ---- Input config (read once from $HOME/.config/dmhost/input.conf) ----------
// Supported keys: swap_ab 1, swap_xy 1
// Useful on devices (e.g. AYN Odin) where Xbox-layout SDL buttons need to be
// remapped to match the game's Nintendo-layout expectations.
static struct { int swap_ab, swap_xy; } g_input_cfg;
static void input_cfg_load(void) {
    const char *home = getenv("HOME"); if (!home) home = "/var/home/armada";
    char path[512]; snprintf(path, sizeof path, "%s/.config/dmhost/input.conf", home);
    FILE *f = fopen(path, "r"); if (!f) return;
    char key[64], val[64], line[256];
    while (fgets(line, sizeof line, f)) {
        if (line[0] == '#' || line[0] == '\n') continue;
        if (sscanf(line, "%63s %63s", key, val) != 2) continue;
        if (!strcmp(key, "swap_ab")) g_input_cfg.swap_ab = atoi(val);
        else if (!strcmp(key, "swap_xy")) g_input_cfg.swap_xy = atoi(val);
    }
    fclose(f);
    if (g_input_cfg.swap_ab || g_input_cfg.swap_xy)
        fprintf(stderr, "[dmhost] input.conf: swap_ab=%d swap_xy=%d\n",
                g_input_cfg.swap_ab, g_input_cfg.swap_xy);
}

// ---- SDL2 → Android keycode / axis mapping ---------------------------------
// SDL uses an Xbox-layout controller; Android's BUTTON_A/B/X/Y are also Xbox-
// positioned, so the mapping is 1-to-1 for position-based pads.
// swap_ab/swap_xy in input.conf remaps for Nintendo-layout devices.
static int sdl_button_to_ak(SDL_GameControllerButton b) {
    switch (b) {
    case SDL_CONTROLLER_BUTTON_A: return g_input_cfg.swap_ab ? AK_BUTTON_B : AK_BUTTON_A;
    case SDL_CONTROLLER_BUTTON_B: return g_input_cfg.swap_ab ? AK_BUTTON_A : AK_BUTTON_B;
    case SDL_CONTROLLER_BUTTON_X: return g_input_cfg.swap_xy ? AK_BUTTON_Y : AK_BUTTON_X;
    case SDL_CONTROLLER_BUTTON_Y: return g_input_cfg.swap_xy ? AK_BUTTON_X : AK_BUTTON_Y;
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
static struct { SDL_GameController *gc; SDL_JoystickID jid; int device; } g_ctrl[MAX_CTRLS];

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
            int player = nxhost_input_device_added(jid, SDL_GameControllerName(gc), 0);
            g_ctrl[i].device = jid;
            if (player >= 0) nxhost_rumble_route(player, true);
            fprintf(stderr, "[dmhost] controller %d connected: %s (host device %d)\n",
                    i, SDL_GameControllerName(gc), (int)jid);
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
    input_cfg_load();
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
        switch (ev.type) {
        case SDL_QUIT:
            goto done;

        case SDL_WINDOWEVENT:
            fprintf(stderr, "[dmhost] winevent %d\n", ev.window.event);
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
            fprintf(stderr, "[dmhost] btn jid=%d slot=%d btn=%d %s\n",
                    (int)ev.cbutton.which, slot, ev.cbutton.button,
                    ev.type == SDL_CONTROLLERBUTTONDOWN ? "down" : "up");
            if (slot < 0) break;
            int ak = sdl_button_to_ak((SDL_GameControllerButton)ev.cbutton.button);
            if (ak >= 0) nxhost_input_key(g_ctrl[slot].device, ak,
                                           ev.type == SDL_CONTROLLERBUTTONDOWN);
            break;
        }

        case SDL_CONTROLLERAXISMOTION: {
            int slot = ctrl_slot_for_jid(ev.caxis.which);
            if (slot < 0) break;
            sdl_axis_send(g_ctrl[slot].device,
                          (SDL_GameControllerAxis)ev.caxis.axis, ev.caxis.value);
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
