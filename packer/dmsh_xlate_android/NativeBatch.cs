// Zero-temp-file, zero-JSON, multi-threaded in-memory batch translator for libdmsh_xlate (dmsh_xlate_batch_mem).
// Implements the exact same Ryujinx IGpuAccessor queries, retry passes (image/texture type refinement and FP64 lowering),
// geometry passthrough reader generation, and VertexCounterLowering as ../dmsh_xlate/Program.cs, producing bit-for-bit
// identical SPIR-V and reflection metadata without disk I/O or System.Text.Json allocations.
// NativeAOT-clean: zero reflection, zero dynamic code generation (IL2026/IL3050/IL3002 clean).
using Ryujinx.Common.Memory;
using Ryujinx.Graphics.Shader;
using Ryujinx.Graphics.Shader.Translation;
using System;
using System.Buffers.Binary;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Runtime.InteropServices;
using System.Text;
using System.Threading.Tasks;

static class NativeBatch
{
    internal const int AbiVersion = 1;

    // Request / response magic (8 bytes each)
    static ReadOnlySpan<byte> ReqMagic => "DMXL1\0\0\0"u8;
    static ReadOnlySpan<byte> RespMagic => "DMXR1\0\0\0"u8;

    static readonly string[] StageNames = { "vs", "hs", "ds", "gs", "ps", "cs", "ts", "ms" };

    // Request flag bits
    const uint FlagArchSm86 = 1u << 0;
    const uint FlagDebug = 1u << 1;
    const uint FlagReduced = 1u << 2;
    const uint FlagEarlyFragTests = 1u << 3;
    const uint FlagGsPassthrough = 1u << 4;
    const uint FlagHasSsboAlign = 1u << 5;
    const uint FlagHasGeomTopo = 1u << 6;
    const uint FlagSoftFloat64 = 1u << 7;

    // NVN c[2] handle table layout (exact match to Program.cs)
    const int TexBase = 0x20, ImgBase = 0x120, ImgSlots = 8, SepTexBase = 0x168, SepTexSlot0 = 128, SampBase = 0x568;
    const int C2HandleWords = (SampBase + 8 * 128) / 8;

    sealed class BinaryJob
    {
        public string Key;
        public byte Stage;
        public uint Flags;
        public int SubgroupSize;
        public int SsboAlign;
        public int Shared;
        public int SharedMax;
        public int GatherBias;
        public int StageBank;
        public int GeometryTopology;
        public int MeshTopology;
        public int GlDepthSpec;
        public int LocalX, LocalY, LocalZ;
        public byte[] Code;
        public byte[] C1;
        public Dictionary<int, SamplerType> Tex;
        public Dictionary<int, (SamplerType Type, bool HasType, TextureFormat Format, bool HasFormat)> Img;
        public Array32<AttributeType> Attr;
        public Array8<AttributeType> Fout;
        public int[] Nvn2Cs;
        public int[] Mesh;
        public int[] StageMemory;
    }

    sealed class BatchJobResult
    {
        public bool Ok;
        public string Error;
        public byte[] Spv;
        public byte[] ReaderSpv;
        public int GeometryStride;
        public bool UsesFragCoord;
        public int FragOutMap;
        public ShaderProgram InfoProgram;
        public List<string> Notes;
        public (int Slice, int Workgroup)? SharedSpill;
        public SortedSet<int> Fetch1D;
        public bool HasMesh;
        public int MeshMaxVertices;
        public int MeshMaxPrimitives;
        public int[] MeshVertexLocs;
        public int[] MeshPrimitiveLocs;
    }

    static SamplerType DecodeSamplerType(byte code) => code switch
    {
        1 => SamplerType.Texture1D,
        2 => SamplerType.Texture1D | SamplerType.Array,
        3 => SamplerType.TextureBuffer,
        4 => SamplerType.Texture2D | SamplerType.Array,
        5 => SamplerType.Texture2D | SamplerType.Multisample,
        6 => SamplerType.Texture2D | SamplerType.Multisample | SamplerType.Array,
        7 => SamplerType.Texture3D,
        8 => SamplerType.TextureCube,
        9 => SamplerType.TextureCube | SamplerType.Array,
        _ => SamplerType.Texture2D,
    };

    static AttributeType DecodeAttrType(byte code) => code switch
    {
        1 => AttributeType.Sint,
        2 => AttributeType.Uint,
        _ => AttributeType.Float,
    };

