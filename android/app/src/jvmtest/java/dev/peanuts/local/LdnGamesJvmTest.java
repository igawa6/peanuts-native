// PEANUTS: a test of the fork's own classes (Peanuts Local: which games get Play together)
package dev.peanuts.local;

import java.io.File;
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.ByteOrder;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;

/**
 * LdnGames on the JVM. Builds small module images (MOD0, a dynamic table, DT_HASH, symbols, strings) and reads them. With a folder as the argument it
 * writes them there and prints "name answer" per image, so the runner can read the same files with dm/tools/nso_syms.py; then "ok"
 */
public final class LdnGamesJvmTest {
    private static void eq(Object got, Object want, String what) {
        if (got == null ? want != null : !got.equals(want)) throw new AssertionError(what + ": got " + got + ", want " + want);
    }

    /** An image whose dynamic symbols are these names; defined[i]: the symbol has a section (an export), else an import. hash: DT_HASH or none */
    static byte[] image(String[] names, boolean[] defined, boolean hash) {
        ByteBuffer b = ByteBuffer.allocate(0x1000).order(ByteOrder.LITTLE_ENDIAN);
        b.putInt(4, 0x10);                                        // MOD0 at 0x10
        b.put(0x10, (byte) 'M').put(0x11, (byte) 'O').put(0x12, (byte) 'D').put(0x13, (byte) '0');
        b.putInt(0x14, 0x10);                                     // the dynamic table at MOD0 + 0x10
        int symtab = 0x200, strtab = 0x600, n = names.length + 1;
        StringBuilder strs = new StringBuilder("\0");
        int d = 0x20;
        if (hash) { b.putLong(d, 4).putLong(d + 8, 0x100); d += 16; b.putInt(0x100, 1).putInt(0x104, n); }
        b.putLong(d, 5).putLong(d + 8, strtab); d += 16;
        b.putLong(d, 6).putLong(d + 8, symtab); d += 16;
        for (int i = 0; i < names.length; i++) {
            int at = symtab + (i + 1) * 24;
            b.putInt(at, strs.length());
            b.put(at + 4, (byte) 0x12);                           // global function
            b.putShort(at + 6, (short) (defined[i] ? 7 : 0));
            strs.append(names[i]).append('\0');
        }
        byte[] s = strs.toString().getBytes(StandardCharsets.ISO_8859_1);
        b.putLong(d, 10).putLong(d + 8, s.length); d += 16;
        b.putLong(d, 0).putLong(d + 8, 0);
        for (int i = 0; i < s.length; i++) b.put(strtab + i, s[i]);
        return b.array();
    }

    public static void main(String[] args) throws IOException {
        File dir = args.length > 0 ? new File(args[0]) : Files.createTempDirectory("pn-ldn").toFile();
        String[][] names = {
            {"_ZN2nn3ldn10InitializeEv", "_ZN2nn6socket6SocketEiii"},                         // an import of nn::ldn
            {"_ZN2nn6socket6SocketEiii", "nnMain"},                                           // none
            {"_ZN2nn3ldn10InitializeEv", "nnMain"},                                           // nn::ldn defined in the module, not imported
            {"_ZN2nn3ldn13ScanPrivateEPNS0_11NetworkInfoE", "_ZN2nn4nifm10InitializeEv"},     // a Private variant counts too
        };
        boolean[][] defined = {{false, false}, {false, true}, {true, true}, {false, false}};
        boolean[] want = {true, false, false, true};
        for (int i = 0; i < names.length; i++) {
            File f = new File(dir, "img" + i + ".bin");
            Files.write(f.toPath(), image(names[i], defined[i], true));
            eq(LdnGames.importsLdn(f), want[i], "image " + i);
            if (args.length > 0) System.out.println(f.getName() + " " + want[i]);
        }
        // Not an image: no MOD0, a table that points past the end
        File bad = new File(dir, "bad.bin");
        Files.write(bad.toPath(), new byte[64]);
        try { LdnGames.importsLdn(bad); throw new AssertionError("no MOD0 read"); } catch (IOException expected) { /* refused */ }
        byte[] cut = image(names[0], defined[0], true);
        Files.write(bad.toPath(), java.util.Arrays.copyOf(cut, 0x300));
        try { LdnGames.importsLdn(bad); throw new AssertionError("cut image read"); } catch (IOException expected) { /* refused */ }
        if (!bad.delete()) throw new AssertionError("delete");

        // The tables: Hogwarts Legacy never, MK8D tested; every key a title ID
        File pack = new File(dir, "pack");
        pack.mkdirs();
        Files.write(new File(pack, "main.patched.bin").toPath(), image(names[0], defined[0], true));
        eq(LdnGames.offered("0100152000022000", pack), true, "an nn::ldn game");
        eq(LdnGames.offered("0100f7e00c70e000", pack), false, "Hogwarts Legacy: imports nn::ldn without local play");
        eq(LdnGames.offered("0100152000022000", new File(dir, "no pack")), false, "not built");
        eq(LdnGames.tested("0100152000022000"), true, "MK8D tested");
        eq(LdnGames.tested("01006F8002326000"), false, "ACNH not tested yet");
        for (String id : LdnGames.listed()) eq(id.matches("[0-9A-F]{16}"), true, "title ID " + id);
        new File(pack, "main.patched.bin").delete();
        pack.delete();
        System.out.println("ok");
    }
}
