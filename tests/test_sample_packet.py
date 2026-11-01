"""Packet readiness and privacy regressions; no game assets or Flips execution."""
import importlib.util
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import zipfile


SCRIPT = Path(__file__).resolve().parents[1] / 'scripts/package_test_sample.py'
SPEC = importlib.util.spec_from_file_location('ootfa_test_packet', SCRIPT)
packet = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(packet)


class SamplePacketTests(unittest.TestCase):
    def test_v5_requires_actual_native_metadata_and_target_bound_trim_proof(self):
        digest = next(k for k, v in packet.SAMPLES.items() if v['native'] == 'oot_v5')
        record = {'status': packet.READY, 'source_revision': packet.REVISION,
                  'complete_translation': False, 'selected_ids': 2057,
                  'selected_id_sha256': digest, 'target_bytes': 33882112,
                  'target_sha256': 'a' * 64, 'recomputed_crc6105_matches_header': True,
                  'generated': {'messages': 2057, 'pages': 3319},
                  'message_bank_validation': {'selected_messages_matched': 2057,
                                             'selected_messages_differing_from_original': 2057},
                  'ui_readback': {'labels': 34, 'all_exported_ia_bytes_match': True,
                                 'unselected_title_static_bytes_identical': True,
                                 'stock_converter_outputs_match': True},
                  'protected_hashes_unchanged': True}
        with self.assertRaisesRegex(ValueError, 'native choice'):
            packet.require_ready(record)
        record['native_data_readback'] = {'all_generated_native_tables_match': True, 'choice_pages': 138}
        with self.assertRaisesRegex(ValueError, 'compact ROM prefix'):
            packet.require_ready(record)
        record['padding_trim'] = {'referenced_prefix_byte_identical': True, 'crc6105_verified': True,
                                 'target_bytes': 33882112, 'target_sha256': 'b' * 64}
        with self.assertRaisesRegex(ValueError, 'compact ROM prefix'):
            packet.require_ready(record)
        record['padding_trim']['target_sha256'] = 'a' * 64
        packet.require_ready(record)

    def test_v4_selection_cannot_reuse_old_count_or_missing_readback(self):
        digest = next(k for k, v in packet.SAMPLES.items() if v['native'] == 'oot_v4')
        record = {'status': packet.READY, 'source_revision': packet.REVISION,
                  'complete_translation': False, 'selected_ids': 1319,
                  'selected_id_sha256': digest, 'target_bytes': packet.ROM_BYTES,
                  'recomputed_crc6105_matches_header': True}
        with self.assertRaisesRegex(ValueError, 'Build identity'):
            packet.require_ready(record)
        record.update(selected_ids=1862, target_bytes=41943040, generated={'messages': 1862, 'pages': 2958})
        with self.assertRaisesRegex(ValueError, 'actual 1862-message'):
            packet.require_ready(record)

    def test_unverified_build_cannot_touch_rom_tool_or_create_output(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            record = root / 'record.json'
            record.write_text(json.dumps({'status': 'generated-not-built'}))
            output = root / 'private/user-test-packets/test'
            with patch.object(packet, 'ROOT', root), patch.object(
                    packet, 'checked_rom', side_effect=AssertionError('Must refuse before ROM access')), patch.object(
                    packet, 'check_flips', side_effect=AssertionError('Must refuse before tool access')):
                with self.assertRaisesRegex(ValueError, 'has not passed build/readback'):
                    packet.package(record, 'test', output, base=root/'missing.z64',
                                   flips=root/'missing-tool', guide=root/'missing.md', ui_readback=root/'missing.json')
            self.assertFalse(output.parent.exists())

    def test_fit_counts_cannot_stand_in_for_actual_readback(self):
        record = {'status': packet.READY, 'source_revision': packet.REVISION,
                  'complete_translation': False, 'selected_ids': 1319,
                  'selected_id_sha256': packet.IDS_SHA, 'target_bytes': packet.ROM_BYTES,
                  'recomputed_crc6105_matches_header': True,
                  'generated': {'messages': 1319, 'pages': 1706},
                  'message_bank_validation': {}, 'ui_readback': {}}
        with self.assertRaisesRegex(ValueError, 'actual 1319-message and 34-label ROM readback'):
            packet.require_ready(record)

    def test_portable_zip_omits_extra_rom_base_header_and_logs(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            for name in packet.PAYLOAD:
                (root / name).write_bytes(b'public patch or text')
            for name in ('base.z64', 'target.z64', 'actual_pixels.h', 'flips.log', 'private-save.sra'):
                (root / name).write_bytes(b'private material')
            result = packet.portable_archive(root)
            with zipfile.ZipFile(root / result['path']) as archive:
                self.assertEqual(tuple(archive.namelist()), packet.PAYLOAD)
                self.assertTrue(all(archive.read(name) == b'public patch or text' for name in packet.PAYLOAD))
            with self.assertRaises(FileExistsError):
                packet.portable_archive(root)


if __name__ == '__main__':
    unittest.main()
