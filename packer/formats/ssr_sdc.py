"""Saber shader caches, loose or inside archives: the indexed caches of Saber Swarm (World War Z) and SnowRunner's prebuild files, and SnowRunner's compiled
cache (shadercachenx.sdc). Each layout has its own stream decoder; all of them hand their records to one NVN record check (sdc_record)."""
import re
import struct
import zlib

COMPILED = 20230112   # the compiled cache's first word: u32 version, u32 stream length, u32 inflated length, then one zlib stream
MAGICS = ((12, b'\x01\0\0\0'), (0, struct.pack('<I', COMPILED)))
JOB = None
SINGLE_STAGE = ('#SDC@',)


def takes(ss, path, rel, head, args):
    if len(args) != 2 or len(head) < 16:
        return False
    if struct.unpack_from('<I', head)[0] == COMPILED:
        return sdc_zlib_header(head, 12)
    blocks, entries, packed = struct.unpack_from('<3I', head)
    return 0 < blocks <= entries and packed >= 8


def scan(ss, path, rel, head, args, found, trees):
    blocks, entries, packed = struct.unpack_from('<3I', head)
    size = 12 + entries if blocks == COMPILED else 16 + 8 * blocks + 12 * entries + packed
    if size > ss.os.path.getsize(path):
        return None
    with ss.open(path, 'rb') as f:
        if not scan_blob(ss, f.read(), '/' + rel, found):
            return None
    return rel, ss.uniq_keys(found), ss.var_pairs(found), trees


def scan_blob(ss, d, label, out):
    label = label.replace('\\', '/')
    if header := sdc_header(d):
        out.extend(sdc_shaders(ss, d, label, header))
        return True
    if compiled_header(d):
        out.extend(compiled_shaders(ss, d, label))
        return True
    return False


def sdc_zlib_header(d, offset):
    cmf, flg = d[offset:offset + 2]
    return cmf & 15 == 8 and cmf >> 4 <= 7 and (cmf * 256 + flg) % 31 == 0 and not flg & 0x20


def sdc_header(d):
    """Recognize an untagged cache by its counts and a zlib stream at an indexed boundary."""
    if len(d) < 44:  # fixed header, one descriptor, one entry, empty zlib stream
        return None
    blocks, entries, packed = struct.unpack_from('<3I', d)
    payload = len(d) - packed
    minimum = 16 + 8 * blocks + 12 * entries
    if not (0 < blocks <= entries and minimum <= len(d) - 8):
        return None
    if minimum <= payload <= len(d) - 8 and sdc_zlib_header(d, payload):
        return blocks, entries, payload

    # Two independent index fields can identify a cache even when a total or the first zlib header is damaged.
    first_size, first_count = struct.unpack_from('<2I', d, 16)
    if not (0 < first_count <= entries and 8 <= first_size <= len(d) - minimum):
        return None
    if sdc_zlib_header(d, minimum) or (minimum == payload and (
            (blocks, first_count, first_size) == (1, entries, packed)
            or (first_size + 8 <= packed and sdc_zlib_header(d, payload + first_size)))):
        return blocks, entries, payload
    return None


def sdc_inflate(d, size):
    """Inflate exactly one stream of exactly size bytes."""
    if size > 1032 * len(d):  # at most 258 bytes per two bits in DEFLATE
        raise ValueError('indexed size exceeds the DEFLATE expansion limit')
    decoder = zlib.decompressobj()
    raw = decoder.decompress(d, size + 1)
    if len(raw) != size or not decoder.eof or decoder.unused_data or decoder.unconsumed_tail:
        raise ValueError('zlib stream does not match its compressed and inflated sizes')
    return raw


def sdc_record(ss, raw, at, length, where):
    """The NVN record of length bytes at raw[at:]: u64 control offset (32), u64 padded control length, u64 code length, u64 code offset, then the control
    section and the code area. Every layout's records are this one. → (where, stage, control, code); raises ValueError for a record that does not check."""
    if length < 32 + 0x760:
        raise ValueError(f'{where}: short NVN record')
    co, padded_ctl, kn, ko = struct.unpack_from('<4Q', raw, at)
    if co != 32 or ko != co + padded_ctl or ko + kn != length or not kn:
        raise ValueError(f'{where}: NVN offsets and sizes do not match the indexed span')
    cn = struct.unpack_from('<I', raw, at + co + 0x20)[0]
    if not 0x760 <= cn <= padded_ctl:
        raise ValueError(f'{where}: invalid NVN control length')
    ctl = raw[at + co:at + co + cn]
    code = raw[at + ko:at + length]
    if not (st := ss.glslc_stage(ctl, code)):
        raise ValueError(f'{where}: unknown NVN shader stage')
    if why := ss.check(where, st, ctl, code):
        raise ValueError(f'{where}: {why}')
    if st == 'cs' and not all(struct.unpack_from('<3I', ctl, 0x748)):
        raise ValueError(f'{where}: compute thread-group dimensions must be nonzero')
    if st != 'cs' and len(code) < 0x80:
        raise ValueError(f'{where}: short graphics code area')
    return where, st, ctl, code


