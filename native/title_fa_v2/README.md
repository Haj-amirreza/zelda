# Fontless Persian title v2

The accepted v1 title already draws its three Persian I8 banners directly. Its
57,736-byte local `Font` remains allocated and loaded despite having no renderer
consumer. This adapter removes that local member and the two constructor lines
that reference it. The actor profile continues to use `sizeof(EnMag)`.

Retail US `EnMag` shrinks from `0xE318` (58,136) to `0x190` (400). The base `Actor`
at offset zero, its 316-byte layout and the existing four-byte gap are preserved. Every
remaining title field has a checked new offset. Global `Font`, `MessageContext`
and `PlayState` definitions are unchanged. The unused standalone character draw
function stays intact; removing it is unnecessary for the heap saving.

The source/header/font/profile declarations are checksum-pinned. A source-wide
consumer audit checks `src`, `include`, and `data`: only the title .c/.h use its
type/fields; n64dd has a comment mentioning it. The ordered-font loader changes
only the supplied local buffers and issues synchronous DMA, so deleting this
unused load does not remove a title state transition.

All 15 PNG/binary/inc texture files and the runtime include must match accepted
`private/title-v08-ready-r2` byte for byte. Nothing in v1 or that directory is
rewritten. Generated source/header, layout probe, art and evidence stay private.

Original header comments describe the debug layout (`Actor` 0x14C and `EnMag`
0xE328). The compiler checks use the actual target's `DEBUG_FEATURES=0` and verify
the initialized `En_Mag_Profile` bytes; these retail sizes are 16 bytes smaller.

```bash
.venv/bin/python native/title_fa_v2/build.py generate \
  --source private/builds/restored-20261030/zelda-oot-reference \
  --output private/title-v08-fontless-v2-a1
```

The `install` and `verify` commands take the same arguments as v1 and also install
or verify the local actor header. Final-ROM helpers preserve the v1 object and
runtime-texture interfaces. `verify_profile_payload(payload, offset)` additionally
checks the actual big-endian profile instance size at an offset resolved from the
final ELF. Compiler/layout evidence is separate from actual emulator/heap proof;
the root build owns final ROM verification and measured boot validation.
