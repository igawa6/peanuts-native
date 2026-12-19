#!/bin/sh
# Prepares a game pack on aarch64 (or x86_64) Linux with the same packer the Android app and the Mac use (scripts/pack_android.py):
# the code rewrite (Python, Capstone 5, lz4, zbic) and the Vulkan shader library (the translator's portable .NET dlls under the .NET 10
# runtime, SPIRV-Tools' spirv-val). Everything it installs stays in one folder, no root needed.
#   linux/tools/linux-pack.sh setup                     once: <env>/venv (Python packages), <env>/dotnet (.NET 10 runtime), the translator wrapper
#   linux/tools/linux-pack.sh <game.nup or dump folder> [pack_android.py options]
#                                                       the pack goes to <title ID>-work/android-pack beside the game file (the launcher's
#                                                       picker finds it under ~/Games); shaders take minutes (Mario Kart World: 11,603)
#   linux/tools/linux-pack.sh tables <title ID>         only the game's large tables (PEANUTS(linux), below); the line above gets them by itself
# NX_PACK_ENV: the environment folder (default ~/.local/share/banananative/packer). Needs python3 (3.12+; 3.14 builds the shader library without
# backports.zstd), curl, git, spirv-val on PATH (Ubuntu/Debian: spirv-tools) and a checkout of this repository (this script's own).
set -e
ROOT=$(cd "$(dirname "$0")/../.." && pwd)
ENV=${NX_PACK_ENV:-${XDG_DATA_HOME:-$HOME/.local/share}/banananative/packer}
XBIN="$ROOT/packer/dmsh_xlate_bin"
WRAP="$XBIN/dmsh_xlate-linux"   # (beside the dlls: vk_android_build.py checks the dlls next to the translator it is given)

# PEANUTS(linux): begin pinned downloads (peanuts-docs/development/LINUX.md, "Pinned downloads"): pip's wheel, the Python packages (pack-requirements.txt) and the
# .NET runtime are fixed versions checked against hashes written here. Every failure in setup() ends the process with an explicit exit 1: setup() also
# runs from the "|| setup" line below, where sh ignores set -e, so a plain non-zero status would let the next step run
PIP_WHL=pip-26.3.1-py3-none-any.whl
PIP_SHA256=5a08f47025d7d2502ca1434017098ba9ad26ab253cbfde8065aa4accc0d22afb
DOTNET_VER=10.0.16   # sha512 from https://builds.dotnet.microsoft.com/dotnet/release-metadata/10.0/releases.json
DOTNET_SHA512_arm64=b49e0acb2ec8c0c0d47b10d7aaef4d400f3bf621823bf3522e589fa3ffe2afd2728a1b8405ef5bc2df6ff5d04ec77389878bc0c0e351d2fe07bfac6e1b8895c7
DOTNET_SHA512_x64=b4cd850a1a2e35254220372ee825feca202df3f51d869c14e7b98ea348ee125c3bbc4f6fa41270f73041d3a167cac2010f148aa2e3070c7791eeb75ad706265d
pin_check() {   # <file> <sha256|sha512> <hex>: 0 only when the file's digest is that literal hash (an empty or short hash never matches)
  case "$2" in sha256) n=64 ;; sha512) n=128 ;; *) return 1 ;; esac
  [ ${#3} -eq "$n" ] || return 1
  case "$3" in *[!0-9a-f]*) return 1 ;; esac
  [ -s "$1" ] || return 1
  python3 -I -c 'import hashlib, sys
h = hashlib.new(sys.argv[2])
with open(sys.argv[1], "rb") as f:
    for b in iter(lambda: f.read(1 << 20), b""): h.update(b)
sys.exit(h.hexdigest() != sys.argv[3])' "$1" "$2" "$3"
}
setup() {
  mkdir -p "$ENV" || { echo "[RED] cannot make $ENV"; exit 1; }
  # a venv without a working pip (a bootstrap that stopped half way) is made again
  [ -x "$ENV/venv/bin/python" ] && ! "$ENV/venv/bin/python" -m pip --version >/dev/null 2>&1 && rm -rf "$ENV/venv"
  if [ ! -x "$ENV/venv/bin/python" ]; then
    if ! python3 -m venv "$ENV/venv" 2>/dev/null; then   # (no ensurepip, as on Ubuntu without python3-venv: pip from its pinned wheel)
      W="$ENV/$PIP_WHL"; rm -rf "$ENV/venv" "$W" "$W.part"
      python3 -m venv --without-pip "$ENV/venv" || { rm -rf "$ENV/venv"; echo "[RED] python3 -m venv failed"; exit 1; }
      curl -fsSL -o "$W.part" "https://files.pythonhosted.org/packages/py3/p/pip/$PIP_WHL" && pin_check "$W.part" sha256 "$PIP_SHA256" && mv "$W.part" "$W" ||
        { rm -rf "$W" "$W.part" "$ENV/venv"; echo "[RED] $PIP_WHL does not match its pinned sha256: not used (linux/tools/linux-pack.sh)"; exit 1; }
      "$ENV/venv/bin/python" -I "$W/pip" install -q --disable-pip-version-check --no-index "$W" && "$ENV/venv/bin/python" -m pip --version >/dev/null ||
        { rm -rf "$W" "$ENV/venv"; echo "[RED] pip did not install from $PIP_WHL"; exit 1; }
      rm -f "$W"
    fi
  fi
  "$ENV/venv/bin/python" -m pip -q install --disable-pip-version-check --require-hashes --only-binary :all: -r "$ROOT/linux/tools/pack-requirements.txt" ||
    { echo "[RED] the pinned Python packages (linux/tools/pack-requirements.txt) did not install"; exit 1; }
  # .NET: Microsoft's runtime tarball of one version, checked against its sha512 (no dotnet-install.sh). A $ENV/dotnet that already has a 10.x runtime is
  # kept as it is (not checked again)
  if [ ! -x "$ENV/dotnet/dotnet" ] || ! "$ENV/dotnet/dotnet" --list-runtimes | grep -q '^Microsoft.NETCore.App 10\.'; then
    case "$(uname -m)" in
      aarch64|arm64) RID=arm64; SHA=$DOTNET_SHA512_arm64 ;;
      x86_64|amd64) RID=x64; SHA=$DOTNET_SHA512_x64 ;;
      *) echo "[RED] no pinned .NET runtime for $(uname -m) (aarch64 and x86_64 only)"; exit 1 ;;
    esac
    if ldd --version 2>&1 | grep -qi musl || ls /lib/ld-musl-* >/dev/null 2>&1; then
      echo "[RED] this system's C library is musl: the pinned .NET runtime is the glibc one"; exit 1
    fi
    T="$ENV/dotnet-runtime-$DOTNET_VER-linux-$RID.tar.gz"; rm -rf "$T.part" "$ENV/dotnet.new"
    curl -fsSL -o "$T.part" "https://builds.dotnet.microsoft.com/dotnet/Runtime/$DOTNET_VER/dotnet-runtime-$DOTNET_VER-linux-$RID.tar.gz" &&
      pin_check "$T.part" sha512 "$SHA" ||
      { rm -f "$T.part"; echo "[RED] the .NET $DOTNET_VER runtime ($RID) does not match its pinned sha512: not used (linux/tools/linux-pack.sh)"; exit 1; }
    mkdir -p "$ENV/dotnet.new" && tar -xzf "$T.part" -C "$ENV/dotnet.new" &&
      "$ENV/dotnet.new/dotnet" --list-runtimes | grep -q "^Microsoft.NETCore.App $DOTNET_VER " ||
      { rm -rf "$T.part" "$ENV/dotnet.new"; echo "[RED] the .NET $DOTNET_VER runtime did not unpack"; exit 1; }
    rm -rf "$T.part" "$ENV/dotnet" && mv "$ENV/dotnet.new" "$ENV/dotnet" || { echo "[RED] cannot put the .NET runtime in $ENV/dotnet"; exit 1; }
  fi
  # PEANUTS(linux): end
  printf '#!/bin/sh\n# The shader translator on Linux (linux/tools/linux-pack.sh): the portable dlls beside this script under the .NET 10 runtime\nexec "${DOTNET_ROOT:-%s}/dotnet" "$(dirname "$0")/dmsh_xlate.dll" "$@"\n' "$ENV/dotnet" > "$WRAP"
  chmod +x "$WRAP"
  command -v spirv-val >/dev/null || echo "[RED] spirv-val is not on PATH: install SPIRV-Tools (Ubuntu/Debian: sudo apt install spirv-tools) before packing shaders"
  echo "translator: $("$WRAP" --source-sha) (the tree expects $(cd "$ROOT/packer" && "$ENV/venv/bin/python" -c 'from dmsh_chain import xlate_source_sha as s; print(s() if callable(s) else s)'))"
  echo "ready: $ENV"
}

