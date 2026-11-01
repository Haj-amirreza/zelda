# Source-bound Persian texture expansion

This helper does not build a ROM or modify any historical checkpoint. The caller
must first create a separate build tree containing the reviewed native v0.8
engine, original extracted UI assets, and the existing34 title_static textures.
The compiler never selects title_static, so those34 installed labels remain
byte-identical.

Generate in a fresh private directory:

```sh
.venv/bin/python -m ootfa.ui_textures_v2 \
  --catalog translations/fa/ui-labels.json \
  --source private/builds/restored-20261030/zelda-oot-reference \
  --font assets/fonts/Vazirmatn-Regular.ttf \
  --output private/ui-v08-NEW
```

Inspect manifest reports, refusal reasons and generated PNGs. Every target
records its source XML/C hash, asset_file, symbol, format, dimensions, byte offset,
converter include path, pristine PNG hash, generated PNG/raw hashes and an actual
stock-converter roundtrip. Logical Persian is shaped once by RAQM. Font-size
attempts are recorded; no rendered image is squeezed or rescaled. Actual Navi
uses explicit8px/zero-padding in its fixed32×8 canvas. IA4 carries antialias
coverage in its three intensity bits and uses one alpha bit. I4 carries coverage
in intensity. It must not receive white intensity and an alpha-only glyph.

`game_over.title` is shaped on one192×32 canvas and split horizontally into
three64×32 assets. Its separate scrolling mask stays unchanged. Save's page
heading preserves alpha and stone artwork using a hash-pinned clean donor,
proved to differ from the English source only in the SAVE ink bounding box.
The other four page headings require a background-preserving compositor.
`game_over.page_heading` is blank stone, a catalog semantic placeholder; adding
text there would create an unintended second heading. The current-position I4
label refuses at the declared minimum font size, with all attempts recorded.

Load the adapter from its source with importlib, then:

```python
plan = adapter.installation_plan(texture_directory, explicit_manifest_sha256,
                                 independent_build_tree)
adapter.install(plan, independent_build_tree)
```

Or use `install.py --directory DIR --manifest-sha256 HASH --target TREE` to plan;
add `--apply` to install the validated plan. The helper checks every destination
before copying PNGs and removing only their stale stock-converter includes. Use
the ordinary pinned upstream make rules to regenerate/compile them.

For ROM readback, obtain decompressed bytes for each affected asset_file from
the actual new and prior ROMs. Pass these mappings to
`verify_segments(actual_by_asset, previous_by_asset, plan)`. It verifies every
selected byte and every unselected byte within each affected DMA. The caller
must separately verify the retained2057 message streams, existing34 labels,
unrelated DMA files, exact link relocations, CRC, packaging and emulator states.
Generation and byte equality do not establish in-game readability or device
compatibility.

Tests:

```sh
.venv/bin/python -m unittest tests.test_ui_textures_v2 -v
```
