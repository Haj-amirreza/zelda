# v7 cluster-bearing runtime (work in progress)

This new runtime preserves the frozen v6a2 wire/struct/cache ABI and retains its
internal V6 symbols for adapter compatibility. Only the new file is changed.
Generated data must provide `static const s8 sOotfaV7GlyphRowShift[OOTFA_V6_GLYPH_COUNT]`.
For custom GLYPH, logical row is encoded Y plus this bounded signed bearing;
physical Y remains unchanged for drawing and ink bounds. NAME/numeric reserve
shrinking uses logical row identity. No proximity heuristics or resident buffers.

Host atlas deduplication must include both pixels and vertical bearing. A fresh
generator/build/readback and 4MB gameplay evidence are required before packaging.
Generation/build now use the separately pinned full11px fit; see fit-pins.json.
The current independent tree prefix oot-v6a2-cluster-v7- preserves compatibility
with the frozen lazy-name font-bank guard. New extras admit only this prefix.
The clone rebuilds libn64texconv portably to avoid cross-host -march=native SIGILL.
