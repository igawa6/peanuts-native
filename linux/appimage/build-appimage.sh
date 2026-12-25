#!/bin/sh
# Builds BananaNative-<version>-aarch64.AppImage on an x86_64 or arm64 machine with Docker (the cross image of linux/build.sh):
#   linux/appimage/build-appimage.sh [title ID ...]      default: every host already built in linux/build/, else Mario Kart World
# One host binary per game goes in (the game profile is compiled into the host, as on Android). Output: linux/build/appimage/
# Downloads appimagetool (x86_64) and the aarch64 AppImage runtime from the AppImage project's GitHub releases on first use.
# PEANUTS(linux): those two and fontTools are pinned versions checked against a sha256 written here; a file that does not match is never used
set -e
ROOT=$(cd "$(dirname "$0")/../.." && pwd); HERE="$ROOT/linux/appimage"; OUT="$ROOT/linux/build/appimage"; APPDIR="$OUT/AppDir"; TOOLS="$OUT/tools"
IDS="$*"
[ -n "$IDS" ] || IDS=$(ls "$ROOT/linux/build" 2>/dev/null | grep -E '^[0-9A-F]{16}$' | tr '\n' ' ')
[ -n "$IDS" ] || IDS=0400C3F00006E000
VER=$(git -C "$ROOT" describe --tags --always 2>/dev/null | sed 's/^v//'); VER=${VER:-dev}

rm -rf "$APPDIR"; mkdir -p "$APPDIR/usr/bin" "$APPDIR/usr/lib/sdl3" "$TOOLS"
for id in $IDS; do
  echo "== host $id"; "$ROOT/linux/build.sh" "$id" | tail -1
  cp "$ROOT/linux/build/$id/nxhost_$id" "$APPDIR/usr/bin/"
  mkdir -p "$APPDIR/usr/bin/lib"; for m in "$ROOT/linux/build/$id"/libpn_mod_*.so; do [ ! -f "$m" ] || cp "$m" "$APPDIR/usr/bin/lib/"; done   # PEANUTS(linux): the mod libraries (engine/mods)
done
[ -f "$ROOT/linux/build/sdl3/out/lib/libSDL3.so.0" ] || "$ROOT/linux/build-sdl3.sh"   # (the fallback SDL3 the AppImage carries, used only where the system has none)
cp -L "$ROOT/linux/build/sdl3/out/lib/libSDL3.so.0" "$APPDIR/usr/lib/sdl3/"
cp "$HERE/AppRun" "$APPDIR/AppRun"; chmod +x "$APPDIR/AppRun"
cp "$HERE/banananative.desktop" "$APPDIR/"
rsvg-convert -w 256 -h 256 "$ROOT/app/images/logo.svg" -o "$APPDIR/banananative.png"
cp "$ROOT/LICENSE" "$APPDIR/" 2>/dev/null || true
cp "$ROOT/linux/README.md" "$APPDIR/README.md"
mkdir -p "$APPDIR/usr/share/banananative"; cp "$ROOT/linux/tools/banananative-governor" "$ROOT/linux/tools/install-governor-helper.sh" "$APPDIR/usr/share/banananative/"
# the source it was built from, for the launcher's "Prepare a game" (it downloads that exact tree for the packer): NX_SOURCE_URL is a repository on
# git.eden-emu.dev (Forgejo: <url>/archive/<commit>.tar.gz) that has the commit
printf 'commit %s\nurl %s\nversion %s\nchain %s\n' "$(git -C "$ROOT" rev-parse HEAD)" "${NX_SOURCE_URL:-https://git.eden-emu.dev/moceure/BananaNative}" "$VER" \
  "$(sed -n 's/^#define DMSH_VK_CHAIN "\([0-9a-f]*\)".*/\1/p' "$ROOT/engine/gfx/nvn/dmsh_chain_vk.h")" > "$APPDIR/usr/share/banananative/source"