# PEANUTS(linux): begin large tables (peanuts-docs/development/tables.md): a game's shader tables are not in the source, only their blob ids in kits/tables.
# scripts/tables.py gets the ones of this game (and of a collection's other programs: the same title ID but for its last digit) into <env>/tables, with
# git; a checkout keeps its clone's own store. Each file is checked against its blob id. Without a manifest there is nothing to get
[ -e "$ROOT/.git" ] || { DM_TABLES_STORE=${DM_TABLES_STORE:-$ENV/tables}; export DM_TABLES_STORE; }
tables() {   # <title ID>
  case "$1" in *[!0-9A-F]*|"") echo "[RED] not a title ID: $1"; exit 1 ;; esac
  [ ${#1} -eq 16 ] || { echo "[RED] not a title ID: $1"; exit 1; }
  IDS=""; for t in "$ROOT/kits/tables/${1%?}"?.tsv; do [ -f "$t" ] && IDS="$IDS --only $(basename "$t" .tsv)"; done
  [ -n "$IDS" ] || return 0
  command -v git >/dev/null || { echo "[RED] git is missing: it downloads the game's shader tables (scripts/tables.py)"; exit 1; }
  echo "stage: getting the game's shader tables"
  python3 "$ROOT/scripts/tables.py" get $IDS || { echo "[RED] the game's shader tables could not be had (the lines above say why; they come from github.com)"; exit 1; }
}
# PEANUTS(linux): end

case "$1" in
  setup) setup ;;
  tables) tables "$2" ;;   # PEANUTS(linux)
  ""|-h|--help) sed -n '2,11p' "$0" | sed 's/^# \{0,1\}//' ;;
  *) [ -x "$ENV/venv/bin/python" ] && [ -x "$WRAP" ] || setup
     # PEANUTS(linux): the title ID as the packer reads it; a game it cannot read is the packer's to report
     T=$("$ENV/venv/bin/python" -B -c 'import sys; from pathlib import Path; sys.path.insert(0, sys.argv[1]); import pack_dump
print("%016X" % pack_dump.scan(Path(sys.argv[2]).resolve())[0])' "$ROOT/scripts" "$1" 2>/dev/null) && [ -n "$T" ] && tables "$T"
     DOTNET_ROOT="$ENV/dotnet" XLATE="$WRAP" exec "$ENV/venv/bin/python" "$ROOT/scripts/pack_android.py" "$@" ;;
esac