    sealed class BinaryAccessor : IGpuAccessor
    {
        readonly BinaryJob _job;
        readonly bool _softFloat64;
        readonly Dictionary<int, SamplerType> _imageTypes;
        readonly Dictionary<int, SamplerType> _textureTypes;
        readonly HashSet<int> _guessedHandles = new();
        int _binding;

        public readonly List<string> Notes = new();
        public readonly SortedSet<int> Fetch1D = new();
        public bool ImageQueryGuessed;
        public (int Slice, int Workgroup)? SharedSpill;

        public BinaryAccessor(BinaryJob job, bool softFloat64, Dictionary<int, SamplerType> imageTypes = null, Dictionary<int, SamplerType> textureTypes = null)
        {
            _job = job;
            _softFloat64 = softFloat64;
            _imageTypes = imageTypes;
            _textureTypes = textureTypes;
            _binding = (job.Flags & FlagHasGeomTopo) != 0 ? 40 : 1;
        }

        public static Dictionary<int, SamplerType> ImageTypesOf(ShaderProgram p)
        {
            var types = new Dictionary<int, SamplerType>();
            foreach (var im in p.Info.Images)
                if (im.CbufSlot == 2 || im.CbufSlot < 0)
                    types[im.HandleIndex] = im.Type & (SamplerType.Mask | SamplerType.Array);
            return types;
        }

        public Dictionary<int, SamplerType> TextureTypesOf(ShaderProgram p)
        {
            if (_guessedHandles.Count == 0) return null;
            var types = new Dictionary<int, SamplerType>();
            var mixed = new HashSet<int>();
            foreach (var t in p.Info.Textures)
            {
                if (t.ArrayLength != 1) continue;
                SamplerType ty = t.Type & (SamplerType.Mask | SamplerType.Array | SamplerType.Multisample);
                int slot = Slot(t.HandleIndex, t.CbufSlot, false);
                if (slot < 0 || (ty == SamplerType.Texture2D && _guessedHandles.Contains(t.HandleIndex))) continue;
                if (types.TryGetValue(slot, out SamplerType seen) && seen != ty) mixed.Add(slot);
                else types[slot] = ty;
            }
            var guessed = new HashSet<int>();
            foreach (int h in _guessedHandles) guessed.Add(Slot(h, -1, false));
            Dictionary<int, SamplerType> filtered = null;
            foreach (var kv in types)
            {
                if (!mixed.Contains(kv.Key) && guessed.Contains(kv.Key) && kv.Value != SamplerType.Texture2D)
                {
                    filtered ??= new Dictionary<int, SamplerType>();
                    filtered[kv.Key] = kv.Value;
                }
            }
            return filtered;
        }

        public int QueryConstantBuffer1Size() => _job.C1.Length;
        public int[] QueryAmpereComputeC0Layout() => _job.Nvn2Cs;
        public int[] QueryMeshShaderLayout() => _job.Mesh;
        public int QueryMeshShaderTopology() => _job.MeshTopology;
        public int QueryMeshShaderGlDepthSpecId() => _job.GlDepthSpec;
        public int QueryAmpereStageBank() => _job.StageBank;
        public int[] QueryAmpereStageMemory() => _job.StageMemory;
        public bool QueryHostStorageHandles() => (_job.Flags & FlagHasSsboAlign) == 0;

        public uint ConstantBuffer1Read(int offset)
        {
            if (offset >= 0 && offset + 4 <= _job.C1.Length)
                return BinaryPrimitives.ReadUInt32LittleEndian(_job.C1.AsSpan(offset, 4));
            Notes.Add($"c1 read out of bounds +{offset:X} (c1 length {_job.C1.Length})");
            return 0;
        }

        public void Log(string message) => Notes.Add("translator: " + message);
        public SetBindingPair CreateConstantBufferBinding(int index) => new(0, _binding++);
        public SetBindingPair CreateImageBinding(int count, bool isBuffer) { int b = _binding; _binding += count; return new(0, b); }
        public SetBindingPair CreateStorageBufferBinding(int index) => new(0, _binding++);
        public SetBindingPair CreateTextureBinding(int count, bool isBuffer) { int b = _binding; _binding += count; return new(0, b); }

