#!/usr/bin/env python3
"""Run unchanged tests using the same stock converter rebuilt for this CPU.

Only restored -march=native libn64texconv.so loads are redirected in this test
process. Source, pristine files, tests and all assertions remain unchanged.
"""
import argparse
import ctypes
import hashlib
import json
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / 'src'), str(ROOT / 'tests')]
RESTORED_SHA = 'b17320ebc0a85075d1db28fe7d6dfb9bf958cb6856b9a09c1e8a077cdacc58e5'


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--library', required=True, type=Path)
    parser.add_argument('--module', help='Optional focused unittest module')
    parser.add_argument('--receipt', required=True, type=Path)
    args = parser.parse_args()
    library = args.library.resolve(strict=True)
    if not library.is_relative_to(ROOT / 'private'):
        parser.error('Portable library must remain under private/')
    receipt_path = args.receipt.absolute()
    if not receipt_path.is_relative_to(ROOT / 'private') or receipt_path.exists():
        parser.error('Use a fresh private receipt path')
    receipt_path.parent.mkdir(parents=True, exist_ok=True)
    original_cdll, redirects = ctypes.CDLL, []

    def portable_cdll(name, *positional, **options):
        if isinstance(name, (str, Path)):
            path = Path(name)
            if (path.name == 'libn64texconv.so' and path.is_file() and
                    hashlib.sha256(path.read_bytes()).hexdigest() == RESTORED_SHA):
                redirects.append({'requested': str(path), 'actual': str(library)})
                name = str(library)
        return original_cdll(name, *positional, **options)

    ctypes.CDLL = portable_cdll
    try:
        loader = unittest.defaultTestLoader
        suite = loader.loadTestsFromName(args.module) if args.module else loader.discover(str(ROOT / 'tests'))
        result = unittest.TextTestRunner(verbosity=2).run(suite)
    finally:
        ctypes.CDLL = original_cdll
    receipt = {'tests': result.testsRun, 'failures': len(result.failures),
               'errors': len(result.errors), 'skipped': len(result.skipped),
               'portable_library_sha256': hashlib.sha256(library.read_bytes()).hexdigest(),
               'restored_library_sha256': RESTORED_SHA, 'redirects': redirects,
               'scope': 'host tests; portable rebuild of same converter source, no device/gameplay acceptance'}
    receipt_path.write_text(json.dumps(receipt, indent=2) + '\n')
    return int(not result.wasSuccessful())


if __name__ == '__main__':
    raise SystemExit(main())