def sdc_block(ss, d, start, sizes, label):
    """Inflate exactly one stream and extract NVN records at their indexed boundaries."""
    raw = sdc_inflate(d, sum(sizes))
    records = []
    offset = 0
    for length in sizes:
        at = offset
        offset += length
        # Other indexed entries hold metadata such as source names and defines.
        has_offset = length >= 8 and raw[at:at + 8] == b'\x20\0\0\0\0\0\0\0'
        has_control = length >= 36 and raw[at + 32:at + 36] == ss.CTL_MAGIC
        if not (has_offset or has_control):
            continue
        records.append(sdc_record(ss, raw, at, length, f'{label}#SDC@{start:#x}:{at:#x}'))
    return records


def compiled_header(d):
    """SnowRunner's compiled cache: u32 COMPILED, u32 stream length (the rest of the file), u32 inflated length, then one zlib stream."""
    if len(d) < 14 or struct.unpack_from('<I', d)[0] != COMPILED:
        return False
    return struct.unpack_from('<I', d, 4)[0] == len(d) - 12 and sdc_zlib_header(d, 12)


def compiled_shaders(ss, d, label):
    """The compiled cache has no index of its records: they lie between metadata (effect and pass names), each behind a u32 of its own length
    (2,930 of them in SnowRunner 1.0.38's shadercachenx.sdc). A record is the control magic 32 bytes into an NVN record header that its length word
    bounds; a magic inside an earlier record's span is that record's data. A recognized record that does not check skips the cache, as in the indexed layout."""
    try:
        raw = sdc_inflate(d[12:], struct.unpack_from('<I', d, 8)[0])
        records, end = [], 0
        for c in re.finditer(re.escape(ss.CTL_MAGIC), raw):
            at = c.start() - 32
            if at < 4 or at < end or raw[at:at + 8] != b'\x20\0\0\0\0\0\0\0':
                continue
            length = struct.unpack_from('<I', raw, at - 4)[0]
            if at + length > len(raw):
                raise ValueError(f'{label}#SDC@0xc:{at:#x}: record length runs past the cache')
            records.append(sdc_record(ss, raw, at, length, f'{label}#SDC@0xc:{at:#x}'))
            end = at + length
    except (ValueError, zlib.error) as e:
        print(f'[RED] {label}: SDC compiled cache: {e} (cache skipped)', flush=True)
        return []
    return records


def sdc_shaders(ss, d, label, header):
    """After the four-word header, each block descriptor gives its compressed size and entry count.
    Each entry is a hash, an inflated size, and a byte count followed by that many metadata bytes.
    The streams follow the last index entry in block order.
    """
    blocks, remaining, payload = header
    index, stream = 16, payload
    records = []
    for block in range(blocks):
        try:
            if index + 8 > payload:
                raise ValueError('truncated block descriptor')
            packed, count = struct.unpack_from('<2I', d, index)
            index += 8
            if not (0 < count <= min(remaining, (payload - index) // 12) and 8 <= packed <= len(d) - stream):
                raise ValueError('invalid block size or entry count')
            remaining -= count
            sizes = []
            for _ in range(count):
                if index + 12 > payload:
                    raise ValueError('truncated index entry')
                _, size, metadata = struct.unpack_from('<3I', d, index)
                index += 12 + metadata
                if index > payload:
                    raise ValueError('index metadata crosses into the compressed payload')
                sizes.append(size)
            records.extend(sdc_block(ss, d[stream:stream + packed], stream, sizes, label))
            stream += packed
        except (ValueError, zlib.error) as e:
            print(f'[RED] {label}: SDC block {block}: {e} (cache skipped)', flush=True)
            return []
    if index != payload or stream != len(d) or remaining:
        print(f'[RED] {label}: SDC index and stream totals do not match the header (cache skipped)', flush=True)
        return []
    return records
