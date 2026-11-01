"""Versioned layout/raw profiles; defaults retain the observed v3 wire."""
import json
from pathlib import Path
import tempfile
import unittest

from ootfa.messages import encode_message
from ootfa.stream import StreamError, compile_font_for_stream
from ootfa.stream_v3 import compile_stream, decode_stream

ROOT = Path(__file__).resolve().parents[1]


def control(name):
    return {'type': 'control', 'name': name}


class ProfileTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.directory = tempfile.TemporaryDirectory()
        cls.font = compile_font_for_stream(ROOT / 'assets/fonts/Vazirmatn-Regular.ttf',
                                           Path(cls.directory.name) / 'font12', ['سلام امیر درخت میدو ا'],
                                           max_pixel_size=12)

    @classmethod
    def tearDownClass(cls):
        cls.directory.cleanup()

    def test_four_rows_fit_measured_ink_without_extra_pages(self):
        source, translated = [], []
        for row in range(4):
            if row:
                source.append(control('NEWLINE'))
            source.append({'type': 'text', 'text': 'source'})
            translated.append('سلام')
        source.append(control('END'))
        with self.assertRaises(StreamError):
            compile_stream(source, translated, self.font)
        result = compile_stream(source, translated, self.font, max_lines=4, line_height=14,
                                compact_layout=True, raw_limit=8192)
        self.assertEqual(len(result.report['pages']), 1)
        rows = result.report['pages'][0]['lines']
        self.assertEqual(len(rows), 4)
        self.assertLessEqual(rows[-1]['ink_bottom'] + 4, 64)
        for previous, following in zip(rows, rows[1:]):
            self.assertLess(previous['ink_bottom'], following['ink_top'])
        self.assertEqual([r for r in decode_stream(result.data) if r['type'] == 'control'],
                         [t for t in source if t['type'] == 'control'])

    def test_large_raw_profile_stays_bounded_and_keeps_page_count(self):
        source, translated = [], []
        for page in range(10):
            if page:
                source.append(control('BOX_BREAK'))
            for row in range(2):
                if row:
                    source.append(control('NEWLINE'))
                source.append({'type': 'text', 'text': 'source'})
                translated.append('ا' * 40)
        source.append(control('END'))
        with self.assertRaisesRegex(StreamError, 'raw bytes'):
            compile_stream(source, translated, self.font)
        result = compile_stream(source, translated, self.font, raw_limit=8192)
        self.assertGreater(len(result.data), 1280)
        self.assertLessEqual(len(result.data), 8192)
        self.assertEqual(len(result.report['pages']), 10)
        for bad in (True, 1279, 8193):
            with self.subTest(limit=bad), self.assertRaises(StreamError):
                compile_stream(source, translated, self.font, raw_limit=bad)

    def test_four_full_height_rows_cannot_be_silently_accepted(self):
        font = {'pixel_size': 12, 'glyph_count': 1, 'glyphs': [{
            'character': 'A', 'index': 0, 'advance': 8, 'texture_shift_x': 0,
            'ink_bbox': [0, 0, 8, 16]}]}
        source = []
        for row in range(4):
            if row:
                source.append(control('NEWLINE'))
            source.append({'type': 'text', 'text': 'A'})
        source.append(control('END'))
        with self.assertRaisesRegex(StreamError, '60px'):
            compile_stream(source, ['A'] * 4, font, compact_layout=True,
                           max_lines=4, line_height=14, raw_limit=8192)

    def test_real_reported_missing_messages_keep_controls_and_pages(self):
        catalog_path = ROOT / 'private/messages-catalog.json'
        if not catalog_path.exists():
            self.skipTest('Private source catalog is unavailable')
        catalog = {e['id']: e for e in json.loads(catalog_path.read_text())['entries']}
        drafts = {}
        for path in (ROOT / 'translations/fa').glob('*.json'):
            value = json.loads(path.read_text())
            if value.get('format') == 'ootfa-translation-segments-v1':
                drafts.update({e['id']: e for e in value['entries']})
        # Full corpus font includes contextual glyphs absent from short fixtures.
        lines = [t for identifier in ('0x109A', '0x10D1', '0x1034')
                 for t in drafts[identifier]['texts']]
        with tempfile.TemporaryDirectory() as directory:
            font = compile_font_for_stream(ROOT / 'assets/fonts/Vazirmatn-Regular.ttf',
                                           Path(directory), lines, max_pixel_size=12)
            for identifier, pages in (('0x109A', 10), ('0x10D1', 6), ('0x1034', 2)):
                with self.subTest(identifier=identifier):
                    source = catalog[identifier]['source_tokens']
                    result = compile_stream(source, drafts[identifier]['texts'], font,
                                            max_lines=4, line_height=14,
                                            compact_layout=True, raw_limit=8192)
                    self.assertEqual(len(result.report['pages']), pages)
                    expected = [t for t in source if t['type'] not in {'text', 'padding'}]
                    actual = [t for t in decode_stream(result.data)
                              if t['type'] not in {'glyph', 'anchor', 'padding'}]
                    self.assertEqual(actual, expected)
                    self.assertLessEqual(len(result.data), 8192)
                    # Source binding is also checked by the original strict codec.
                    self.assertTrue(encode_message(source).endswith(b'\x02') or source[-1]['type'] == 'padding')

    def test_v05_default_stream_bytes_stay_identical(self):
        directory = ROOT / 'private/ootfa-v3-sample-20261030-generated'
        catalog_path = ROOT / 'private/messages-catalog.json'
        if not directory.exists() or not catalog_path.exists():
            self.skipTest('Private v0.5 generated reference is unavailable')
        font = json.loads((directory / 'font/font.json').read_text())
        catalog = {e['id']: e for e in json.loads(catalog_path.read_text())['entries']}
        draft = json.loads((ROOT / 'translations/fa/kokiri-1070-10df.json').read_text())
        entry = next(e for e in draft['entries'] if e['id'] == '0x1095')
        actual = compile_stream(catalog['0x1095']['source_tokens'], entry['texts'], font)
        expected = json.loads((directory / 'stream-0x1095.json').read_text())
        self.assertEqual(actual.data, bytes.fromhex(expected['data_hex']))


if __name__ == '__main__':
    unittest.main()