        public ReadOnlySpan<ulong> GetCode(ulong address, int minimumSize) =>
            address >= (ulong)_job.Code.Length ? default : MemoryMarshal.Cast<byte, ulong>(new ReadOnlySpan<byte>(_job.Code)[(int)address..]);

        public int QuerySamplerArrayLengthFromPool() => 1 << 12;
        public int QueryTextureArrayLengthFromBuffer(int slot) => slot == 2 ? C2HandleWords : 32;
        public int QueryTextureArrayLengthFromPool() => 1 << 20;

        static int Slot(int handle, int cbufSlot, bool image)
        {
            if (cbufSlot >= 0 && (cbufSlot & 0xffff) != 2) return -1;
            (int w0, int w1, TextureHandleType ty) = TextureHandle.UnpackOffsets(handle);
            int count = (ty == TextureHandleType.CombinedSampler || ty == TextureHandleType.SeparateConstantSamplerHandle) ? 1 : 2;
            for (int idx = 0; idx < count; idx++)
            {
                int w = idx == 0 ? w0 : w1;
                int b = w * 4;
                if ((b & 7) != 0) continue;
                if (image && b >= ImgBase && b < ImgBase + 8 * ImgSlots) return (b - ImgBase) / 8;
                if (!image && b >= TexBase && b < SepTexBase) return (b - TexBase) / 8;
                if (!image && b >= SepTexBase && b < SampBase) return SepTexSlot0 + (b - SepTexBase) / 8;
            }
            return -1;
        }

        public SamplerType QuerySamplerType(int handle, int cbufSlot = -1)
        {
            int slot = Slot(handle, cbufSlot, false), islot = Slot(handle, cbufSlot, true);
            if (slot >= 0 && _job.Tex != null && _job.Tex.TryGetValue(slot, out SamplerType foundTex)) return foundTex;
            if (islot >= 0 && _job.Img != null && _job.Img.TryGetValue(islot, out var foundImg) && foundImg.HasType) return foundImg.Type;
            if (islot >= 0 && cbufSlot < 0)
            {
                if (_imageTypes != null && _imageTypes.TryGetValue(handle, out SamplerType it))
                {
                    Notes.Add($"texture handle {handle:X} is image slot {islot}: type {it} from the shader's image instructions");
                    return it;
                }
                ImageQueryGuessed = true;
            }
            if (slot >= 0 && islot < 0)
            {
                if (_textureTypes != null && _textureTypes.TryGetValue(slot, out SamplerType tt))
                {
                    Notes.Add($"texture handle {handle:X} is texture slot {slot}: type {tt} from the shader's other instructions");
                    return tt;
                }
                _guessedHandles.Add(handle);
            }
            Notes.Add($"texture handle {handle:X} (constant buffer {cbufSlot}, slot {slot}) has no type in the answer table, using 2D");
            return SamplerType.Texture2D;
        }

        public void RecordTexelFetch1D(int handle) { int slot = Slot(handle, -1, false); if (slot >= 0) Fetch1D.Add(slot); }

        public TextureFormat QueryTextureFormat(int handle, int cbufSlot = -1)
        {
            int slot = Slot(handle, cbufSlot, true);
            if (slot >= 0 && _job.Img != null && _job.Img.TryGetValue(slot, out var info) && info.HasFormat) return info.Format;
            Notes.Add($"image handle {handle:X} slot {slot} has no format in the answer table, using R8G8B8A8Unorm");
            return TextureFormat.R8G8B8A8Unorm;
        }

        public int QueryComputeLocalSizeX() => _job.LocalX;
        public int QueryComputeLocalSizeY() => _job.LocalY;
        public int QueryComputeLocalSizeZ() => _job.LocalZ;
        public int QueryComputeSharedMemorySize() => _job.Shared;
        public bool QueryGeometryInputFixed() => (_job.Flags & FlagHasGeomTopo) != 0;
        public bool QueryHostSupportsGeometryShaderPassthrough() => (_job.Flags & FlagHasGeomTopo) == 0 && (_job.Flags & FlagGsPassthrough) != 0;
        public int QueryHostComputeSharedMemoryMax() => _job.SharedMax;
        public void RecordSharedSpill(int sliceBytes, int workgroupBytes) => SharedSpill = (sliceBytes, workgroupBytes);
        public int QueryHostSubgroupSize() => _job.SubgroupSize;
        public int QueryHostGatherBiasPrecision() => _job.GatherBias;
        public bool QueryHasUnalignedStorageBuffer() => (_job.Flags & FlagHasSsboAlign) != 0;
        public bool QueryHasConstantBufferDrawParameters() => (_job.Flags & FlagHasSsboAlign) != 0;
        public int QueryHostStorageBufferOffsetAlignment() => (_job.Flags & FlagHasSsboAlign) != 0 ? _job.SsboAlign : 16;

