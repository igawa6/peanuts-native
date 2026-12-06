package dev.peanuts.mods;

import java.io.ByteArrayOutputStream;
import java.io.File;
import java.io.IOException;
import java.io.RandomAccessFile;
import java.nio.ByteBuffer;
import java.nio.ByteOrder;
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.util.Arrays;
import java.util.Collection;
import java.util.HashMap;
import java.util.HashSet;
import java.util.Map;
import java.util.Set;
import java.util.TreeMap;
import java.util.zip.DataFormatException;
import java.util.zip.Inflater;

/**
 * Unreal Engine pak files, version 11 (UE 4.26 and later), as far as the mods need them: read a few files out of a game's pak (the config files a cvar mod starts from) and write a
 * small patch pak (the merged config). Plain Java, no android.*, so a JVM test runs it (peanuts/tests/test_ue_cvar_mods.py), and dm/gfx/tools/uepak.py reads what it writes.
 * <p>
 * Footer (the last 0xdd bytes): encryption key GUID (16), encrypted-index flag (1), magic 0x5A6F12E1, version (u32), index offset (u64), index size (u64), index SHA-1 (20), five
 * 32-byte compression method names. Primary index: the mount point (FString), the entry count, a path hash seed, an optional path hash index, the full directory index (offset, size, SHA-1),
 * the encoded entries (i32 size + bytes) and a count of unencoded entries. Full directory index: i32 directories, each its name (FString, a slash at the end, none at the start, "/" for the root)
 * and its files (i32 count, then name and the file's offset into the encoded entries). An encoded entry is a u32 of bit fields (0-5 compression block size / 2048, 6-21 block count, 22 encrypted,
 * 23-28 compression method, 29-31: the compressed size, the size and the offset fit 32 bits) followed by the offset, the size and, for a compressed file, the compressed size and each block's
 * size; the file's data follows a 53-byte FPakEntry (+ 4 + 16 per block when compressed) at its offset. What is not read here (an encrypted index, an Oodle block, another version) is an
 * IOException, so the caller says the mod cannot be applied and plays without it. The writer stores files uncompressed and without a path hash index, which the engine reads through the
 * full directory index (Biomutant's engine reads it).
 */
public final class UePak {
    private UePak() {}

    public static final int VERSION = 11;
    private static final int MAGIC = 0x5A6F12E1, FOOTER = 0xdd, ENTRY_HEADER = 53;

    // ---- reading

    /** The named files' bytes (a name left out of the result is not in this pak); the names have no leading slash, relative to the mount point ("Biomutant/Config/DefaultEngine.ini") */
    public static Map<String, byte[]> read(File pak, Collection<String> wanted) throws IOException {
        Map<String, byte[]> out = new HashMap<>();
        Set<String> want = new HashSet<>(wanted);
        try (RandomAccessFile f = new RandomAccessFile(pak, "r")) {
            long length = f.length();
            if (length < FOOTER) throw new IOException(pak.getName() + ": too short for a pak");
            byte[] foot = readAt(f, length - FOOTER, FOOTER);
            ByteBuffer fb = ByteBuffer.wrap(foot).order(ByteOrder.LITTLE_ENDIAN);
            if (fb.getInt(17) != MAGIC) throw new IOException(pak.getName() + ": not a pak (no magic at the end)");
            int version = fb.getInt(21);
            if (version != VERSION) throw new IOException(pak.getName() + ": pak version " + version + " (only " + VERSION + " is read)");
            if (foot[16] != 0) throw new IOException(pak.getName() + ": the index is encrypted");
            long indexOff = fb.getLong(25), indexSize = fb.getLong(33);
            String[] methods = new String[5];
            for (int i = 0; i < 5; i++) methods[i] = cString(foot, 61 + 32 * i, 32);
            Reader r = new Reader(readAt(f, indexOff, checkedSize(indexSize, length)));
            r.fstr();   // the mount point ("../../../")
            r.i32(); r.i64();   // the entry count, the path hash seed
            if (r.i32() != 0) { r.i64(); r.i64(); r.skip(20); }   // the path hash index: not needed with the full directory index
            if (r.i32() == 0) throw new IOException(pak.getName() + ": no full directory index");
            long dirOff = r.i64(), dirSize = r.i64(); r.skip(20);
            byte[] encoded = r.bytes(r.i32());
            if (r.i32() != 0) throw new IOException(pak.getName() + ": unencoded entries are not read");
            Reader d = new Reader(readAt(f, dirOff, checkedSize(dirSize, length)));
            int nd = d.i32();
            Set<String> wantDirs = new HashSet<>();
            for (String w : want) wantDirs.add(dirOf(w));
            for (int i = 0; i < nd; i++) {
                String dn = d.fstr();
                int nf = d.i32();
                boolean mine = wantDirs.contains(dn.startsWith("/") && dn.length() > 1 ? dn.substring(1) : dn);
                for (int j = 0; j < nf; j++) {
                    String fn = d.fstr(); int off = d.i32();
                    if (!mine) continue;
                    String path = (dn.startsWith("/") ? dn.substring(1) : dn);
                    path = "/".equals(path) ? fn : path + fn;
                    if (want.contains(path)) out.put(path, fileBytes(f, encoded, off, methods, pak.getName() + ":" + path));
                }
            }
        }
        return out;
    }

