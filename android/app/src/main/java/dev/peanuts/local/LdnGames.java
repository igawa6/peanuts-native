package dev.peanuts.local;

import java.io.File;
import java.io.IOException;
import java.io.RandomAccessFile;
import java.nio.ByteBuffer;
import java.nio.ByteOrder;
import java.nio.charset.StandardCharsets;
import java.util.Map;
import java.util.Set;

/**
 * Which games get "Play together": every game whose main imports nn::ldn (the local wireless interface Pia and the other libraries use), read from the
 * built pack's main.patched.bin, the module image with its dynamic tables unchanged at 1:1 offsets (the same table dm/tools/nso_syms.py dynsyms reads;
 * the scan of five packs: the design's measure/imports.md); less the games in {@link #NO_LOCAL}, which import it without having local play. A game in
 * {@link #TESTED} is marked Tested, every other one "Not tested yet". Plain Java: LdnGamesJvmTest.
 */
public final class LdnGames {
    private LdnGames() {}

    /** Games that import nn::ldn without local play: no Play together for them. Title ID, then why */
    public static final Map<String, String> NO_LOCAL = Map.of(
            "0100F7E00C70E000", "Hogwarts Legacy: no multiplayer; it imports nn::ldn anyway (its note, dm/games/0100F7E00C70E000/README.md)");

    /** Games played together between two devices and found working: title ID, then what was checked */
    public static final Map<String, String> TESTED = Map.of(
            "0100152000022000", "Mario Kart 8 Deluxe 4.0.1: a full race between two Android devices, each as host once (2026-11-29)");

    /**
     * How a game names its local play, for the steps the Play together pages show (the canvas' P2, P7, T3 and T4): title ID, then {its short name, the
     * mode, where the player's name shows}. Every other game gets the general words ("open its local play")
     */
    public static final Map<String, String[]> PLAY = Map.of(
            "0100152000022000", new String[] {"Mario Kart", "Wireless Play", "race"});

    /** The game's words for its local play (PLAY), null for the general ones */
    public static String[] play(String titleId) { return titleId == null ? null : PLAY.get(titleId.toUpperCase(java.util.Locale.ROOT)); }

    /** Whether the game gets Play together: main imports nn::ldn and the game is not in NO_LOCAL. Reads the pack's main image (a few small reads) */
    public static boolean offered(String titleId, File packDir) throws IOException {
        if (titleId == null || packDir == null || NO_LOCAL.containsKey(titleId.toUpperCase(java.util.Locale.ROOT))) return false;
        File main = new File(packDir, "main.patched.bin");
        return main.isFile() && importsLdn(main);
    }

    public static boolean tested(String titleId) { return titleId != null && TESTED.containsKey(titleId.toUpperCase(java.util.Locale.ROOT)); }

    /** Whether the module image imports a function of nn::ldn: an undefined dynamic symbol whose name starts with _ZN2nn3ldn. IOException: not an image this reads */
    public static boolean importsLdn(File image) throws IOException {
        try (RandomAccessFile f = new RandomAccessFile(image, "r")) {
            long len = f.length();
            long mod0 = u32(read(f, 4, 4, len), 0);
            if (!"MOD0".equals(new String(read(f, mod0, 4, len).array(), StandardCharsets.ISO_8859_1))) throw new IOException("no MOD0 header");
            long dyn = mod0 + read(f, mod0 + 4, 4, len).getInt(0);
            long hash = -1, strtab = -1, symtab = -1, strsz = -1;
            for (int i = 0; i < 4096; i++) {   // first of each tag, as nso_syms.py takes it
                ByteBuffer e = read(f, dyn + i * 16L, 16, len);
                long tag = e.getLong(0), v = e.getLong(8);
                if (tag == 0) break;
                if (tag == 4 && hash < 0) hash = v;
                else if (tag == 5 && strtab < 0) strtab = v;
                else if (tag == 6 && symtab < 0) symtab = v;
                else if (tag == 10 && strsz < 0) strsz = v;
            }
            if (strtab < 0 || symtab < 0) throw new IOException("no dynamic symbol table");
            long n = hash >= 0 ? u32(read(f, hash + 4, 4, len), 0) : (strtab - symtab) / 24;
            if (strsz < 0) strsz = Math.min(len - strtab, 1 << 24);
            if (n < 0 || n > 1 << 20 || strsz > 1 << 26) throw new IOException("a dynamic table out of range");
            ByteBuffer syms = read(f, symtab, (int) n * 24, len), strs = read(f, strtab, (int) strsz, len);
            byte[] want = "_ZN2nn3ldn".getBytes(StandardCharsets.ISO_8859_1);
            for (int i = 1; i < n; i++) {
                long name = u32(syms, i * 24);
                int shndx = syms.getShort(i * 24 + 6) & 0xffff;
                if (shndx != 0 || name + want.length > strsz) continue;
                boolean match = true;
                for (int k = 0; k < want.length && match; k++) match = strs.get((int) name + k) == want[k];
                if (match) return true;
            }
            return false;
        }
    }

    private static long u32(ByteBuffer b, int at) { return b.getInt(at) & 0xffffffffL; }

    private static ByteBuffer read(RandomAccessFile f, long at, int n, long len) throws IOException {
        if (at < 0 || n < 0 || at + n > len) throw new IOException("past the end of the image");
        byte[] b = new byte[n];
        f.seek(at);
        f.readFully(b);
        return ByteBuffer.wrap(b).order(ByteOrder.LITTLE_ENDIAN);
    }

    /** The games of both tables, for the test (each a 16-hex title ID) */
    static Set<String> listed() {
        java.util.Set<String> s = new java.util.TreeSet<>(NO_LOCAL.keySet());
        s.addAll(TESTED.keySet());
        s.addAll(PLAY.keySet());
        return s;
    }
}
