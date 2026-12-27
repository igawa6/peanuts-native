package dev.peanuts.online;

import android.content.Context;

import java.io.File;
import java.util.Collections;
import java.util.List;

/**
 * Course World on Open Course World (opencourse.world), Super Mario Maker 2's community course server. EXPERIMENT: no page and no sign-in. A game whose
 * profile says online_play ocw goes there when the player's own ocw-config.json, which that site makes, lies in the app's files folder
 * (engine/peanuts/net/pn_ocw.c reads it; its token never goes through the environment or a log). Without the file nothing changes.
 */
public final class Ocw {
    private Ocw() {}

    /** The start's lines (PlayMode.complete), or none */
    public static List<String> lines(Context c, String titleId) {
        if (titleId == null || !Nextendo.onlinePlay(titleId).trim().equals("ocw")) return Collections.emptyList();
        File dir = c.getExternalFilesDir(null), f = dir == null ? null : new File(dir, "ocw-config.json");
        if (f == null || !f.isFile()) return Collections.emptyList();
        return List.of(OnlineEnv.ONLINE + "=1", OnlineEnv.OCW + "=" + f.getPath());
    }
}