cp "$HERE/launcher.py" "$HERE/steam_shortcut.py" "$APPDIR/usr/share/banananative/"
# The shared-font stand-ins, as the APK carries them (GameFonts.java, build.gradle nxExtFont): Noto Sans as standard.ttf and the button icons' nintendo_ext.ttf
# (packer/make_ext_font.py, letters from the same Noto Sans; fontTools in a Python environment of its own under tools/). AppRun sets DM_FONT_DIR to them
F="$APPDIR/usr/share/banananative/fonts"; mkdir -p "$F"
cp "$ROOT/third_party/fonts/NotoSans-Regular-subset.ttf" "$F/standard.ttf"; cp "$ROOT/third_party/fonts/OFL.txt" "$F/OFL.txt"
# PEANUTS(linux): begin pinned downloads (peanuts-docs/development/LINUX.md, "Pinned downloads"). Every failure stops the build with [RED] and an explicit exit
pin_ok() {   # <file> <sha256>: the file is there and its sha256 is that literal 64-hex value
  [ ${#2} -eq 64 ] && [ -s "$1" ] && printf '%s  %s\n' "$2" "$1" | sha256sum -c --strict --status - 2>/dev/null
}
fetch_pinned() {   # <cache file> <url> <sha256>: a cached copy is checked before every use; a bad or missing one is downloaded again once
  pin_ok "$1" "$3" && return 0
  rm -f "$1" "$1.part"
  curl -fsSL -o "$1.part" "$2" && pin_ok "$1.part" "$3" && mv "$1.part" "$1" && chmod +x "$1" ||
    { rm -f "$1" "$1.part"; echo "[RED] $2 does not match its pinned sha256 $3: not used (linux/appimage/build-appimage.sh)"; exit 1; }
}
# fontTools 4.69.1 in an environment of its own (never the older unpinned tools/pyenv), installed only from its hashed wheel; the marker is written
# only after that install worked
FT="$TOOLS/pyenv-fonttools-4.69.1"
if [ ! -f "$FT/.pinned-ok" ]; then
  rm -rf "$FT"
  printf 'fonttools==4.69.1 --hash=sha256:%s\n' 20e9dfac71694d9eeae48bb53c877bdf43b914794d69a769940728a1929cc835 > "$TOOLS/fonttools-4.69.1.txt"
  { python3 -m venv "$FT" && "$FT/bin/python" -m pip -q install --disable-pip-version-check --require-hashes --only-binary :all: --no-deps \
      -r "$TOOLS/fonttools-4.69.1.txt" && touch "$FT/.pinned-ok"; } ||
    { rm -rf "$FT"; echo "[RED] fontTools 4.69.1 (pinned sha256) did not install: no AppImage made (linux/appimage/build-appimage.sh)"; exit 1; }
fi
"$FT/bin/python" "$ROOT/packer/make_ext_font.py" "$F/nintendo_ext.ttf" "$ROOT/third_party/fonts/NotoSans-Regular-subset.ttf" >/dev/null ||
  { rm -f "$F/nintendo_ext.ttf"; echo "[RED] nintendo_ext.ttf not made (fontTools): no AppImage made (linux/appimage/build-appimage.sh)"; exit 1; }
# PEANUTS(linux): end

# appimagetool runs here (x86_64); the runtime put in front of the image is the aarch64 one
# PEANUTS(linux): begin pinned appimagetool 1.9.1 and type2-runtime 20251108 (versioned cache names; checked before every use); appimagetool's status kept
fetch_pinned "$TOOLS/appimagetool-1.9.1" https://github.com/AppImage/appimagetool/releases/download/1.9.1/appimagetool-x86_64.AppImage \
  ed4ce84f0d9caff66f50bcca6ff6f35aae54ce8135408b3fa33abfc3cb384eb0
fetch_pinned "$TOOLS/runtime-aarch64-20251108" https://github.com/AppImage/type2-runtime/releases/download/20251108/runtime-aarch64 \
  00cbdfcf917cc6c0ff6d3347d59e0ca1f7f45a6df1a428a0d6d8a78664d87444
IMG="$OUT/BananaNative-$VER-aarch64.AppImage"; rm -f "$IMG"
ARCH=aarch64 "$TOOLS/appimagetool-1.9.1" --appimage-extract-and-run --no-appstream --runtime-file "$TOOLS/runtime-aarch64-20251108" "$APPDIR" "$IMG" \
  > "$OUT/appimagetool.log" 2>&1 || { tail -20 "$OUT/appimagetool.log"; rm -f "$IMG"; echo "[RED] appimagetool failed: no AppImage made"; exit 1; }
tail -3 "$OUT/appimagetool.log"
# PEANUTS(linux): end
ls -la "$IMG"
