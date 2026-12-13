package dev.nxnative.android;

import java.io.File;
import java.io.IOException;
import java.nio.file.Files;
import java.util.ArrayList;
import java.util.List;

/**
 * PEANUTS: a file of a game's own RomFS for dev.peanuts.mods (a mod port that edits the game's own text archives, dev.peanuts.mods.ModPort), in upstream's
 * launcher package as CheatsBridge: Pack, Nup and DumpLayout are package-private. The RomFS is the one the built game plays (Pack.romfsPath): a dump folder's,
 * or a .nup's package.
 */
public final class GameFilesBridge {
    private GameFilesBridge() {}

    /** The indexes of the add-ons a start of the game has (Pack.aocLinks: what GameActivity links into DM_AOC_DIR), ascending. Reads the dumps: off the UI thread */
    public static List<Integer> addOns(File game, File packDir) throws IOException {
        List<Integer> out = new ArrayList<>();
        for (String link : Pack.read(packDir).aocLinks(game).keySet()) {   // <index>, <index>.nup or <index>.nsp
            int dot = link.indexOf('.');
            out.add(Integer.parseInt(dot < 0 ? link : link.substring(0, dot)));
        }
        out.sort(null);
        return out;
    }

    /** A whole RomFS file of the game the pack in packDir was built from (game: its dump folder or .nup); null when the game has no such file */
    public static byte[] romfsFile(File game, File packDir, String path) throws IOException {
        String romfs = Pack.read(packDir).romfsPath(game);
        if (romfs == null) throw new IOException("the game's RomFS is not there");
        Nup.Ref r = Nup.parse(romfs);
        if (r == null) {
            File f = new File(romfs, path);
            return f.isFile() ? Files.readAllBytes(f.toPath()) : null;
        }
        Nup nup = Nup.open(new File(r.path));
        Nup.Pkg p = r.selector == null ? nup.newest() : nup.find(r.selector);
        if (p == null) throw new IOException(romfs + ": no such package");
        Nup.Node x = nup.lookup(p, (r.sub.isEmpty() ? "romfs" : r.sub) + "/" + path);
        return x == null || x.dir ? null : nup.read(x, -1);
    }
}
