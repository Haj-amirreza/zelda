"""Apply the frozen extras adversarial matrix to the new v7 adapter.

Only module path and fresh destination prefix change. Assertions and frozen
fixtures are executed unchanged; historical tests/source are never modified.
"""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
FROZEN = ROOT / 'native/oot_v6a2/test_extras.py'
source = FROZEN.read_text()
anchor = 'HERE / "extras.py"'
assert source.count(anchor) == 1
source = source.replace(anchor, 'ROOT / "native/oot_v7/extras.py"')
source = source.replace('"oot-v6a2-independent-target"', '"oot-v6a2-cluster-v7-independent-target"')
namespace = {'__file__': str(FROZEN), '__name__': __name__}
exec(compile(source, str(FROZEN), 'exec'), namespace)
ExtrasTests = namespace['ExtrasTests']
