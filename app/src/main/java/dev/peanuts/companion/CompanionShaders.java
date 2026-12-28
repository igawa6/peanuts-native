package dev.peanuts.companion;

import java.io.File;

import dev.peanuts.mods.ModShaders;

/**
 * The shaders a companion changes (peanuts-docs/development/android/SHADERS.md "Shaders a companion changes"). A companion that writes into the code of a shader while the game
 * runs says so in its package ({@link #CHANGES}); {@link #TOOL} makes those shaders from the player's own game files and translates them in the packer, as a mod's are
 * (dev.peanuts.mods.ModShaders, PackService MSG_MOD_SHADERS), into &lt;companion&gt;/shaders/v-&lt;DMSH_VK_CHAIN&gt;/, or leaves the answer "none" there. They go with the companion:
 * another version of it is asked again. A start passes the library as {@link #ENV} (vka_shader.c). Plain Java, so it is tested on the JVM alone (tests/test_mod_shaders_java.py)
 */
public final class CompanionShaders {
    private CompanionShaders() {}

    public static final String ENV = "PN_COMPANION_SHLIB", TOOL = "engine/peanuts/mods/companion_shaders.py", CHANGES = "dualscreen/shader_changes.json";
    /** Beside ModShaders' keys in the packer's message: the companion's folder and the game (its folder or .nup), whose files the tool reads */
    public static final String KEY_COMPANION = "companion", KEY_GAME = "game";
    /** Its name in the packer's log and in the wait's text (ModShaders.progressText) */
    public static final String NAME = "Companion";

    /** Whether the package in this folder says that it changes shaders */
    public static boolean changes(File companion) { return companion != null && new File(companion, CHANGES).isFile(); }

    /** Whether the tool has still to run for a companion that changes shaders: no library and no "none" for this shader version, nor a failure (as ModShaders.todo) */
    public static boolean todo(File companion, String chain) {
        return changes(companion) && !ModShaders.done(companion, chain) && !new File(ModShaders.dir(companion, chain), ModShaders.FAILED_MARK).isFile();
    }

    /** The {@link #ENV} line of a start: the companion's library; null when it has none. A companion can tell by it whether what it writes into a shader is drawn */
    public static String envLine(File companion, String chain) {
        File l = changes(companion) ? ModShaders.lib(companion, chain) : null;
        return l != null && l.isFile() ? ENV + "=" + l.getPath() : null;
    }

    /** The line under the wait's text when only the companion's shaders are translated */
    public static String waitText() { return "Once for each version of the companion: what it changes in the game is drawn only with them. Then the game starts."; }
}
