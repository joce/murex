"""The script that measures the wet media's invariants
(``tools/aquarelle/invariants.py``) still runs, every check of it, on its
tiny plan: two scenarios on one ground, which hold."""

import importlib.util
import sys
from pathlib import Path

TOOL = Path(__file__).parents[2] / "tools" / "aquarelle" / "invariants.py"


def _tool():
    spec = importlib.util.spec_from_file_location("invariants", TOOL)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def test_every_check_of_the_invariants_script_runs_and_holds(capsys):
    tool = _tool()
    status = tool.main(["--plan", "tiny"])
    out = capsys.readouterr().out
    assert status == 0, out
    for check in tool.CHECKS:
        assert f"\n{check}" in out, check
    assert "FAIL" not in out
