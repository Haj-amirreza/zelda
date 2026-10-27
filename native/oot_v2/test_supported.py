"""Pinned selection recovery and optional prior-source preservation checks."""
import hashlib
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import build_supported as supported


class SupportedBuildTests(unittest.TestCase):
    def test_tracked_selection_count_hash_and_private_report_agree(self):
        data = json.loads(supported.TRACKED_IDS.read_text())
        self.assertEqual(data['count'], 1089)
        self.assertEqual(len(data['ids']), len(set(data['ids'])))
        digest = hashlib.sha256(('\n'.join(data['ids']) + '\n').encode('ascii')).hexdigest()
        self.assertEqual(digest, supported.IDS_SHA)
        self.assertEqual(data['id_sha256'], supported.IDS_SHA)
        self.assertEqual(supported.selected_ids(), data['ids'])

    def test_selection_recovers_when_private_fit_report_is_missing(self):
        with tempfile.TemporaryDirectory() as directory:
            with patch.object(supported, 'FIT_REPORT', Path(directory) / 'missing-fit-report.json'):
                self.assertEqual(len(supported.selected_ids()), 1089)

    def test_changed_present_fit_report_is_refused(self):
        with tempfile.TemporaryDirectory() as directory:
            report = Path(directory) / 'different-fit-report.json'
            report.write_text('{}')
            with patch.object(supported, 'FIT_REPORT', report):
                with self.assertRaisesRegex(ValueError, 'Fit report differs'):
                    supported.selected_ids()

    def test_absent_prior_tree_is_explicit_and_existing_source_is_protected(self):
        with tempfile.TemporaryDirectory() as directory:
            present = Path(directory) / 'prior-source.c'
            absent = Path(directory) / 'missing-name-tree/source.c'
            present.write_text('old immutable source')
            original = supported.optional_snapshot([present, absent])
            self.assertEqual(original[str(absent)], {'present': False, 'sha256': None})
            supported.check_optional(original, supported.optional_snapshot([present, absent]))
            present.write_text('changed source')
            with self.assertRaisesRegex(ValueError, 'protected source changed'):
                supported.check_optional(original, supported.optional_snapshot([present, absent]))
            present.unlink()  # Only a temporary test fixture; real source trees remain intact.
            supported.check_optional(original, supported.optional_snapshot([present, absent]))


if __name__ == '__main__':
    unittest.main()