        public GpuGraphicsState QueryGraphicsState()
        {
            bool earlyZ = (_job.Flags & FlagEarlyFragTests) != 0;
            InputTopology topo = (_job.Flags & FlagHasGeomTopo) != 0 ? (InputTopology)_job.GeometryTopology : InputTopology.Triangles;
            return new GpuGraphicsState(earlyZ, topo, false, TessPatchType.Triangles, TessSpacing.EqualSpacing,
                false, false, false, false, false, 1f, AlphaTestOp.Always, 0f, _job.Attr, false, _job.Fout, false,
                false, true, false);
        }

        public bool QueryHostSupportsTextureShadowLod() => true;
        public bool QueryHostSupportsDepthClipControl() => false;
        public bool QueryHostReducedPrecision() => (_job.Flags & FlagReduced) != 0;
        public bool QueryHostSupportsShaderFloat64() => !_softFloat64;
    }

    static bool UsesFloat64(byte[] spirv)
    {
        for (int i = 20; i + 12 <= spirv.Length;)
        {
            uint word = BitConverter.ToUInt32(spirv, i);
            if ((word & 0xffff) == 22 && (word >> 16) == 3 && BitConverter.ToUInt32(spirv, i + 8) == 64) return true;
            i += Math.Max(1, (int)(word >> 16)) * 4;
        }
        return false;
    }

    static void ComputeMeshOutputs(int[] layout, BatchJobResult res)
    {
        int prim = Array.IndexOf(layout, -1, 3);
        int pad = Array.IndexOf(layout, -2, 3);
        int planeEnd = prim >= 0 ? prim : pad >= 0 ? pad : layout.Length;
        int primEnd = pad >= 0 ? pad : layout.Length;
        var vset = new SortedSet<int>();
        for (int i = 3; i < planeEnd; i++) { int c = layout[i]; if (c >= 4 && c < 132) vset.Add((c - 4) >> 2); }
        if (pad >= 0) for (int i = pad + 1; i < layout.Length; i++) vset.Add(layout[i]);
        var pset = new SortedSet<int>();
        if (prim >= 0) for (int i = prim + 1; i < primEnd; i++) { int c = layout[i]; if (c >= 4) pset.Add((c - 4) >> 2); }
        res.HasMesh = true;
        res.MeshMaxVertices = layout[0];
        res.MeshMaxPrimitives = layout[1];
        res.MeshVertexLocs = vset.ToArray();
        res.MeshPrimitiveLocs = pset.ToArray();
    }

