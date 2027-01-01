# A file Splatoon 2 keeps encrypted in its RomFS (gear an update brought before it was announced: 8 of 5.5.2's files): AES-128-CBC, padded as PKCS #7, then the 8 bytes 'nisasyst'.
# The key and the IV are 16 bytes each, written as hexadecimal digits that sead's random generator picks out of a string of 256 digits in main; its seed is the CRC-32 of the file's path
# in the RomFS ("Model/<name>.szs"). The string is looked for in main's image and nothing about it is stored here. Format: the public notes on OatmealDome's Nisasyst.
import re, zlib

TAIL = b'nisasyst'
HEADS = (b'Yaz0', b'SARC')   # what the plain file begins with: a wrong key passes the padding check alone once in 255 tries
DIGITS = re.compile(rb'(?<![0-9a-f])[0-9a-f]{256}(?![0-9a-f])')
CHUNK = 1 << 20   # a multiple of the block

class Error(ValueError): pass


def _random(seed):
    """sead::Random: xorshift128 whose state is filled from the seed"""
    s, st = seed & 0xffffffff, []
    for i in range(1, 5): s = (0x6C078965 * (s ^ (s >> 30)) + i) & 0xffffffff; st.append(s)
    a, b, c, d = st
    while True:
        t = (a ^ (a << 11)) & 0xffffffff
        a, b, c, d = b, c, d, (t ^ (t >> 8) ^ d ^ (d >> 19)) & 0xffffffff
        yield d


def key_iv(digits, path):
    r = _random(zlib.crc32(path.encode('utf-8')))
    pick = lambda: int(bytes((digits[next(r) >> 24], digits[next(r) >> 24])), 16)
    return bytes(pick() for _ in range(16)), bytes(pick() for _ in range(16))


_found = (None, ())
def _digit_strings(image):
    """main's strings of exactly 256 hexadecimal digits; the last image's are kept, as a split asks for each file"""
    global _found
    if _found[0] is not image: _found = (image, tuple(dict.fromkeys(m.group() for m in DIGITS.finditer(image))))
    return _found[1]


def _cbc(aes, key, prev, d):
    p = aes(key, d)
    return (int.from_bytes(p, 'big') ^ int.from_bytes(prev + d[:-16], 'big')).to_bytes(len(d), 'big')


def decrypt(d, paths, image):
    """The plain bytes of file d with the digits of main's image; paths: the RomFS paths it may have (one is its own). Error when no string and path open it"""
    n = len(d) - len(TAIL)
    if bytes(d[-len(TAIL):]) != TAIL or n <= 0 or n % 16: raise Error('not a nisasyst file')
    import uepak   # AES ECB: CommonCrypto on the Mac, _nxaes elsewhere (uepak.aes_decrypt)
    block = lambda at: bytes(d[at:at + 16])
    for digits in _digit_strings(image):
        for path in paths:
            key, iv = key_iv(digits, path)   # the first block and the padding tell whether these are the ones, before the whole file is decrypted
            if not _cbc(uepak.aes_decrypt, key, iv, block(0)).startswith(HEADS): continue
            last = _cbc(uepak.aes_decrypt, key, block(n - 32) if n > 16 else iv, block(n - 16)); pad = last[15]
            if not 1 <= pad <= 16 or last[-pad:] != bytes([pad]) * pad: continue
            out = bytearray()
            for at in range(0, n, CHUNK): out += _cbc(uepak.aes_decrypt, key, block(at - 16) if at else iv, bytes(d[at:min(at + CHUNK, n)]))
            del out[-pad:]
            return bytes(out)
    raise Error('no string of 256 hexadecimal digits in main opens it')
