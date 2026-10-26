from contextlib import redirect_stderr, redirect_stdout
import io
import json
from pathlib import Path
import tempfile
import unittest

from ootfa.cli import main


ROOT = Path(__file__).resolve().parents[1]


class CliTests(unittest.TestCase):
    def test_invalid_layout_leaves_no_partial_artifacts(self):
        with tempfile.TemporaryDirectory() as temporary:
            parent = Path(temporary)
            for width in ("0", "1"):
                output = parent / ("font-" + width)
                with redirect_stderr(io.StringIO()):
                    result = main(["font", "--font", str(ROOT / "assets/fonts/Vazirmatn-Regular.ttf"),
                                   "--samples", str(ROOT / "examples/persian.json"),
                                   "--output", str(output), "--width", width])
                self.assertEqual(result, 2)
                self.assertFalse(output.exists())
            self.assertEqual(list(parent.iterdir()), [])

    def test_bps_roundtrip_never_overwrites_input(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            source, target = root / "source.bin", root / "target.bin"
            source.write_bytes(b"unchanged-source")
            target.write_bytes(b"different-target")
            patch, output = root / "test.bps", root / "output.bin"
            self.assertEqual(main(["bps-create", str(source), str(target), str(patch)]), 0)
            self.assertEqual(main(["bps-apply", str(source), str(patch), str(output)]), 0)
            self.assertEqual(output.read_bytes(), target.read_bytes())
            with redirect_stderr(io.StringIO()):
                self.assertEqual(main(["bps-apply", str(source), str(patch), str(source)]), 2)
            self.assertEqual(source.read_bytes(), b"unchanged-source")

    def test_inspect_unknown_rom_does_not_claim_support(self):
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary) / "test.z64"
            data = bytearray(64)
            data[:4] = bytes.fromhex("80371240")
            path.write_bytes(data)
            stream = io.StringIO()
            with redirect_stdout(stream):
                self.assertEqual(main(["inspect", str(path)]), 0)
            metadata = json.loads(stream.getvalue())
            self.assertFalse(metadata["supported_original"])
            self.assertFalse(metadata["matches_arabic_patch_base_pal_1_1"])


if __name__ == "__main__":
    unittest.main()
