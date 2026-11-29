# openh264 v2.4.1 (decoder only)

Cisco's open-source H.264 encoder/decoder.
https://github.com/cisco/openh264 — BSD-2 licence.

**Vendored subset:** decoder only.  Encoder (`codec/encoder/`),
video-processing (`codec/processing/`), test tools, and non-arm64 platform asm
are not included.  What is here:

```
codec/api/wels/        public API headers (ISVCDecoder, SBufferInfo, …)
codec/common/inc/      shared internal headers
codec/common/src/      shared C++ sources
codec/common/arm64/    arm64 NEON asm for the shared hot paths
codec/decoder/core/    H.264 bitstream parsing and reconstruction
codec/decoder/plus/    C wrapper (WelsCreateDecoder / WelsDestroyDecoder)
```

Used by `linux/host/movie_avc_linux.c` to implement the `mavc_*` H.264 decode
interface (`dm/host/hle_movie_avc.h`) on arm64 Linux, where there is no
platform codec service (VideoToolbox on Apple, AMediaCodec on Android).
