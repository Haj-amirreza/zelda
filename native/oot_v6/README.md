# Native v6 integration work

This is a separate, unfinished successor to immutable v0.7/nativev5. No v0.8
ROM or BPS has been built. `build.py` final-fit/ID pins are deliberately closed.

The new stream_v4 compiler opts into source-bound numeric insertions and the
16 audited OCARINA header messages. Live values still come from retail handlers;
the new runtime bounds raw/decoded/cache use before DMA, positions complete LTR
number groups in RTL text, and confines OCARINA headers to16px above the staff.
The normal/compact/dense ABI and8192-byte raw storage are retained. Full-corpus
fit, exact stock-handler tests and actual gameplay acceptance remain required.

The opt-in shaping_v2/font_profile_v2 profile uses real12ppem with gamma0.8
coverage strengthening, preserving colored support/advance/bearing geometry.
Unlike v0.7, glyph inventory/pixels are intentionally versioned; all streams and
native tables need fresh readback. The source control skeleton and all old
selected message IDs still must be preserved. Never reapply the44 v0.7 drafts.

UI assets, title adapter and Persian filename codec are isolated modules;
assembly and dialogue NAME integration are unfinished. Read the newest
`docs/UPGRADE_V08_FA.md` and task registry before running a new stage. Do not use
an old tree or bypass the pending pins to make a premature build.
