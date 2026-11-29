# PEANUTS: Larian v13 shader containers.
"""Read GLSLC programs from Larian v13 archives in either a RomFS folder or a NUP."""
import contextlib
import posixpath
import struct
import zlib

import lz4.block
import lz4.frame
from romfs import open as rom_open

_ENTRY = struct.Struct('<256sIIIIII')
_GLSLC = bytes.fromhex('91688619')
_LIMIT = 128 << 20  # a single shader member or index, never the whole package


def read_exact(stream, size):
    if size < 0 or size > _LIMIT:
        raise ValueError(f'LSPK read size out of range: {size}')
    data = stream.read(size)
    if len(data) != size:
        raise ValueError('truncated LSPK data')
    return data


def inflate(data, size):
    if not 0 < size <= _LIMIT:
        raise ValueError(f'invalid decoded size {size}')
    decoder = zlib.decompressobj()
    raw = decoder.decompress(data, size + 1)
    if len(raw) != size or not decoder.eof:
        raise ValueError('zlib stream length differs from its declared size')
    return raw


def decode_member(data, method, size):
    if not size or method == 0:
        if size and len(data) != size:
            raise ValueError('stored LSPK member length mismatch')
        return data
    if method == 1:
        return inflate(data, size)
    if method != 2 or size > _LIMIT:
        raise ValueError(f'unsupported LSPK member encoding {method}, size {size}')
    if data.startswith(bytes.fromhex('04224d18')):
        decoder = lz4.frame.LZ4FrameDecompressor()
        raw = decoder.decompress(data, max_length=size + 1)
        if not decoder.eof:
            raise ValueError('incomplete or oversized LZ4 frame')
    else:
        raw = lz4.block.decompress(data, uncompressed_size=size)
    if len(raw) != size:
        raise ValueError('LZ4 member length mismatch')
    return raw


def programs(data, label, parse):
    if len(data) < 5:
        raise ValueError(f'{label}: truncated BSHD')
    field, = struct.unpack_from('>I', data)
    if not field & 0x80000000:
        raise ValueError(f'{label}: unknown BSHD encoding')
    body = inflate(data[4:], field & 0x7fffffff)
    # Each BSHD contains one linked program. Some material variants have no stages.
    begin = 0
    stages = {}
    group = None
    while (at := body.find(_GLSLC, begin)) >= 0:
        if at + 0x48 > len(body):
            raise ValueError(f'{label}: truncated GLSLC header')
        if group is None:
            group = f'{label}#GLSLC@{at:#x}#var'  # location of the first stage in the program
        size, = struct.unpack_from('<I', body, at + 0x44)
        if not 0x48 <= size <= len(body) - at:
            raise ValueError(f'{label}: invalid GLSLC size at {at}')
        records = parse(body[at:at + size], label, need=False)
        if not records:
            raise ValueError(f'{label}: unreadable GLSLC stage at {at}')
        for _, stage, control, code in records:
            if stage in stages:
                raise ValueError(f'{label}: duplicate {stage} stage')
            stages[stage] = (group, stage, control, code)
        begin = at + size
    if stages and set(stages) not in ({'vs', 'ps'}, {'cs'}):
        raise ValueError(f'{label}: unexpected stages {sorted(stages)}')
    return stages.values()


def scan(path, rel, found, parse):
    """Append shader records. Return False for another package format."""
    with contextlib.ExitStack() as stack:
        first = stack.enter_context(rom_open(path, 'rb'))
        length = first.seek(0, 2)
        if length < 40:
            return False
        first.seek(-8, 2)
        header_size, magic = struct.unpack('<I4s', read_exact(first, 8))
        if magic != b'LSPK':
            return False
        if not 40 <= header_size <= length:
            raise ValueError('invalid LSPK footer size')
        first.fileno()  # PEANUTS materializes a compressed NUP member for random access.
        first.seek(length - header_size)
        version, offset, size, parts = struct.unpack('<IIIH', read_exact(first, 14))
        if version != 13:
            return False
        if size < 4 or offset + size > length - header_size:
            raise ValueError('invalid LSPK index range')
        first.seek(offset)
        count, = struct.unpack('<I', read_exact(first, 4))
        if not count:
            return True
        if count * _ENTRY.size > _LIMIT:
            raise ValueError('LSPK index too large')
        index = lz4.block.decompress(read_exact(first, size - 4), uncompressed_size=count * _ENTRY.size)
        if len(index) != count * _ENTRY.size:
            raise ValueError('LSPK index length mismatch')
        streams = {0: first}
        for name, start, disk, usize, part, flags, _ in _ENTRY.iter_unpack(index):
            name = name.split(b'\0', 1)[0]
            if not name.lower().endswith(b'.bshd'):
                continue
            if part >= parts:
                raise ValueError(f'invalid LSPK part {part}')
            if part not in streams:
                stem, ext = posixpath.splitext(str(path))
                streams[part] = stack.enter_context(rom_open(f'{stem}_{part}{ext}', 'rb'))
                streams[part].fileno()
            stream = streams[part]
            stream.seek(start)
            member = decode_member(read_exact(stream, disk), flags & 15, usize)
            label = '/' + rel + '#' + name.decode('utf-8')
            found.extend(programs(member, label, parse))
    return True
