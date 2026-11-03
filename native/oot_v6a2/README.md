# Native v6a2: bounded lazy saved-name textures

This separate candidate fixes the measured heap exhaustion in the preserved
first v0.8 ROM. Read docs/HANDOFF_V08_BOOT_BLOCKER_20261103_FA.md. Do not deliver
bf425db2… or modify its native/oot_v6 / persian_name_v1 recipe.

The main game no longer keeps the24KB name atlas resident. The original
uncompressed nes_font_static DMA21 prefix is17792bytes (139cells), followed by
the exact24064-byte name atlas at0x4580; total41856 with no padding. Name glyphs
use1..8 cells from the existing stock texture cache with pre-DMA bounds. The
file-select overlay shares one atlas definition. Backend/asset proof is in
persian_name_v2 and extras.py; source integration and actual4MB heap/boot tests
remain required. All game structures and original name bytes stay compatible.

Wire/translation/font-gamma/2112-ID fit is unchanged. Keep all first-attempt
artifacts, run host checks, freeze source, generate/build/readback in a fresh a2
tree, then inspect actual names/save/time/music/UI and heap before packaging.