    static BatchJobResult TranslateOne(BinaryJob job)
    {
        var outRes = new BatchJobResult();
        try
        {
            string stageName = job.Stage < StageNames.Length ? StageNames[job.Stage] : "vs";
            bool hasSsboAlign = (job.Flags & FlagHasSsboAlign) != 0;
            bool debug = (job.Flags & FlagDebug) != 0;
            bool sm86 = (job.Flags & FlagArchSm86) != 0;
            bool geometry = (job.Flags & FlagHasGeomTopo) != 0;
            bool softFloat64 = (job.Flags & FlagSoftFloat64) != 0;

            var stageFlags = job.Stage switch
            {
                5 => TranslationFlags.Compute,
                6 => TranslationFlags.Compute | TranslationFlags.TaskShader,
                7 => TranslationFlags.Compute | TranslationFlags.MeshShader,
                _ => TranslationFlags.None,
            };
            var flags = TranslationFlags.MetalImageAtomics
                | (!hasSsboAlign ? TranslationFlags.MetalUniformBounds | TranslationFlags.MetalBufferImageBias | TranslationFlags.MetalStorageBounds : 0)
                | (debug ? TranslationFlags.DebugMode : 0)
                | stageFlags
                | (sm86 ? TranslationFlags.Ampere : 0);

            var opts = new TranslationOptions(TargetLanguage.Spirv, TargetApi.Vulkan, flags);
            var acc = new BinaryAccessor(job, softFloat64);
            var ctx = Translator.CreateContext(0, acc, opts);
            ShaderProgram p = ctx.Translate(geometry);

            Dictionary<int, SamplerType> imageTypes = null, textureTypes = null;
            if (acc.ImageQueryGuessed && (imageTypes = BinaryAccessor.ImageTypesOf(p)).Count == 0) imageTypes = null;
            textureTypes = acc.TextureTypesOf(p);
            if (textureTypes != null && textureTypes.Count == 0) textureTypes = null;

            if (imageTypes != null || textureTypes != null)
            {
                acc = new BinaryAccessor(job, softFloat64, imageTypes, textureTypes);
                ctx = Translator.CreateContext(0, acc, opts);
                p = ctx.Translate(geometry);
            }
            if (UsesFloat64(p.BinaryCode))
            {
                softFloat64 = true;
                acc = new BinaryAccessor(job, true, imageTypes, textureTypes);
                ctx = Translator.CreateContext(0, acc, opts);
                p = ctx.Translate(geometry);
                acc.Notes.Add("FP64 lowered to FP32 (DoubleToFloat)");
            }
            if (geometry)
            {
                var reader = Translator.CreateContext(0, new BinaryAccessor(job, softFloat64, imageTypes, textureTypes), opts);
                outRes.ReaderSpv = reader.GenerateVertexPassthroughForCompute().BinaryCode;
            }
            outRes.Spv = VertexCounterLowering.Apply(job.Code, stageName, acc.QueryHostSubgroupSize(), p.BinaryCode, acc.Notes);
            outRes.GeometryStride = geometry ? ctx.GetResourceReservations().OutputSizePerInvocation : 0;
            outRes.UsesFragCoord = p.Info.UsesFragCoord;
            outRes.FragOutMap = p.Info.FragmentOutputMap;
            outRes.InfoProgram = p;
            outRes.Notes = acc.Notes;
            outRes.SharedSpill = acc.SharedSpill;
            outRes.Fetch1D = acc.Fetch1D;
            if (job.Stage == 7 && job.Mesh != null) ComputeMeshOutputs(job.Mesh, outRes);
            outRes.Ok = true;
        }
        catch (Exception e)
        {
            outRes.Ok = false;
            string msg = e.Message ?? "";
            int nl = msg.IndexOf('\n');
            if (nl >= 0) msg = msg[..nl];
            outRes.Error = $"{e.GetType().Name}: {msg}";
        }
        return outRes;
    }

    ref struct BinReader
    {
        readonly ReadOnlySpan<byte> _s;
        int _p;
        public BinReader(ReadOnlySpan<byte> s) { _s = s; _p = 0; }
        void Need(int n) { if (n < 0 || _p + n > _s.Length) throw new InvalidDataException("truncated DMXL request"); }
        public byte ReadU8() { Need(1); return _s[_p++]; }
        public ushort ReadU16() { Need(2); ushort v = BinaryPrimitives.ReadUInt16LittleEndian(_s.Slice(_p, 2)); _p += 2; return v; }
        public uint ReadU32() { Need(4); uint v = BinaryPrimitives.ReadUInt32LittleEndian(_s.Slice(_p, 4)); _p += 4; return v; }
        public int ReadI32() { Need(4); int v = BinaryPrimitives.ReadInt32LittleEndian(_s.Slice(_p, 4)); _p += 4; return v; }
        public byte[] ReadBytes(int n) { Need(n); byte[] b = n == 0 ? Array.Empty<byte>() : _s.Slice(_p, n).ToArray(); _p += n; return b; }
        public string ReadStr16() { int n = ReadU16(); Need(n); string s = n == 0 ? "" : Encoding.UTF8.GetString(_s.Slice(_p, n)); _p += n; return s; }
        public int[] ReadI32Array16()
        {
            int n = ReadU16();
            if (n == 0) return null;
            Need(n * 4);
            var a = new int[n];
            for (int i = 0; i < n; i++) a[i] = ReadI32();
            return a;
        }
    }

