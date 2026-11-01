# Persian start screen v1

This is an isolated adapter for the pinned US NTSC 1.0 `En_Mag` source. It does
not modify a historical ROM, the shared font, or native v5 code. Generated pixels,
arrays, source copies and previews belong under ignored `private/title-v08-*`.

The main logo replaces the English lettering with a Persian plaque, preserving
the clean outer sword/shield fragments from the original logo. The plaque covers
part of the shield artwork; this is a deliberate composition, not an untouched
original emblem. The nine flame masks are regenerated from the new text and the
retained outer art. The subtitle and both prompts use properly shaped, taller
I8 textures and new source geometry. Start remains the controller button name.

`build.py generate --source TREE --output private/title-v08-generated` generates
the private assets and manifest. `build.py install --source TREE --assets DIR
--manifest-sha256 HASH --target FRESH_BUILD_TREE` validates exact source hashes
and installs only into an independent tree. `build.py verify --source TREE
--assets DIR --manifest-sha256 HASH --target FRESH_BUILD_TREE` checks installed
source/assets and the stock converter output after compilation. The root build
owns ROM construction, CRC, final-ROM readback and actual emulator validation.

End-title and credit graphics are outside this adapter's coverage.
