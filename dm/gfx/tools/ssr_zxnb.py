# MonoGame XNB files wrapped in raw DEFLATE, named .zxnb (Teenage Mutant Ninja Turtles: Shredder's Revenge: 1,547 in Content, 13 of them effects in Content/Shaders, with 24 shaders).
# Raw DEFLATE has no magic, so the claim is the file name. Only effects (an XNB whose reader list names Microsoft.Xna.Framework.Content.EffectReader) are inflated whole; any other .zxnb gives nothing
# without a whole-file scan. An effect's MGFX 5 or 8 goes to the split's own mgfx_effect; MGFX 10, which only this game ships so far, to ssr_mgfx10_main.py's mgfx10_shaders.
# A reader of shader_split.py: shader_readers.py has the contract and the order
import struct, zlib
from ssr_mgfx10_main import MGFX10, mgfx10_shaders

MAGICS = ()
JOB = None
XNB_MAX = 64 * 1024 * 1024
EFFECT_READER = b'.EffectReader'   # with its namespace's dot: a sound's Microsoft.Xna.Framework.Content.SoundEffectReader is no effect


def takes(ss, path, rel, head, args):
    return rel.endswith('.zxnb')


def effect_shaders(ss, d, label):
    """Every MGFX effect in an inflated XNB effect, of whichever version"""
    out = []
    for m in ss.re.finditer(ss.MGFX, d):
        p = m.start()
        out += (mgfx10_shaders(ss, d, p, label) if d[p:p + 6] == MGFX10 else ss.mgfx_effect(d, p, label)) or []
    return out


def inflate_effect(ss, path, label):
    """The XNB an effect .zxnb holds, inflated; None for a .zxnb that is not an effect (its first 512 inflated bytes name no EFFECT_READER)"""
    with open(path, 'rb') as f: d = f.read()
    decoder = zlib.decompressobj(-zlib.MAX_WBITS)
    try:
        prefix = decoder.decompress(d, 512)
        if not prefix.startswith(b'XNBS') or EFFECT_READER not in prefix: return None
        size, = struct.unpack_from('<I', prefix, 6)
        if not len(prefix) <= size <= XNB_MAX: ss.red(f'{label}: invalid XNB size {size}')
        x = prefix + decoder.decompress(decoder.unconsumed_tail, size - len(prefix) + 1)
    except (zlib.error, struct.error) as e:
        ss.red(f'{label}: invalid deflated XNB: {e}')
    if not decoder.eof or len(x) != size: ss.red(f'{label}: incomplete XNB effect')
    return x


def scan(ss, path, rel, head, args, found, trees):
    label = '/' + rel
    d = inflate_effect(ss, path, label)
    if d is None: return rel, {}, set(), {}
    found += effect_shaders(ss, d, label)
    if not found: ss.red(f'{label}: an XNB effect without a supported MGFX effect of NVN shaders')
    return rel, ss.uniq_keys(found), ss.var_pairs(found), trees
