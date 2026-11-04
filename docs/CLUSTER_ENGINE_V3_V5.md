# Opt-in combining-cluster host engine

`shaping_v3`, `font_profile_v3`, and `stream_v5` are independent opt-in modules.
Frozen v2/v4 modules, old atlas outputs and ROMs are unchanged.

The authoring spelling is retained, including separate U+0654 in `بیشهٔ` and
kasra/fathatan. The existing Persian yeh/kaf alias mapping is retained; Unicode
NFC composition is deliberately absent in v3. One Arabic base plus up to two
distinct marks U+064B..U+0655 is one cluster. Unsupported/orphan/duplicate marks,
marks after a joiner, whitespace, Latin base or icon, and game/bidi controls in
text fail closed. A cluster cannot cross a text/control boundary. Joining
ignores marks, ZWNJ prevents joining, ZWJ requests joining, and bidi permutes
whole clusters. Lam-alef remains two reveal items.

`compile_font_for_stream(font_path, output, logical_lines, max_pixel_size=14,
coverage_gamma=0.8)` retains the existing API. Generate only under private build
directories. Unmarked entries keep the old BASIC cells, advances, bearings and
indices for the same ordinary glyph bank. Composite entries append after it.
Marked bases include all contextual forms so source-preserving word wrapping
cannot require an absent joining context.

Composite ink is rasterized as an attached cluster with Pillow RAQM/HarfBuzz,
`direction='rtl'`, `language='fa'`, and liga/rlig/calt/clig disabled. Mark/mkmk
positioning remains enabled. Isolated presentation aliases in this pinned font
have different GPOS anchors from the logical bases despite matching outlines;
`raster_source(key)` maps isolated marked aliases back to their logical base.
Connected forms retain their selected presentation form. Every cell uses the
pinned font at its real size, quantizes to I4, then strengthens coverage. There
is no detached mark drawing or geometric scaling. A guard canvas rejects any
ink outside the actual 16x16 cell before the final crop.

The glyph metadata's signed `texture_shift_y` defaults to zero. A composite's
raster baseline is `font.baseline + texture_shift_y`. Positioning aligns its
wire y with `row_baseline - texture_shift_y`; ordinary glyphs, NAME and numeric
anchors use the row baseline. The v5 compiler preserves the six-byte v4 wire,
16-bit glyph indices and all raw/decoded/cache/anchor bounds. Each composite is
one GLYPH and one reveal step, with no stock-character cache allocation.

An existing native same-y row test is insufficient for vertical bearings. The
new native runtime must use the immutable signed per-glyph row-offset table:
`row = encoded_y + texture_shift_y[glyph_index]`. Anchor row is encoded y; stock
icon row subtracts the compact profile's icon offset. Combined atlases must
include the signed vertical bearing in their deduplication key. Do not install
v5 marked streams in the frozen native v6 runtime.

The host `resolve_anchor_positions` uses that same recovered row when passed
`font_metadata`, including records decoded from wire. Also pass
`compact_icon_offset` when the profile uses a nonzero stock-icon offset.
Generated `line_y` is only source-line metadata and is not a wire field.

Validation:

```bash
.venv/bin/python -m unittest discover -s tests -p test_cluster_engine.py -v
.venv/bin/python -m unittest discover -s tests -p test_cluster_contract_independent.py -v
```

These are host contracts, not proof of ROM, native gameplay, Android/Windows,
font readability or complete dialogue fit. Full corpus fit and versioned native
checks are separate gates.

11px is an explicit optional compact profile in stream_v5, retaining14px row spacing
and the same12px stock icons/names. Native custom atlas cells remain unscaled.
Unsupported canonical-composition clusters are rejected explicitly; see shaper
and independent six-case tests. Never erase marks to fit or silently normalize.
The full-bank2112text fit used11px with a single shared324cell atlas, avoiding
a second resident font. Both NAME/numeric row bearing+2 and 11px ink bounds have
additional host/native tests.
