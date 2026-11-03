Read-only **PAL1.1/EU/English-slot0/50Hz** port foundation. This directory is
independent of the US runtime and name backends. No modified PAL ROM is built.

`pal_catalog.py` resolves banks and message-table addresses from the matched PAL
baseline linker map, checks DMA ranges against those symbols, decodes every
English message, and reconstructs the complete English bank byte for byte.
Raw table bytes retain reserved bytes and the FFFF sentinel. The shared codecs
are reused with an explicit PAL DMA offset; US table addresses/indices never
identify a PAL bank.

Persian drafts are bound only after validating their exact original-US source
hash, identical message ID, nontext controls/operands, fragment count and text-slot
positions. Original PAL tokens/padding remain authoritative. Refusals and all
English wording differences are kept for source/human review; no control is
silently dropped, moved or rewritten. Bound entries remain drafts.

```bash
.venv/bin/python native/oot_pal_v1/pal_catalog.py --output private/reviews/NEW-PAL-FOUNDATION
.venv/bin/python native/oot_pal_v1/source_proposal.py --evidence private/reviews/NEW-PAL-FOUNDATION
.venv/bin/python native/oot_pal_v1/region_audit.py --evidence private/reviews/NEW-PAL-FOUNDATION
.venv/bin/python -m unittest discover -s native/oot_pal_v1 -p 'test_*.py' -v
```

Current private results are in `private/reviews/pal11-port-foundation-20261103-final`:
2116 lossless English entries, 2091 structurally bound drafts and 23 refusals.
Twelve IDs have regional English wording changes; five of those are structurally
bound but explicitly marked as requiring source review. Internal FFFC/FFFD,
German/French banks and their parallel 4-byte pointer tables are preserved.

`profile-pal11-eu.json` is public factual metadata only. Original dialogue, raw
tables, stock pixels, generated metrics and bound catalogs remain private.
`ootfa_pal_v1_contract.h` is a host-tested language/selection gate proposal;
`source_proposal.py` checks the correct PAL English load branch and callback.
Neither constitutes an installed renderer/raw-buffer/name adapter. Read
`docs/PAL11_PORT_PLAN_FA.md` before a future region-fitted build.
