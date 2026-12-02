# Peanuts Native: sourced by the AppImage's AppRun (peanuts/linux/build-appimage.sh adds the line) after the frame rate options, with $PACK, setdef and note.
# The profile's reviewed FPSLocker rows for the game, as the Android app passes them (GameActivity.java): the pack's game.tsv fpslocker / fps_memory rows
# as DM_FPSLOCKER, its fpslocker_plan / fps_plan rows as DM_FPSLOCKER_PLAN, and DM_FPSLOCKER_INTERVAL=1. Without them a game whose frame rate is set by
# such rows runs at its own rate (DRAGON BALL: Sparking! ZERO 2.0.76: 30 fps instead of 60).
# Left as the game is: a profile with fps_plan_120 rows (the Android app's 120 fps modes, which this window does not offer), and a profile with a code plan
# but none for the pack's main build (the host refuses a plan for another build; the Android app starts that game Game owned).
# A DM_FPSLOCKER line in settings.env or <title ID>.env wins over all of this (nothing here is set then); an empty one (DM_FPSLOCKER=) leaves the game's own rate.
pn_main=$(awk -F'\t' '$1=="build" && $2 ~ /^main=/ {sub(/^main=/, "", $2); print $2; exit}' "$PACK/pack.tsv" 2>/dev/null)
pn_lock=$(awk -F'\t' '($1=="fpslocker" || $1=="fps_memory") && NF==6 {printf "%s%s,%s,%s,%s,%s", s, $2, $3, $4, $5, $6; s=";"}' "$PACK/game.tsv" 2>/dev/null)
pn_plan=$(awk -F'\t' '($1=="fpslocker_plan" || $1=="fps_plan") && NF==5 {printf "%s%s,%s,%s,%s", s, $2, $3, $4, $5; s=";"}' "$PACK/game.tsv" 2>/dev/null)
if [ -n "$pn_lock$pn_plan" ]; then
  if [ -n "${DM_FPSLOCKER+x}" ]; then
    note "FPSLocker: DM_FPSLOCKER from the settings (${DM_FPSLOCKER:-empty: the game's own frame rate})"
  elif awk -F'\t' '$1=="fps_plan_120"{f=1} END{exit !f}' "$PACK/game.tsv" 2>/dev/null; then
    note "FPSLocker: the profile's rows are for the Android app's 120 fps modes; the game's own frame rate"
  elif [ -n "$pn_plan" ] && ! printf '%s\n' "$pn_plan" | tr ';' '\n' | grep -q "^$pn_main,"; then
    note "FPSLocker: no code plan for main build ${pn_main:-?}; the game's own frame rate"
  else
    setdef DM_FPSLOCKER_INTERVAL 1
    [ -n "$pn_plan" ] && setdef DM_FPSLOCKER_PLAN "$pn_plan"
    [ -n "$pn_lock" ] && setdef DM_FPSLOCKER "$pn_lock"
    note "FPSLocker: the profile's rows (DM_FPSLOCKER ${DM_FPSLOCKER:-none}, DM_FPSLOCKER_PLAN ${DM_FPSLOCKER_PLAN:-none})"
  fi
fi
unset pn_main pn_lock pn_plan
