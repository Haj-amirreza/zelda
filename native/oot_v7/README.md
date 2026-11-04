# v7 cluster-bearing runtime (work in progress)

This new runtime preserves the frozen v6a2 wire/struct/cache ABI and retains its
internal V6 symbols for adapter compatibility. Only the new file is changed.
Generated data must provide `static const s8 sOotfaV7GlyphRowShift[OOTFA_V6_GLYPH_COUNT]`.
For custom GLYPH, logical row is encoded Y plus this bounded signed bearing;
physical Y remains unchanged for drawing and ink bounds. NAME/numeric reserve
shrinking uses logical row identity. No proximity heuristics or resident buffers.

Host atlas deduplication must include both pixels and vertical bearing. A fresh
generator/build/readback and 4MB gameplay evidence are required before packaging.
At creation, generation/build support is still pending; see the current handoff.
