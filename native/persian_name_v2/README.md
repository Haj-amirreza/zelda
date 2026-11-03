# Name v2: existing character cache with lazy ROM font DMA

V1 and its failed v0.8 ROM remain immutable. This version removes the24,064-byte
dialogue pixel atlas from resident main code. Shaping, logical saved-name IDs,
F0 detection, contextual ی/ک, legacy byte preservation and112/84px geometry are
unchanged. No extra24KB scratch allocation is introduced.

The pinned stock `nes_font_static` bank actually contains139×128=17,792 bytes
(ASCII0x20..0xAA), not144cells. The v2 generator appends the exact188×128=24,064
v1 name pixels immediately at offset **0x4580**, with no padding. New bank size
is41,856 bytes. All17,792 original bytes are preserved. The original and final
DMA21 bank must be uncompressed; final-ROM verification rejects compression,
wrong size, prefix, atlas offset or any changed pixel.

Main `message.inc` includes only3,296bytes of lookup metadata. During tagged
NAME decoding, each emitted logical-reveal slot loads exactly128bytes through
`DMA_REQUEST_SYNC` from the NES font segment plus0x4580 plus glyph-map×128 into
the existing `Font.charTexBuf`. Every emitted slot, including a space/invalid
name blank, consumes one cache cell. A valid name uses1..8cells; ZWNJ has no
visible glyph. Cache bounds/alignment and decoded limits are checked before
any DMA. A malformed tagged name emits one safe blank rather than stock-indexing
F0. Legacy names keep the original stock conversion/font path.

API composed after `ootfa_v6_runtime.inc` (same OotfaV6 ABI):

```c
OotfaName_DecodeMessage(play, decodedPos, wide, &charTexIdx); /*1..8cells,0legacy,-1failure*/
OotfaName_DrawMessage(play, pos, charTexIdx, &gfx); /*2means consume1cachecell;0stock*/
```

The generated ENG/JP draw hooks increment cache position once for each result2,
including blank cells. Decode increments the caller's cache index after each
DMA. The ordinary stock NAME8-cell cache guard is therefore required. Selected
runs retain atomic shrink/geometry; inactive ENG/JP names retain inline cursor
behavior. The compact scale is still explicit75% of the full16px cell, so actual
ink ending at16 fits12px without clipping. Normal scale is100%.

FileSelect has one shared `gOotfaNameFileTextures` definition in
`z_file_choose.c`; `z_file_nameset.c` references it with `extern`. Each TU may
retain small metadata. Main code defines no copy of these pixels. Keyboard,
preview, cursor edits, save confirmation and all shared file-slot displays use
the same behavior as v1.

Integration APIs (generated retail source stays private):

```python
generate.generate(fresh_private_atlas_dir)
prepare.install(pristine_tree, fresh_private_hooks_dir, atlas_dir)
message_adapter.edit_source(v6_source, pristine_source)
message_adapter.install_includes(fresh_code_ootfa_name_dir, atlas_dir)
font_bank.install(pristine_tree, independent_v6a2_tree, atlas_dir, fresh_font_source_dir)
font_bank.verify_rom(final_rom_bytes, atlas_dir)
```

The font helper appends a private generated include to the exact pinned
`extracted/ntsc-1.0/assets/textures/nes_font_static/nes_font_static.c`. It leaves
XML/spec and original glyph arrays unchanged. Existing object files for this
source must be rebuilt. Root owns building, main cache guard, unrelated DMA and
final RAM/emulator acceptance. The source pins are USA NTSC1.0 only; true PAL50Hz
preservation is a later distinct port, not implied by this backend.

Host checks:

```sh
.venv/bin/python -m unittest discover -s native/persian_name_v2 -p 'test_*.py' -v
```

Tests include ASan/UBSan per-glyph DMA against the exact atlas bytes, cache end
and misalignment refusal, blank consumption, ENG/JP slots, compact bounds,
codec guards and C/Python shape/cursor parity. Actual IDO compilation of both
FileChoose TUs, composed message source and appended font source passed. The
compiled font `.data` equals all41,856 expected bytes; object inspection finds
one full pixel atlas in linked FileChoose and zero in main code. These are
source/object observations. OOM resolution, boot, keyboard, dialogue/save/load
and actual Android/Windows behavior remain pending the rebuilt ROM tests.
