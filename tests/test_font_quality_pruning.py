"""Independent pixel/bearing and fault-injection checks of the weighted fit.

Only private copies/symlinks of the pinned artifact graph are changed. The
actual production prepare() rejects faults; no historical source is modified.
"""
from copy import deepcopy
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest import mock

from ootfa.rom import FONT_DMA_INDEX, extract_dma_file, read_dma_table
from ootfa.translation import validate_translation_segments

ROOT = Path(__file__).resolve().parents[1]


class FontQualityPruningContracts(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        pins_path = ROOT / 'native/oot_v8_font/fit-pins.json'
        if not pins_path.is_file():
            raise unittest.SkipTest('New weighted fit pins unavailable')
        cls.pins = json.loads(pins_path.read_text())
        cls.fit = ROOT / cls.pins['fit_report']
        if not cls.fit.is_file():
            raise unittest.SkipTest('Pinned private weighted fit unavailable')
        cls.folder = cls.fit.parent
        cls.report = json.loads(cls.fit.read_text())
        cls.catalog = json.loads((ROOT / 'private/messages-catalog.json').read_text())
        cls.entries = {e['id']: e for e in cls.catalog['entries']}
        cls.atlas = (cls.folder / 'glyphs.i4').read_bytes()
        cls.shifts = json.loads((cls.folder / 'glyph-row-shifts.json').read_text())
        cls.icon_map = json.loads((cls.folder / 'icon-glyph-map.json').read_text())
        cls.source_map = json.loads((cls.folder / 'glyph-source-map.json').read_text())
        cls.profiles = {key: json.loads((cls.folder/key/'font.json').read_text())
                        for key in cls.report['font_pixel_sizes']}
        cls.drafts = {}
        for name in cls.pins['translations']:
            cls.drafts.update({e['id']: e for e in validate_translation_segments(cls.catalog,
                json.loads((ROOT/name).read_text()))})
        spec = importlib.util.spec_from_file_location('ootfa_v8_prepare_pruning_tested',
            ROOT / 'native/oot_v8_font/prepare.py')
        cls.prepare = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(cls.prepare)
        cls.private = ROOT / 'private/font-quality-independent-20261104'
        cls.private.mkdir(parents=True, exist_ok=True)

    def test_all_used_cells_keep_exact_pixels_bearing_metrics_and_stock_icons(self):
        used, keys = set(), set()
        for row in self.source_map:
            key = (row['font_key'], row['old_index'])
            self.assertNotIn(key, keys)
            keys.add(key)
            glyph = {g['index']: g for g in self.profiles[key[0]]['glyphs']}[key[1]]
            original = (self.folder/key[0]/'glyphs.i4').read_bytes()[key[1]*128:(key[1]+1)*128]
            index = row['new_index']
            self.assertTrue(type(index) is int and 0 <= index < len(self.shifts))
            self.assertEqual(self.atlas[index*128:(index+1)*128], original)
            self.assertEqual(self.shifts[index], glyph.get('texture_shift_y', 0))
            self.assertEqual(row['character'], glyph['character'])
            self.assertEqual(row['advance'], glyph['advance'])
            self.assertEqual(hashlib.sha256(original).hexdigest(), row['cell_sha256'])
        stock_rom = (ROOT/'private/base-us-10.z64').read_bytes()
        stock = extract_dma_file(stock_rom, read_dma_table(stock_rom)[FONT_DMA_INDEX])
        required = set()
        for item in self.report['selected_messages']:
            value = json.loads((self.folder/f"stream-{item['id']}.json").read_text())
            for record in value['records']:
                if record['type'] == 'glyph':
                    used.add(record['glyph_index'])
                elif record['type'] == 'stock_icon' and 0x086D <= int(item['id'],16) <= 0x087C:
                    required.add(record['stock_code'])
        self.assertEqual(required, {0x9F, 0xA0, 0xA1})
        for code in required:
            index = self.icon_map[code-0x9F]
            self.assertNotEqual(index, 0xFFFF)
            self.assertEqual(self.shifts[index], 0)
            self.assertEqual(self.atlas[index*128:(index+1)*128], stock[(code-32)*128:(code-31)*128])
            used.add(index)
        self.assertEqual(used, set(range(self.report['glyph_count'])))
        self.assertEqual(len(self.atlas), self.report['glyph_count']*128)

    def test_small_font_fallbacks_are_required_by_actual_large_font_fit(self):
        helper = self.prepare.helpers
        original = helper._checked(self.prepare.driver.SOURCE/'src/code/z_message.c', helper.MESSAGE_SHA)
        metrics = helper.legacy.derive_name_metrics((ROOT/'private/base-us-10.z64').read_bytes(), original)['metrics']
        normal = self.profiles['bold12']
        identity = {g['index']: g['index'] for g in normal['glyphs']}
        fallbacks = [item for item in self.report['selected_messages'] if item['font_key'] != 'bold12']
        self.assertTrue(fallbacks)
        self.assertFalse(any(item['font_key'] == 'regular11' for item in self.report['selected_messages']))
        for item in fallbacks:
            with self.subTest(message=item['id']):
                value, failures = self.prepare.driver.compile_profile(self.entries[item['id']],
                    self.drafts[item['id']], normal, normal, identity, metrics, helper)
                self.assertIsNone(value, '12px must actually refuse before selecting smaller profile')
                self.assertTrue(failures)

    def rejected_fault(self, mutation, pattern):
        with tempfile.TemporaryDirectory(prefix='fault-', dir=self.private) as tmp:
            root = Path(tmp)
            fit = root/'fit'
            fit.mkdir()
            for path in self.folder.iterdir():
                (fit/path.name).symlink_to(path, target_is_directory=path.is_dir())
            report = deepcopy(self.report)
            def replace(name, data):
                path = fit/name
                if path.is_symlink():
                    path.unlink()  # Never write through to the immutable fit.
                path.write_bytes(data if isinstance(data, bytes) else (json.dumps(data,ensure_ascii=False,indent=2)+'\n').encode())
            mutation(report, replace)
            replace('fit-report.json', report)
            pins = deepcopy(self.pins)
            pins['fit_report'] = str((fit/'fit-report.json').relative_to(ROOT))
            pins['fit_report_sha256'] = hashlib.sha256((fit/'fit-report.json').read_bytes()).hexdigest()
            path = root/'pins.json'
            path.write_text(json.dumps(pins)+'\n')
            translations = [ROOT/name for name in pins['translations']]
            with mock.patch.object(self.prepare, 'PINS', path), self.assertRaisesRegex(ValueError, pattern):
                self.prepare.prepare(self.prepare.driver.SOURCE, ROOT/'private/messages-catalog.json',
                    translations, root/'output')

    def test_changed_vertical_bearing_is_rejected(self):
        def fault(report, replace):
            shifts = self.shifts[:]
            shifts[self.source_map[0]['new_index']] += 1
            replace('glyph-row-shifts.json', shifts)
        self.rejected_fault(fault, 'Pruning changed')

    def test_missing_required_icon_is_rejected_even_with_selfconsistent_hashes(self):
        def fault(report, replace):
            mapping = self.icon_map[:]
            mapping[0] = 0xFFFF
            data = (json.dumps(mapping,ensure_ascii=False,indent=2)+'\n').encode()
            replace('icon-glyph-map.json', data)
            report['icon_map_sha256'] = hashlib.sha256(data).hexdigest()
        self.rejected_fault(fault, 'icon|Icon|sprite')

    def test_unused_atlas_tail_is_rejected_even_with_selfconsistent_hashes(self):
        def fault(report, replace):
            atlas = self.atlas + self.atlas[:128]
            replace('glyphs.i4', atlas)
            replace('glyph-row-shifts.json', self.shifts+[self.shifts[0]])
            report['glyph_count'] += 1
            report['atlas_bytes'] += 128
            report['atlas_sha256'] = hashlib.sha256(atlas).hexdigest()
        self.rejected_fault(fault, 'unused|holes|indices')
