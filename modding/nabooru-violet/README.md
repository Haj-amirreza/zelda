# Nabooru Violet — Zelda OoT N64 texture mod (prototype)

Reproducible, texture-only recolor for Nabooru (object_nb) in Ocarina of Time, NTSC-US 1.0.

**Target art direction:** crimson ponytail, violet clothing, ivory sleeves, golden trim and burgundy shoes. Mesh/skeleton/animations remain unchanged.

**Status:** 11 textures recolored; generated BPS passes local BPS/Yaz0 round trips. **Not yet tested inside an emulator.** Facial mask, hair shape and clothing silhouette are not yet implemented.

## Copyright and safety

Only original scripts and documentation live in this repository. No ROM, original Zelda assets, textures, or model binaries are committed. Supply your own legally obtained NTSC-US 1.0 base ROM locally. Unofficial, not affiliated with Nintendo.

## Exact input

- ROM MD5: 5bd1fe107bf8106b2ab6650abecd54d6
- Source schema: https://github.com/zeldaret/oot/blob/main/assets/xml/objects/object_nb.xml
- DMADATA index: 659; compressed ROM region 0x1047600–0x1057590.
- Decoded Nabooru object size: 0x181E0 bytes.

## Running

Install Python 3.10+ and Pillow:

    python -m pip install -r modding/nabooru-violet/requirements.txt

Extract the Nabooru object and its textures from your own ROM first. You need an extracted folder containing manifest.json, model/object_nb.zobj and textures/*.png (these proprietary assets are NOT stored on GitHub). Then run:

    python modding/nabooru-violet/build.py --input /path/to/extracted --out /path/to/output --rom /path/to/ntsc-us-1.0.z64

Output files:

- output/textures/*.png — 11 replacement texture images, locally generated
- output/preview.png — texture contact sheet
- output/object_nb_modified.zobj — modified native N64 asset; not a Wavefront OBJ model
- output/nabooru_violet_ntsc10.bps — delta patch for exact input ROM only
- output/report.json — hashes and palette conversion errors

Apply the BPS patch to the exact ROM using a trusted local patching tool. Optional --keep-rom writes a modified ROM locally; do not upload that ROM.

## Technical controls

- CI8 images share TLUTs. Rebuilds three palette groups considering all dependent textures, not just the 11 changed textures.
- Preserves original object byte length and mesh/animation offsets.
- Refuses incorrect source ROM hashes, wrong object hash or unsafe oversized Yaz0 in-place repacking.
- Produces a BPS that includes source and target CRC32 checksums and its own patch checksum.
- Performs CIC-6105 header checksum. Tested against original US 1.0 header.
- BPS application and Yaz0 round-trip were tested on the user's ROM, not emulated gameplay.

## Tests

    python -m unittest discover -s modding/nabooru-violet/tests -v

## Roadmap

- [x] Extract Nabooru object, textures, UV/ST vertex data
- [x] Implement crimson/violet/ivory/gold recolor
- [x] Re-encode CI8 and RGBA16; create an in-place Yaz0+BPS patch
- [x] Validate static binary patch round trip
- [ ] Confirm character in emulator screenshots (Android and Windows)
- [ ] Add facial scarf/mask and new geometrical hair/garment shape
- [ ] Match all camera angles from reference art