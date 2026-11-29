#!/bin/sh
# Publishes the build kits of a release (peanuts/docs/BUILD-KITS.md) to the "kits" pre-release of the app's own repository, where a remote APK
# (-PnxKits=remote, every -PnxRelease build) downloads them. Run it after the release APK is built, from the same tree:
#
#   cd android/app && ./gradlew nxKits -PnxApp=peanuts -PnxVersion=<version> -PnxGames=<the release's games>   (writes build/nxkits)
#   peanuts/scripts/release-kits.sh <version> [--dry-run]
#
# - makes the "kits" release when it is not there (a pre-release, never Latest; the updater only offers releases with an .apk, so it ignores this one);
# - uploads only the kits whose file is not there yet: a kit's name carries its SHA-256, so an unchanged kit is never uploaded twice, and a fixed one is a
#   new file no cache can confuse with the old;
# - counts each game's rev against the manifest of this version already published (a changed kit gets the next rev), then uploads the manifest
#   kits-<version>.tsv over the old one. A fix of a game's tables is a new manifest of the same version: phones see it at their next build or check.
#
# A fix must not change the tools: the app version's own tools and host read the kit. Kits are added, never deleted here.
#
# usage: release-kits.sh <version> [--dry-run]     (PN_KITS_REPO=<owner/name> publishes to another repository, for a test)

set -eu
cd "$(git rev-parse --show-toplevel)"
version=${1:?usage: release-kits.sh <version> [--dry-run]}
dry=${2:-}
repo=${PN_KITS_REPO:-igawa6/peanuts-native}
dir=android/app/build/nxkits
manifest=$dir/kits-$version.tsv
[ -f "$manifest" ] || { echo "no $manifest: run ./gradlew nxKits -PnxVersion=$version in android/app first" >&2; exit 1; }
head -1 "$manifest" | grep -q "	app $version	" || { echo "$manifest is not for $version" >&2; exit 1; }
run() { if [ "$dry" = --dry-run ]; then echo "would run: $*"; else "$@"; fi; }

tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT

if ! gh release view kits --repo "$repo" >/dev/null 2>&1; then
    run gh release create kits --repo "$repo" --prerelease --title "Build kits" \
        --notes "Each game's build kit for the app's builds, and one manifest per app version. The app downloads them itself; nothing to do here."
fi
gh release view kits --repo "$repo" --json assets --jq '.assets[].name' > "$tmp/there" 2>/dev/null || : > "$tmp/there"

# the published manifest of this version, for the revs
if grep -qx "kits-$version.tsv" "$tmp/there"; then
    gh release download kits --repo "$repo" --pattern "kits-$version.tsv" --dir "$tmp/online" >/dev/null
else
    mkdir -p "$tmp/online"; : > "$tmp/online/kits-$version.tsv"
fi
awk -F'\t' -v OFS='\t' 'NR == FNR { if ($0 !~ /^#/ && NF >= 5) { rev[$1] = $2; sha[$1] = $5 } next }
    /^#/ { print; next }
    { if ($1 in sha) $2 = (sha[$1] == $5 ? rev[$1] : rev[$1] + 1); print }' "$tmp/online/kits-$version.tsv" "$manifest" > "$tmp/kits-$version.tsv"

new=0; kept=0; bytes=0
for f in $(awk -F'\t' '!/^#/ { print $3 }' "$tmp/kits-$version.tsv"); do
    if grep -qx "$f" "$tmp/there"; then kept=$((kept + 1)); continue; fi
    run gh release upload kits "$dir/$f" --repo "$repo"
    new=$((new + 1)); bytes=$((bytes + $(wc -c < "$dir/$f")))
done
run gh release upload kits "$tmp/kits-$version.tsv" --repo "$repo" --clobber
changed=$(awk -F'\t' '!/^#/ && $2 > 1 { n++ } END { print n + 0 }' "$tmp/kits-$version.tsv")
echo "build kits for $version on $repo: $new uploaded ($((bytes / 1024)) KB), $kept already there, $changed with a rev above 1"