    static BinaryJob[] ParseRequest(ReadOnlySpan<byte> req)
    {
        if (req.Length < 12 || !req[..8].SequenceEqual(ReqMagic))
            throw new InvalidDataException("bad DMXL magic");
        var r = new BinReader(req[8..]);
        int count = (int)r.ReadU32();
        var jobs = new BinaryJob[count];
        for (int i = 0; i < count; i++)
        {
            var j = new BinaryJob
            {
                Key = r.ReadStr16(),
                Stage = r.ReadU8(),
                Flags = r.ReadU32(),
                SubgroupSize = r.ReadI32(),
                SsboAlign = r.ReadI32(),
                Shared = r.ReadI32(),
                SharedMax = r.ReadI32(),
                GatherBias = r.ReadI32(),
                StageBank = r.ReadI32(),
                GeometryTopology = r.ReadI32(),
                MeshTopology = r.ReadI32(),
                GlDepthSpec = r.ReadI32(),
                LocalX = r.ReadI32(),
                LocalY = r.ReadI32(),
                LocalZ = r.ReadI32(),
            };
            j.Code = r.ReadBytes((int)r.ReadU32());
            j.C1 = r.ReadBytes((int)r.ReadU32());

            int ntex = r.ReadU16();
            if (ntex > 0)
            {
                j.Tex = new Dictionary<int, SamplerType>(ntex);
                for (int k = 0; k < ntex; k++)
                {
                    int slot = r.ReadI32();
                    byte tc = r.ReadU8();
                    j.Tex[slot] = DecodeSamplerType(tc);
                }
            }

            int nimg = r.ReadU16();
            if (nimg > 0)
            {
                j.Img = new Dictionary<int, (SamplerType, bool, TextureFormat, bool)>(nimg);
                for (int k = 0; k < nimg; k++)
                {
                    int slot = r.ReadI32();
                    byte tc = r.ReadU8();
                    string fmtStr = r.ReadStr16();
                    bool hasType = tc != 0xff;
                    bool hasFmt = !string.IsNullOrEmpty(fmtStr);
                    TextureFormat tf = hasFmt && Enum.TryParse(fmtStr, true, out TextureFormat parsed) ? parsed : TextureFormat.R8G8B8A8Unorm;
                    j.Img[slot] = (hasType ? DecodeSamplerType(tc) : SamplerType.Texture2D, hasType, tf, hasFmt);
                }
            }

            int nattr = r.ReadU8();
            for (int k = 0; k < nattr; k++)
            {
                byte loc = r.ReadU8(), at = r.ReadU8();
                if (loc < 32) j.Attr[loc] = DecodeAttrType(at);
            }

            int nfout = r.ReadU8();
            for (int k = 0; k < nfout; k++)
            {
                byte tgt = r.ReadU8(), at = r.ReadU8();
                if (tgt < 8) j.Fout[tgt] = DecodeAttrType(at);
            }

            j.Nvn2Cs = r.ReadI32Array16();
            j.Mesh = r.ReadI32Array16();
            j.StageMemory = r.ReadI32Array16();
            jobs[i] = j;
        }
        return jobs;
    }

    static void WriteStr16(BinaryWriter w, string s)
    {
        if (string.IsNullOrEmpty(s)) { w.Write((ushort)0); return; }
        byte[] b = Encoding.UTF8.GetBytes(s);
        int len = Math.Min(b.Length, ushort.MaxValue);
        w.Write((ushort)len);
        w.Write(b, 0, len);
    }

    static void WriteTexList(BinaryWriter w, IReadOnlyList<TextureDescriptor> list)
    {
        w.Write((ushort)list.Count);
        for (int i = 0; i < list.Count; i++)
        {
            var t = list[i];
            w.Write((int)t.Binding);
            w.Write((int)t.Type);
            w.Write((int)t.CbufSlot);
            w.Write((int)t.HandleIndex);
            w.Write((int)t.ArrayLength);
            w.Write((int)t.Flags);
            w.Write((int)t.BufferBias);
            w.Write((byte)(t.Separate ? 1 : 0));
            WriteStr16(w, t.Format.ToString());
        }
    }

