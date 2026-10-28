"""Independent pixel oracles for stock NAME and custom texture bounds."""
import importlib.util
from pathlib import Path
import unittest

HERE = Path(__file__).resolve().parent
SPEC = importlib.util.spec_from_file_location('ootfa_reconstructed_name_metrics', HERE/'name_metrics.py')
metrics = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(metrics)
ROOT = HERE.parents[1]


class NameMetricTests(unittest.TestCase):
    def test_i4_bounds_uses_both_nibbles_and_complete_ink(self):
        cell = bytearray(128)
        # Deliberately draw known occupied pixels, independently of the scanner.
        cell[(2*16+0)//2] = 0x80
        cell[(13*16+2)//2] = 0x10
        self.assertEqual(metrics.i4_bounds(bytes(cell)), [0,2,3,14])
        cell = bytearray(128)
        cell[(15*16+15)//2] = 0x01
        self.assertEqual(metrics.i4_bounds(bytes(cell)), [15,15,16,16])
        self.assertEqual(metrics.i4_bounds(bytes(128)), [0,0,0,0])
        with self.assertRaises(ValueError):
            metrics.i4_bounds(bytes(127))

    def test_trailing_f_t_ink_is_not_advance_and_spaces_remain_explicit(self):
        rows = [{'character':'f','advance':6,'ink_bbox':[0,0,8,13]},
                {'character':'T','advance':9,'ink_bbox':[0,1,10,13]},
                {'character':'W','advance':15,'ink_bbox':[1,1,14,13]},
                {'character':' ','advance':6,'ink_bbox':[0,0,0,0]}]
        self.assertEqual(metrics.name_extent('f',rows)['occupied_width'],8)
        self.assertEqual(metrics.name_extent('T',rows)['occupied_width'],10)
        self.assertEqual(metrics.name_extent('Wf',rows)['ink_bbox'],[1,0,23,13])
        self.assertEqual(metrics.name_extent('WT',rows)['occupied_width'],25)
        self.assertEqual(metrics.name_extent('f ',rows)['occupied_width'],12)
        self.assertEqual(metrics.name_extent('WWWWWWWW',rows)['occupied_width'],120)
        for invalid in ('','f'*9,'نام','f?'):
            with self.assertRaises(ValueError):
                metrics.name_extent(invalid,rows)

    def test_actual_pinned_rom_and_advance_table_match_pixel_extent_proof(self):
        rom=ROOT/'private/base-us-10.z64'
        source=ROOT/'private/v3-incomplete-before-ink-fix/oot-v3/src/code/z_message.c'
        if not rom.exists() or not source.exists():
            self.skipTest('Original private USA ROM/source unavailable')
        measured=metrics.derive_name_metrics(rom.read_bytes(),source.read_text())
        by_char={row['character']:row for row in measured['metrics']}
        self.assertEqual(by_char['f']['advance'],6)
        self.assertEqual(by_char['f']['ink_bbox'],[0,0,8,13])
        self.assertEqual(by_char['T']['ink_bbox'],[0,1,10,13])
        allowed=[by_char[c] for c in metrics.NAME_CHARACTERS]
        self.assertEqual(max(row['advance'] for row in allowed),15)
        self.assertLessEqual(7*max(row['advance'] for row in allowed)+max(row['ink_bbox'][2] for row in allowed),120)
        with self.assertRaisesRegex(ValueError,'original'):
            metrics.derive_name_metrics(bytes(64),source.read_text())


if __name__ == '__main__':
    unittest.main()