    private static String dirOf(String path) { int i = path.lastIndexOf('/'); return i < 0 ? "/" : path.substring(0, i + 1); }

    private static int checkedSize(long n, long length) throws IOException {
        if (n < 0 || n > length || n > Integer.MAX_VALUE / 2) throw new IOException("a pak index of " + n + " bytes in a file of " + length);
        return (int) n;
    }

    private static byte[] fileBytes(RandomAccessFile f, byte[] encoded, int at, String[] methods, String what) throws IOException {
        Reader r = new Reader(encoded); r.pos = at;
        long v = r.u32();
        long bsz = (v & 0x3f) << 11;
        if ((v & 0x3f) == 0x3f) bsz = r.u32();
        int nblk = (int) (v >> 6 & 0xffff), meth = (int) (v >> 23 & 0x3f);
        boolean enc = (v >> 22 & 1) != 0;
        long off = (v >> 31 & 1) != 0 ? r.u32() : r.i64(), raw = (v >> 30 & 1) != 0 ? r.u32() : r.i64();
        long size = meth != 0 ? ((v >> 29 & 1) != 0 ? r.u32() : r.i64()) : raw;
        if (enc) throw new IOException(what + " is encrypted");
        if (raw > (64 << 20)) throw new IOException(what + " is " + raw + " bytes: not a config file");
        if (meth == 0) return readAt(f, off + ENTRY_HEADER, (int) size);
        String method = meth <= methods.length ? methods[meth - 1] : "";
        if (!"Zlib".equals(method)) throw new IOException(what + " is compressed with " + (method.isEmpty() ? "method " + meth : method) + ": only Zlib is read");
        if (nblk == 1 && bsz == 0) bsz = raw;
        long cur = ENTRY_HEADER + 4 + 16L * nblk;
        ByteArrayOutputStream out = new ByteArrayOutputStream((int) raw);
        for (int b = 0; b < nblk; b++) {
            int s = (int) (nblk == 1 ? size : r.u32());
            byte[] comp = readAt(f, off + cur, s); cur += s;
            int want = (int) Math.min(bsz, raw - out.size());
            Inflater inf = new Inflater();
            try {
                inf.setInput(comp);
                byte[] buf = new byte[want];
                int got = 0;
                while (got < want && !inf.finished()) { int n = inf.inflate(buf, got, want - got); if (n == 0 && (inf.needsInput() || inf.needsDictionary())) break; got += n; }
                if (got != want) throw new IOException(what + ": a Zlib block gave " + got + " of " + want + " bytes");
                out.write(buf, 0, got);
            } catch (DataFormatException e) {
                throw new IOException(what + ": bad Zlib data (" + e.getMessage() + ")");
            } finally { inf.end(); }
        }
        return out.toByteArray();
    }

    private static byte[] readAt(RandomAccessFile f, long off, int n) throws IOException {
        byte[] b = new byte[n];
        f.seek(off); f.readFully(b);
        return b;
    }

    private static String cString(byte[] b, int off, int n) {
        int e = off; while (e < off + n && b[e] != 0) e++;
        return new String(b, off, e - off, StandardCharsets.UTF_8);
    }

    private static final class Reader {
        final ByteBuffer b; int pos;
        Reader(byte[] d) { b = ByteBuffer.wrap(d).order(ByteOrder.LITTLE_ENDIAN); }
        void skip(int n) { pos += n; }
        int i32() throws IOException { need(4); int v = b.getInt(pos); pos += 4; return v; }
        long u32() throws IOException { return i32() & 0xffffffffL; }
        long i64() throws IOException { need(8); long v = b.getLong(pos); pos += 8; return v; }
        byte[] bytes(int n) throws IOException { if (n < 0) throw new IOException("a negative length"); need(n); byte[] o = Arrays.copyOfRange(b.array(), pos, pos + n); pos += n; return o; }
        String fstr() throws IOException {
            int n = i32();
            if (n == 0) return "";
            if (n > 0) { byte[] s = bytes(n); return new String(s, 0, n - 1, StandardCharsets.UTF_8); }
            byte[] s = bytes(-n * 2);   // a negative length: UTF-16, the NUL counted
            return new String(s, 0, s.length - 2, StandardCharsets.UTF_16LE);
        }
        private void need(int n) throws IOException { if (pos < 0 || n < 0 || pos + n > b.capacity()) throw new IOException("a pak index that ends early"); }
    }