    static byte[] SerializeResponse(BatchJobResult[] results, out int badCount)
    {
        int ok = 0, bad = 0;
        int est = 64 + results.Length * 256;
        for (int i = 0; i < results.Length; i++)
        {
            if (results[i].Ok) { ok++; est += results[i].Spv.Length + (results[i].ReaderSpv?.Length ?? 0); }
            else bad++;
        }
        badCount = bad;
        using var ms = new MemoryStream(est);
        using var w = new BinaryWriter(ms, Encoding.UTF8, leaveOpen: true);
        w.Write(RespMagic);
        w.Write((uint)results.Length);
        w.Write((uint)ok);
        w.Write((uint)bad);
        for (int i = 0; i < results.Length; i++)
        {
            var r = results[i];
            if (!r.Ok)
            {
                w.Write((byte)1);
                WriteStr16(w, r.Error);
                continue;
            }
            w.Write((byte)0);
            w.Write((uint)r.Spv.Length);
            w.Write(r.Spv);
            int rlen = r.ReaderSpv?.Length ?? 0;
            w.Write((uint)rlen);
            if (rlen > 0) w.Write(r.ReaderSpv);
            w.Write((int)r.GeometryStride);
            w.Write((byte)(r.UsesFragCoord ? 1 : 0));
            w.Write((int)r.FragOutMap);

            var info = r.InfoProgram.Info;
            w.Write((ushort)info.CBuffers.Count);
            for (int k = 0; k < info.CBuffers.Count; k++)
            {
                var b = info.CBuffers[k];
                w.Write((int)b.Binding); w.Write((int)b.Slot); w.Write((int)b.FixedSize);
            }
            w.Write((ushort)info.SBuffers.Count);
            for (int k = 0; k < info.SBuffers.Count; k++)
            {
                var b = info.SBuffers[k];
                w.Write((int)b.Binding); w.Write((int)b.Slot); w.Write((int)b.SbCbSlot); w.Write((int)b.SbCbOffset); w.Write((int)b.Flags);
            }
            WriteTexList(w, info.Textures);
            WriteTexList(w, info.Images);

            w.Write((ushort)r.Notes.Count);
            for (int k = 0; k < r.Notes.Count; k++) WriteStr16(w, r.Notes[k]);

            if (r.SharedSpill is (int slice, int wg))
            {
                w.Write((byte)1); w.Write(slice); w.Write(wg);
            }
            else w.Write((byte)0);

            w.Write((ushort)r.Fetch1D.Count);
            foreach (int h in r.Fetch1D) w.Write(h);

            if (r.HasMesh)
            {
                w.Write((byte)1);
                w.Write(r.MeshMaxVertices); w.Write(r.MeshMaxPrimitives);
                w.Write((ushort)r.MeshVertexLocs.Length);
                for (int k = 0; k < r.MeshVertexLocs.Length; k++) w.Write(r.MeshVertexLocs[k]);
                w.Write((ushort)r.MeshPrimitiveLocs.Length);
                for (int k = 0; k < r.MeshPrimitiveLocs.Length; k++) w.Write(r.MeshPrimitiveLocs[k]);
            }
            else w.Write((byte)0);
        }
        w.Flush();
        return ms.ToArray();
    }

    internal static unsafe int Execute(byte* reqPtr, int reqLen, int threads, byte** outBuf, int* outLen)
    {
        if (outBuf != null) *outBuf = null;
        if (outLen != null) *outLen = 0;
        if (reqPtr == null || reqLen < 12 || outBuf == null || outLen == null) return 2;
        try
        {
            var jobs = ParseRequest(new ReadOnlySpan<byte>(reqPtr, reqLen));
            var results = new BatchJobResult[jobs.Length];
            if (threads > 1 && jobs.Length > 1)
            {
                Parallel.For(0, jobs.Length, new ParallelOptions { MaxDegreeOfParallelism = Math.Min(threads, jobs.Length) }, i =>
                {
                    results[i] = TranslateOne(jobs[i]);
                });
            }
            else
            {
                for (int i = 0; i < jobs.Length; i++) results[i] = TranslateOne(jobs[i]);
            }
            byte[] resp = SerializeResponse(results, out int bad);
            byte* native = (byte*)NativeMemory.Alloc((nuint)Math.Max(1, resp.Length));
            if (resp.Length > 0) resp.AsSpan().CopyTo(new Span<byte>(native, resp.Length));
            *outBuf = native;
            *outLen = resp.Length;
            return bad == 0 ? 0 : 1;
        }
        catch
        {
            return 70;
        }
    }

    internal static unsafe void FreeBuffer(byte* buf)
    {
        if (buf != null) NativeMemory.Free(buf);
    }
}
