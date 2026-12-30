"""A failed pytest.warns() is an assertion even when -W error hides it."""
import json
import subprocess
import sys

import pytest

STRICT = "[pytest]\nfilterwarnings =\n    error\n"
CALC = "import warnings\ndef old(): warnings.warn({!r}, {})\n"


def run(make_repo, tmp_path, base_call, test, *flags):
    repo, base, head = make_repo(
        {"calc.py": base_call, "pytest.ini": STRICT},
        {"calc.py": CALC.format("new text", "DeprecationWarning"), "test_fix.py": test})
    out = tmp_path / "out.json"
    proc = subprocess.run(
        [sys.executable, "-m", "prcontrol.cli", str(repo), "--base", base, "--head", head,
         "--json-out", str(out), "--fail-on", "no-control", *flags],
        capture_output=True, text=True)
    return proc, json.loads(out.read_text())


WARNS = ("import pytest\nimport calc\ndef test_fix():\n"
         "    with pytest.warns(DeprecationWarning, match='new text'):\n"
         "        calc.old()\n")


@pytest.mark.skipif(int(pytest.__version__.split(".")[0]) < 8,
                    reason="pytest 7 does not re-emit unmatched warnings")
@pytest.mark.parametrize("category", ["DeprecationWarning", "UserWarning"])
def test_unmatched_warning_is_a_control(make_repo, tmp_path, category):
    witness = tmp_path / "witness.json"
    # The failure wording differs across pytest versions; this part does not.
    witness.write_text(json.dumps({"test_fix.py::test_fix": "Emitted warnings"}))
    proc, data = run(make_repo, tmp_path, CALC.format("old text", category), WARNS,
                     "--base-failure-witness", str(witness))
    assert proc.returncode == 0, proc.stderr
    assert data["summary"] == {"fix_confirmed": 1}
    row = data["verdicts"][0]
    assert row["base_failure_details"][0]["raised"] is False


@pytest.mark.parametrize("test", [
    # the warning escapes on its own
    "import calc\ndef test_fix():\n    calc.old()\n",
    # raised while a pytest failure is being handled, but not by pytest.warns
    "import pytest\nimport calc\ndef test_fix():\n    try:\n"
    "        calc.old()\n    except DeprecationWarning as e:\n"
    "        if 'old' not in str(e): return\n"
    "        try:\n            pytest.fail('seen')\n"
    "        except pytest.fail.Exception:\n            calc.old()\n",
])
def test_other_raised_warnings_stay_errors(make_repo, tmp_path, test):
    base_call = CALC.format("old text", "DeprecationWarning")
    repo, base, head = make_repo(
        {"calc.py": base_call, "pytest.ini": STRICT},
        {"calc.py": "def old(): pass\n", "test_fix.py": test})
    out = tmp_path / "out.json"
    subprocess.run([sys.executable, "-m", "prcontrol.cli", str(repo), "--base", base,
                    "--head", head, "--json-out", str(out)], capture_output=True, text=True)
    data = json.loads(out.read_text())
    assert data["summary"] == {"unrunnable": 1}
    assert data["verdicts"][0]["base_failure_details"][0]["raised"] is True
