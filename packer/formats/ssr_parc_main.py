# RGG Studio's SLLZ streams linked into main (Yakuza Kiwami): the engine's own GSVS / GSPS / GSFX shader files.
# A reader of main's data for shader_split.py: shader_readers.py has the contract (MAIN)
import re
import ssr_parc

TAG = '#PARC@'


def sllz_streams(ss, d, label):
    """The SLLZ streams linked into a module, found by their headers (ssr_parc.sllz_head; Yakuza Kiwami's main: 60 streams, 59 of them the engine's own GSVS / GSPS / GSFX
    shader files) → (their GLSLC outputs, the (start, end) of each stream that decoded). A stream that does not decode is named and left out; the module's other shaders are kept"""
    out, spans = [], []
    for m in re.finditer(b'SLLZ', d):
        a = m.start()
        if not (head := ssr_parc.sllz_head(d, a)) or a + head[1] > len(d): continue
        where = f'{label}@{a:#x}'
        try: x = ssr_parc.sllz(ss, d[a:a + head[1]], where)
        except SystemExit as e: print(e, flush=True); continue
        out += ss.glslc_shaders(x, where, need=False); spans.append((a, a + head[1]))
    return out, spans


def scan_main(ss, img, label):
    if b'SLLZ' not in img: return []
    return sllz_streams(ss, img, label)[0]


def claimed_spans(ss, img):
    if b'SLLZ' not in img: return []
    return sllz_streams(ss, img, 'main')[1]
