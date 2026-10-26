# Portable Persian drawing core and limited native proof

This is original C99 code for the native N64 text renderer, with no Nintendo
code or game data. Host tests verify the portable core. The separate
[`oot_adapter/`](oot_adapter/README.md) has now linked it into an actual US1.0
N64 ROM for a limited opening proof (7 messages, 19 pages). Compilation and
title boot have passed; actual Persian dialogue validation is tracked in
`../docs/PROGRESS_FA.md`. This is not a full game translation or general adapter.

An authoring compiler must shape Persian, apply Unicode bidi, wrap lines,
compute glyph bearings/advances, right-align each line, and emit `OotfaGlyph`
records. `x` and `y` are the final texture's top-left pixel positions.
The atlas contains 16×16 I4 textures, exactly 128 bytes per glyph. Font texture
indices are independent of stock OoT's limited single-byte character slots.

Each record retains its **logical** reading-sequence cluster number in
`reveal_order`, even if the array itself is in **visual** left-to-right order.
Passing `visible_clusters = 1` can therefore reveal the rightmost Persian
letter first. Numeric and Latin runs can retain their own visual placement
without reversing every byte in a game message. Multiple records can share
a cluster number. This core does not implement Unicode shaping or bidi at
runtime, or promise that the current Python authoring tools support combining
marks.

`ootfa_draw` validates every record before drawing anything, checks atlas
boundaries and layout limits, then invokes a platform callback for visible
glyphs. It performs no allocation or file access. Callers own all memory and
must keep it immutable during the call. Its 4096-glyph/cluster limits are
generic bounds, not evidence that an N64 textbox has that capacity.

Run the host checks from the repository root:

```sh
mkdir -p build
cc -std=c99 -Wall -Wextra -Werror -pedantic \
  native/ootfa_renderer.c native/test_renderer.c -o build/test_renderer
./build/test_renderer
```

Required work before a playable N64 patch:

1. Build the correct original N64 revision of `zeldaret/oot` using the user's
   matching ROM assets. The upstream default target is a GameCube debug ROM.
2. Write and test the actual `z_message.c` adapter. Preserve textbox state,
   page breaks, choices, item/button icons, colors, speed, sounds and branches;
   keep unmodified messages on the stock path. Bind the callback to a proper
   RDP I4 draw and font DMA/cache implementation, rather than the host test.
3. Allocate and map the expanded atlas/layout data in ROM, DMA/segment tables
   and runtime memory. Verify memory and texture cache budgets and graphics
   display-list capacity. A callback does not establish these budgets.
4. Implement dynamic player-name/time/number insertions as typed tokens with
   cluster-aware relayout and bidi handling. The static layouts here do not
   support those tokens, choices, clipping or changing font styles.
5. Produce and verify a ROM with the correct CIC-6105 header CRCs and patched
   addresses for its exact revision, then generate a distribution patch.
6. Test real messages, reveal order, save/file-select screens, choices,
   cutscenes and dynamic inserts on actual N64 emulator cores. Host tests and
   a static font preview cannot establish that the game boots or is translated.

The adapter subdirectory contains the pinned, version-checked source hook.
The remaining items above are full-release gates, not claims established by
the small compiled opening proof.