    // ---- writing

    /** A pak holding these files (path relative to the mount point, "Biomutant/Config/Switch/SwitchDeviceProfiles.ini" → bytes), stored, mount point "../../../" */
    public static byte[] build(Map<String, byte[]> files) {
        TreeMap<String, byte[]> sorted = new TreeMap<>(files);
        ByteArrayOutputStream data = new ByteArrayOutputStream(), encoded = new ByteArrayOutputStream();
        Map<String, Integer> offsets = new HashMap<>();
        for (Map.Entry<String, byte[]> e : sorted.entrySet()) {
            byte[] c = e.getValue(); long off = data.size();
            ByteBuffer h = ByteBuffer.allocate(ENTRY_HEADER).order(ByteOrder.LITTLE_ENDIAN);
            h.putLong(0).putLong(c.length).putLong(c.length).putInt(0).put(sha1(c)).put((byte) 0).putInt(0);   // offset 0, the sizes, no compression, the hash, not encrypted, no blocks
            data.write(h.array(), 0, ENTRY_HEADER); data.write(c, 0, c.length);
            offsets.put(e.getKey(), encoded.size());
            ByteBuffer en = ByteBuffer.allocate(12).order(ByteOrder.LITTLE_ENDIAN);
            en.putInt((int) ((1L << 31) | (1L << 30) | (1L << 29))).putInt((int) off).putInt(c.length);   // stored: the offset and the size fit 32 bits
            encoded.write(en.array(), 0, 12);
        }
        TreeMap<String, TreeMap<String, Integer>> dirs = new TreeMap<>();
        dirs.put("/", new TreeMap<>());
        for (String path : sorted.keySet()) {
            String[] parts = path.split("/");
            StringBuilder p = new StringBuilder();
            for (int i = 0; i < parts.length - 1; i++) { p.append(parts[i]).append('/'); dirs.computeIfAbsent(p.toString(), k -> new TreeMap<>()); }
            dirs.get(parts.length > 1 ? p.toString() : "/").put(parts[parts.length - 1], offsets.get(path));
        }
        ByteArrayOutputStream di = new ByteArrayOutputStream();
        putInt(di, dirs.size());
        for (Map.Entry<String, TreeMap<String, Integer>> d : dirs.entrySet()) {
            putFstr(di, d.getKey()); putInt(di, d.getValue().size());
            for (Map.Entry<String, Integer> f : d.getValue().entrySet()) { putFstr(di, f.getKey()); putInt(di, f.getValue()); }
        }
        byte[] dindex = di.toByteArray();
        long dirOff = data.size(), indexOff = dirOff + dindex.length;
        ByteArrayOutputStream pi = new ByteArrayOutputStream();
        putFstr(pi, "../../../"); putInt(pi, sorted.size()); putLong(pi, 0); putInt(pi, 0);   // the mount point, the count, the seed, no path hash index
        putInt(pi, 1); putLong(pi, dirOff); putLong(pi, dindex.length); pi.write(sha1(dindex), 0, 20);   // the full directory index
        putInt(pi, encoded.size()); pi.write(encoded.toByteArray(), 0, encoded.size()); putInt(pi, 0);
        byte[] pindex = pi.toByteArray();
        ByteBuffer foot = ByteBuffer.allocate(FOOTER).order(ByteOrder.LITTLE_ENDIAN);
        foot.position(17); foot.putInt(MAGIC).putInt(VERSION).putLong(indexOff).putLong(pindex.length).put(sha1(pindex));
        ByteArrayOutputStream out = new ByteArrayOutputStream(data.size() + dindex.length + pindex.length + FOOTER);
        out.write(data.toByteArray(), 0, data.size()); out.write(dindex, 0, dindex.length); out.write(pindex, 0, pindex.length); out.write(foot.array(), 0, FOOTER);
        return out.toByteArray();
    }

    private static byte[] sha1(byte[] b) {
        try { return MessageDigest.getInstance("SHA-1").digest(b); } catch (NoSuchAlgorithmException e) { throw new IllegalStateException(e); }
    }
    private static void putInt(ByteArrayOutputStream o, int v) { o.write(v); o.write(v >> 8); o.write(v >> 16); o.write(v >> 24); }
    private static void putLong(ByteArrayOutputStream o, long v) { putInt(o, (int) v); putInt(o, (int) (v >> 32)); }
    private static void putFstr(ByteArrayOutputStream o, String s) {
        byte[] b = s.getBytes(StandardCharsets.UTF_8);
        putInt(o, b.length + 1); o.write(b, 0, b.length); o.write(0);
    }
}
