"""Independent numeric cases and corruption regressions for linked segments."""
from pathlib import Path
import struct
import tempfile
import unittest


HERE = Path(__file__).resolve().parent
import sys
sys.path.insert(0, str(HERE))
from boot_relocations import Elf32BE, Relocation, RelocationVerifier, verify_relocated_bytes


class RelocationArithmeticTests(unittest.TestCase):
    def setUp(self):
        # Fixed MIPS instructions: addiu's signed low half crosses the 0x8000
        # boundary, so the linker must carry into LUI. The other two words are
        # a pointer and jal target. Values are explicit, not computed by verifier.
        self.original = struct.pack('>5I', 0x3C048011, 0x24844DD0, 0x80001000, 0x0C000400, 0xDEADBEEF)
        self.actual = struct.pack('>5I', 0x3C048012, 0x2484F5C0, 0x80002340, 0x0C0008D0, 0xDEADBEEF)
        self.old = [Relocation(0, 5, 'bss', 0x80114DD0), Relocation(4, 6, 'bss', 0x80114DD0),
                    Relocation(8, 2, 'func', 0x80001000), Relocation(12, 4, 'func', 0x80001000)]
        self.new = [Relocation(0, 5, 'bss', 0x8011F5C0), Relocation(4, 6, 'bss', 0x8011F5C0),
                    Relocation(8, 2, 'func', 0x80002340), Relocation(12, 4, 'func', 0x80002340)]

    def test_exact_hi_lo_carry_pointer_and_jump_values(self):
        result = verify_relocated_bytes(self.original, self.actual, self.old, self.new)
        self.assertEqual(result['relocations_checked'], 4)
        self.assertEqual(len(result['changed_words']), 4)
        self.assertTrue(result['all_relocation_values_match'])

    def test_rejects_opcode_nonrelocation_and_wrong_operand_corruption(self):
        for offset, bit in ((0, 4), (16, 1), (7, 1), (11, 1), (15, 1)):
            with self.subTest(offset=offset):
                data = bytearray(self.actual)
                data[offset] ^= bit
                with self.assertRaisesRegex(ValueError, 'exact emitted MIPS relocations'):
                    verify_relocated_bytes(self.original, bytes(data), self.old, self.new)

    def test_rejects_wrong_relocation_topology_or_geometry(self):
        bad = [Relocation(0, 5, 'other', 0x8011F5C0), *self.new[1:]]
        with self.assertRaisesRegex(ValueError, 'topology'):
            verify_relocated_bytes(self.original, self.actual, self.old, bad)
        with self.assertRaisesRegex(ValueError, 'size or relocation count'):
            verify_relocated_bytes(self.original, self.actual[:-1], self.old, self.new)
        for row in (Relocation(-4, 2, 'x', 0), Relocation(2, 2, 'x', 0),
                    Relocation(20, 2, 'x', 0), Relocation(0, 7, 'x', 0)):
            with self.subTest(row=row), self.assertRaisesRegex(ValueError, 'Unsupported or out-of-bounds'):
                verify_relocated_bytes(self.original, self.original, [row], [row])

    def test_moved_unpaired_hi_refuses_instead_of_masking(self):
        with self.assertRaisesRegex(ValueError, 'no matching LO16'):
            verify_relocated_bytes(self.original, self.actual, self.old[:1], self.new[:1])


class LinkedInputTests(unittest.TestCase):
    def test_partial_link_and_object_identity_are_both_required(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source, target = root / 'source', root / 'target'
            for tree in (source, target):
                p = tree / 'build/ntsc-1.0/segments'
                p.mkdir(parents=True)
                (p / 'boot.ld').write_text('SECTIONS {\n build/ntsc-1.0/src/boot/idle.o(.text*)\n}\n')
                (p / 'boot.plf').write_bytes(b'identical original partial link')
                obj = tree / 'build/ntsc-1.0/src/boot/idle.o'
                obj.parent.mkdir(parents=True)
                obj.write_bytes(b'identical original object')
            def context():
                verifier = RelocationVerifier.__new__(RelocationVerifier)
                verifier.source, verifier.target, verifier._identity = source, target, {}
                return verifier
            self.assertEqual(context().unchanged_inputs('..boot')['objects_checked'], 1)
            for relative in ('segments/boot.plf', 'src/boot/idle.o'):
                p = target / 'build/ntsc-1.0' / relative
                original = p.read_bytes()
                p.write_bytes(bytes([original[0] ^ 1]) + original[1:])
                with self.subTest(relative=relative), self.assertRaisesRegex(ValueError, 'intermediate input changed'):
                    context().unchanged_inputs('..boot')
                p.write_bytes(original)

    def test_truncated_and_wrong_endian_elf_refuse(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'bad.elf'
            path.write_bytes(b'\x7fELF')
            with self.assertRaisesRegex(ValueError, 'bounds'):
                Elf32BE(path)
            path.write_bytes(struct.pack('>16sHHIIIIIHHHHHH', b'\x7fELF\x01\x01\x01',
                                         2, 8, 1, 0, 0, 52, 0, 52, 0, 0, 40, 1, 0))
            with self.assertRaisesRegex(ValueError, 'big-endian ELF32'):
                Elf32BE(path)


ROOT = HERE.parents[1]
SOURCE = ROOT / 'private/builds/restored-20261030/zelda-oot-reference'
TARGET = ROOT / 'private/builds/oot-v3-sample-20261030'


@unittest.skipUnless((SOURCE / 'build/ntsc-1.0/oot-ntsc-1.0.elf').exists() and
                     (TARGET / 'build/ntsc-1.0/oot-ntsc-1.0.elf').exists(), 'private linked ELF fixtures absent')
class ActualBootTests(unittest.TestCase):
    def test_actual_boot_all_operands_proved_and_rom_mismatch_refuses(self):
        verifier = RelocationVerifier(SOURCE, TARGET)
        try:
            original, actual = verifier.old.data('..boot'), verifier.new.data('..boot')
            result = verifier.verify('..boot', original, actual)
            self.assertGreater(result['relocations_checked'], 1000)
            self.assertGreater(result['objects_checked'], 10)
            tampered = bytes([actual[0] ^ 1]) + actual[1:]
            with self.assertRaisesRegex(ValueError, 'ROM segment bytes differ'):
                verifier.verify('..boot', original, tampered)
        finally:
            verifier.close()


if __name__ == '__main__':
    unittest.main()
