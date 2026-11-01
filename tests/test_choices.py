"""Measured compact options preserve stock branch and page control bytes."""
from copy import deepcopy
import json
from pathlib import Path
import tempfile
import unittest

from ootfa.stream import StreamError, compile_font_for_stream
from ootfa.stream_v3 import compile_stream, decode_stream

ROOT = Path(__file__).resolve().parents[1]


def control(name, **kwargs):
    return {'type': 'control', 'name': name, **kwargs}


def source_choice(count=2, *, header_rows=None):
    header_rows = 4 - count if header_rows is None else header_rows
    tokens, texts = [], []
    for row in range(header_rows + count):
        if row:
            tokens.append(control('NEWLINE'))
        if row == header_rows:
            tokens.append(control('TWO_CHOICE' if count == 2 else 'THREE_CHOICE'))
            tokens.append(control('COLOR', args_hex='42'))
        tokens.append({'type': 'text', 'text': 'source'})
        texts.append('سلام' if row < header_rows else ('بله', 'نه', 'بعد')[row - header_rows])
    tokens += [control('COLOR', args_hex='40'), control('END')]
    return tokens, texts


def stock_controls(records):
    return [r for r in records if r['type'] not in {'glyph', 'anchor', 'stock_icon', 'padding'}]


class ChoiceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temporary = tempfile.TemporaryDirectory()
        cls.font = compile_font_for_stream(ROOT / 'assets/fonts/Vazirmatn-Regular.ttf',
            Path(cls.temporary.name) / 'font', ['سلام بله نه بعد ا'], max_pixel_size=12)
        cls.options = dict(compact_layout=True, line_height=14, max_lines=4,
                           raw_limit=8192, allow_choices=True)

    @classmethod
    def tearDownClass(cls):
        cls.temporary.cleanup()

    def test_choices_remain_refused_by_default_and_require_compact(self):
        source, texts = source_choice()
        with self.assertRaisesRegex(StreamError, 'Runtime/layout support required'):
            compile_stream(source, texts, self.font, compact_layout=True,
                           line_height=14, max_lines=4)
        with self.assertRaisesRegex(StreamError, 'measured compact profile'):
            compile_stream(source, texts, self.font, allow_choices=True)
        for bad in (0, 1, None, 'yes'):
            with self.subTest(bad=bad), self.assertRaisesRegex(StreamError, 'must be boolean'):
                compile_stream(source, texts, self.font, allow_choices=bad)

    def test_two_and_three_options_keep_branches_and_reserve_cursor_column(self):
        for count in (2, 3):
            source, texts = source_choice(count)
            saved = deepcopy(source)
            result = compile_stream(source, texts, self.font, **self.options)
            page = result.report['pages'][0]
            choice = page['choice']
            with self.subTest(count=count):
                self.assertEqual(stock_controls(decode_stream(result.data)),
                                 [t for t in source if t['type'] != 'text'])
                self.assertEqual(source, saved)
                self.assertEqual(len(result.report['pages']), 1)
                self.assertEqual(choice['count'], count)
                self.assertEqual(choice['source_row_first'], 4 - count)
                self.assertEqual(choice['cursor_x'], 228)
                self.assertEqual(len(choice['cursor_y']), count)
                self.assertTrue(all(y + 12 + 4 <= 64 for y in choice['cursor_y']))
                for before, following in zip(choice['cursor_y'], choice['cursor_y'][1:]):
                    self.assertGreater(following, before + 12)
                self.assertEqual([line['right_limit'] for line in page['lines']],
                                 [240] * (4 - count) + [220] * count)
                glyphs = {g['index']: g for g in self.font['glyphs']}
                for record in result.records:
                    if record['type'] == 'glyph' and record['y'] in choice['cursor_y']:
                        box = glyphs[record['glyph_index']]['ink_bbox']
                        if box:
                            self.assertLessEqual(record['x'] + box[2], 220)
                self.assertEqual(page['generated_newlines'], 0)

    def test_cursor_full_height_is_reserved_for_tiny_option_ink(self):
        # FullI4 arrow geometry is independent of these intentionally tiny
        # glyphs; cursor rows must still be13px apart including the gap.
        font = {'pixel_size': 12, 'glyph_count': 1, 'glyphs': [{
            'character': 'A', 'index': 0, 'advance': 3,
            'texture_shift_x': 0, 'ink_bbox': [0, 5, 3, 6]}]}
        source, texts = source_choice(3)
        result = compile_stream(source, ['A'] * len(texts), font, **self.options)
        ys = result.report['pages'][0]['choice']['cursor_y']
        self.assertTrue(all(b - a >= 13 for a, b in zip(ys, ys[1:])))
        self.assertLessEqual(ys[-1] + 12, 60)

    def test_wrong_option_count_and_empty_options_are_refused(self):
        source, texts = source_choice()
        for malformed in (source[:-2] + [control('NEWLINE'),
                            {'type': 'text', 'text': 'source'}, *source[-2:]],
                          [t for i, t in enumerate(source) if i != 7]):
            # First fixture adds a row; second joins the two source options.
            updated = ['سلام'] * sum(t['type'] == 'text' for t in malformed)
            with self.assertRaises(StreamError):
                compile_stream(malformed, updated, self.font, **self.options)
        for blank in ('', ' ', '\u200c'):
            updated = [*texts[:-1], blank]
            with self.subTest(blank=blank), self.assertRaisesRegex(StreamError, 'nonempty'):
                compile_stream(source, updated, self.font, **self.options)

    def test_multiple_or_late_choice_marker_is_refused(self):
        source, texts = source_choice()
        duplicate = deepcopy(source)
        marker = next(i for i, t in enumerate(duplicate) if t.get('name') == 'TWO_CHOICE')
        duplicate.insert(marker, control('THREE_CHOICE'))
        with self.assertRaisesRegex(StreamError, 'only one choice marker'):
            compile_stream(duplicate, texts, self.font, **self.options)
        # Construct a simple visible prefix before the marker, preserving the
        # exact source/draft text-segment count.
        late = deepcopy(source)
        late.insert(marker, {'type': 'text', 'text': 'prefix'})
        late_texts = [*texts[:2], 'سلام', *texts[2:]]
        with self.assertRaisesRegex(StreamError, 'precede the first option'):
            compile_stream(late, late_texts, self.font, **self.options)

    def test_no_option_or_header_wrapping_changes_source_lines(self):
        source, texts = source_choice()
        for row in (0, 2):
            updated = texts[:]
            updated[row] = 'سلام ' * 30
            with self.subTest(row=row), self.assertRaises(StreamError):
                compile_stream(source, updated, self.font, auto_wrap=True, **self.options)

    def test_leading_item_art_keeps_its_exclusion_region(self):
        source, texts = source_choice()
        source.insert(0, control('ITEM_ICON', args_hex='01'))
        result = compile_stream(source, texts, self.font, **self.options)
        page = result.report['pages'][0]
        self.assertEqual(page['reserved_left'], 52)
        self.assertTrue(all(line['left_limit'] == 52 for line in page['lines']))
        self.assertEqual(stock_controls(decode_stream(result.data)),
                         [t for t in source if t['type'] != 'text'])

    def test_choice_after_normal_and_delayed_page_breaks_preserves_offsets(self):
        for boundary in (control('BOX_BREAK'), control('BOX_BREAK_DELAYED', args_hex='03')):
            source, texts = source_choice()
            source = [{'type': 'text', 'text': 'intro'}, boundary, *source]
            result = compile_stream(source, ['سلام', *texts], self.font, **self.options)
            self.assertNotIn('choice', result.report['pages'][0])
            self.assertEqual(result.report['pages'][1]['choice']['count'], 2)
            self.assertEqual(stock_controls(decode_stream(result.data)),
                             [t for t in source if t['type'] != 'text'])
            self.assertEqual(len(result.report['pages']), 2)

    def test_real_deku_shop_and_three_choices_keep_control_skeletons(self):
        path = ROOT / 'private/messages-catalog.json'
        font_path = ROOT / 'private/ootfa-v4-sample-20261101-generated/font-compact/font.json'
        if not path.exists() or not font_path.exists():
            self.skipTest('Private pinned catalog/reference font unavailable')
        catalog = {e['id']: e for e in json.loads(path.read_text())['entries']}
        drafts = {}
        for path in (ROOT / 'translations/fa').glob('*.json'):
            value = json.loads(path.read_text())
            if value.get('format') == 'ootfa-translation-segments-v1':
                drafts.update({e['id']: e for e in value['entries']})
        font = json.loads(font_path.read_text())
        # The house0x1035 draft currently needs a shorter translation; its
        # exact refusal is tracked in private/reviews/v07-choice-fit.json.
        for identifier, count in [('0x006B', 2), ('0x1016', 2), ('0x1038', 3)]:
            with self.subTest(identifier=identifier):
                source = catalog[identifier]['source_tokens']
                result = compile_stream(source, drafts[identifier]['texts'], font,
                                        message_id=identifier, **self.options)
                choices = [p['choice'] for p in result.report['pages'] if 'choice' in p]
                self.assertEqual([c['count'] for c in choices], [count])
                self.assertEqual(stock_controls(decode_stream(result.data)),
                                 [t for t in source if t['type'] not in {'text', 'padding'}])

    def test_opt_in_icon_baseline_clears_four_mixed_rows(self):
        font = {'pixel_size': 12, 'glyph_count': 1, 'glyphs': [{
            'character': 'A', 'index': 0, 'advance': 8,
            'texture_shift_x': 0, 'ink_bbox': [0, 2, 8, 15]}]}
        source = []
        for row in range(4):
            if row:
                source.append(control('NEWLINE'))
            source += [{'type': 'text', 'text': 'A'}, {'type': 'icon', 'name': 'A'}]
        source.append(control('END'))
        with self.assertRaisesRegex(StreamError, '60px'):
            compile_stream(source, ['A'] * 4, font, **self.options)
        result = compile_stream(source, ['A'] * 4, font,
                                compact_icon_offset=2, **self.options)
        glyphs = [r for r in result.records if r['type'] == 'glyph']
        icons = [r for r in result.records if r['type'] == 'stock_icon']
        self.assertEqual([r['y'] for r in glyphs], [0, 14, 28, 42])
        self.assertEqual([r['y'] for r in icons], [2, 16, 30, 44])
        for glyph, icon in zip(glyphs, icons):
            self.assertEqual(icon['y'] - glyph['y'], 2)
            self.assertLessEqual(glyph['y'] + 15, 60)
            self.assertLessEqual(icon['y'] + 12, 60)
            self.assertTrue(glyph['x'] + 8 <= icon['x'] or icon['x'] + 16 <= glyph['x'])
        self.assertEqual(len(result.report['pages']), 1)
        self.assertEqual([r for r in decode_stream(result.data) if r['type'] == 'control'],
                         [t for t in source if t['type'] == 'control'])
        for bad in (True, -1, 3, 1.5):
            with self.subTest(bad=bad), self.assertRaises(StreamError):
                compile_stream(source, ['A'] * 4, font,
                               compact_icon_offset=bad, **self.options)
        with self.assertRaisesRegex(StreamError, 'requires the compact profile'):
            compile_stream([{'type': 'text', 'text': 'A'}, control('END')], ['A'], font,
                           compact_icon_offset=2)

    def test_opt_in_dense_height_fits_four_full_ink_rows_within64px(self):
        font = {'pixel_size': 12, 'glyph_count': 1, 'glyphs': [{
            'character': 'A', 'index': 0, 'advance': 8,
            'texture_shift_x': 0, 'ink_bbox': [0, 0, 8, 15]}]}
        source, texts = source_choice(2)
        with self.assertRaisesRegex(StreamError, '60px'):
            compile_stream(source, ['A'] * len(texts), font, **self.options)
        result = compile_stream(source, ['A'] * len(texts), font,
                                compact_height=63, **self.options)
        page = result.report['pages'][0]
        self.assertEqual([line['y'] for line in page['lines']], [0, 16, 32, 48])
        self.assertEqual(page['lines'][-1]['ink_bottom'], 63)
        # Dense native profile adds exactly1px top inset, preserving64px total.
        self.assertEqual(page['lines'][-1]['ink_bottom'] + 1, 64)
        self.assertTrue(all(y + 12 <= 63 for y in page['choice']['cursor_y']))
        self.assertEqual(stock_controls(decode_stream(result.data)),
                         [t for t in source if t['type'] != 'text'])
        self.assertEqual(len(result.report['pages']), 1)
        self.assertEqual(result.report['compact_height'], 63)
        for bad in (True, 59, 64, 63.0):
            with self.subTest(bad=bad), self.assertRaises(StreamError):
                compile_stream(source, ['A'] * len(texts), font,
                               compact_height=bad, **self.options)
        with self.assertRaisesRegex(StreamError, 'requires the compact profile'):
            compile_stream([{'type': 'text', 'text': 'A'}, control('END')], ['A'], font,
                           compact_height=63)


if __name__ == '__main__':
    unittest.main()
