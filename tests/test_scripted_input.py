import ctypes
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest
from unittest.mock import patch


ROOT = Path(__file__).resolve().parents[1]


@unittest.skipUnless(shutil.which("cc"), "C compiler required for input ABI test")
class InputPluginTests(unittest.TestCase):
    def test_input_poll_schedule_and_controller_abi(self):
        class Controller(ctypes.Structure):
            _fields_ = [(name, ctypes.c_int) for name in ("present", "raw_data", "plugin", "type")]

        class Info(ctypes.Structure):
            _fields_ = [("controllers", ctypes.POINTER(Controller))]

        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            library = root / "input.so"
            subprocess.run(["cc", "-std=c99", "-shared", "-fPIC", "-Wall", "-Wextra", "-Werror",
                            str(ROOT / "native/scripted_input.c"), "-o", str(library)], check=True)
            plugin = ctypes.CDLL(str(library))
            controls = (Controller * 4)()
            plugin.InitiateControllers.argtypes = [Info]
            plugin.InitiateControllers(Info(controls))
            self.assertEqual([c.present for c in controls], [1, 0, 0, 0])
            self.assertTrue(all(c.raw_data == 0 and c.plugin == 1 for c in controls))
            script = root / "events.txt"
            script.write_text("2 3 0080 20 -30\n4 4 0010 0 0\n")
            with patch.dict(os.environ, {"OOTFA_INPUT_SCRIPT": str(script)}):
                self.assertEqual(plugin.RomOpen(), 1)
            key = ctypes.c_uint32()
            observed = []
            for _ in range(5):
                plugin.GetKeys(0, ctypes.byref(key))
                observed.append(key.value)
            self.assertEqual(observed, [0, 0xE2140080, 0xE2140080, 0x10, 0])
            plugin.GetKeys(1, ctypes.byref(key))
            self.assertEqual(key.value, 0)
            # A render frame may poll the controller several times. Frame-clock
            # schedules keep the same value across those polls.
            with patch.dict(os.environ, {"OOTFA_INPUT_SCRIPT": str(script)}):
                self.assertEqual(plugin.RomOpen(), 1)
            plugin.OotfaSetTestFrame(2)
            for _ in range(10):
                plugin.GetKeys(0, ctypes.byref(key))
                self.assertEqual(key.value, 0xE2140080)
            plugin.OotfaSetTestFrame(4)
            plugin.GetKeys(0, ctypes.byref(key))
            self.assertEqual(key.value, 0x10)
            script.write_text("1 2 10000 0 0\n")  # Unsupported button bits.
            with patch.dict(os.environ, {"OOTFA_INPUT_SCRIPT": str(script)}):
                self.assertEqual(plugin.RomOpen(), 0)


if __name__ == "__main__":
    unittest.main()
