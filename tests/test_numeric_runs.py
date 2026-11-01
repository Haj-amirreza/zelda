import itertools
import unittest

from ootfa.numeric_runs import insertion_spec, occupied_reserve


class NumericRunTests(unittest.TestCase):
    def test_family_slots_and_operand_validation(self):
        for name, slots in (('TOKENS', 3), ('TIME', 5), ('POINTS', 4), ('FISH_INFO', 2),
                            ('RACE_TIME', 6), ('MARATHON_TIME', 6)):
            self.assertEqual(insertion_spec({'type': 'insert', 'name': name}).slots, slots)
        for arg in ('00', '01', '02', '03', '04', '06'):
            expected = 6 if arg in ('03', '04', '06') else 4
            self.assertEqual(insertion_spec({'type': 'insert', 'name': 'HIGHSCORE', 'args_hex': arg}).slots, expected)
        for arg in ('05', '07', '', '0000', None):
            with self.assertRaises(ValueError):
                insertion_spec({'type': 'insert', 'name': 'HIGHSCORE', 'args_hex': arg})

    def test_reserve_dominates_independent_every_three_digit_pixel_envelope(self):
        # Different advance and positive ink overhang deliberately exercise the
        # distinction which caused the historical saved-name overlap bug.
        metrics = [{'character': chr(code), 'advance': 4 + code % 6,
                    'ink_bbox': [code % 2, 2, 6 + code % 8, 14]}
                   for code in range(32, 127)]
        by_char = {r['character']: r for r in metrics}
        spec = insertion_spec({'type': 'insert', 'name': 'TOKENS'})
        for scale in (75, 100):
            reserve = occupied_reserve(spec, metrics, scale)
            for value in range(1000):
                pen = right = 0
                for char in str(value):
                    row = by_char[char]
                    # Inspect scaled occupied pixel columns, not reserve's
                    # pattern-level maxima or the stock-width sum alone.
                    for x in range(row['ink_bbox'][0], row['ink_bbox'][2]):
                        right = max(right, pen + ((x + 1) * scale + 99) // 100)
                    pen += row['advance'] * scale // 100
                self.assertGreaterEqual(reserve, max(right, pen), (scale, value))

    def test_clock_and_timer_punctuation_is_included_in_reserve(self):
        metrics = [{'character': chr(code), 'advance': 6,
                    'ink_bbox': [0, 1, 7 if code not in (34, 58) else 15, 14]}
                   for code in range(32, 127)]
        clock = insertion_spec({'type': 'insert', 'name': 'TIME'})
        timer = insertion_spec({'type': 'insert', 'name': 'RACE_TIME'})
        self.assertEqual(occupied_reserve(clock, metrics, 100), 31)
        self.assertEqual(occupied_reserve(timer, metrics, 100), 45)


if __name__ == '__main__':
    unittest.main()
