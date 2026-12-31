"""The pytest pythonpath option must follow the source tree being run."""
import json
import subprocess
import sys

import pytest

from conftest import BUGGY_CALC, FIX_TEST, FIXED_CALC

CONFIGS = {
    "pytest.ini": "[pytest]\npythonpath = {}\n",
    "pyproject.toml": '[tool.pytest.ini_options]\npythonpath = ["{}"]\n',
}


def compare(repo, base, head, tmp_path, *extra):
    report = tmp_path / "report.json"
    proc = subprocess.run(
        [sys.executable, "-m", "prcontrol.cli", str(repo), "--base", base, "--head", head,
         "--json-out", str(report), *extra],
        capture_output=True, text=True,
    )
    assert report.exists(), proc.stderr
    return json.loads(report.read_text()), proc


@pytest.mark.parametrize("config", sorted(CONFIGS))
@pytest.mark.parametrize("entry, module", [("src", "src/calc.py"), (".", "calc.py")])
def test_configured_pythonpath_follows_the_selected_tree(make_repo, tmp_path, config, entry, module):
    repo, base, head = make_repo(
        {module: BUGGY_CALC, config: CONFIGS[config].format(entry)},
        {module: FIXED_CALC, "tests/test_calc.py": FIX_TEST},
    )
    report, proc = compare(repo, base, head, tmp_path)
    assert [row["verdict"] for row in report["verdicts"]] == ["fix_confirmed"], proc.stderr


def test_the_option_still_reaches_a_directory_nothing_else_adds(make_repo, tmp_path):
    repo, base, head = make_repo(
        {"lib/calc.py": BUGGY_CALC, "pytest.ini": CONFIGS["pytest.ini"].format("lib")},
        {"lib/calc.py": FIXED_CALC, "tests/test_calc.py": FIX_TEST},
    )
    report, proc = compare(repo, base, head, tmp_path)
    # lib/ is not a layout whose origins are checked, but base must run base code.
    assert [(row["base"], row["head"]) for row in report["verdicts"]] == [("failed", "passed")], proc.stderr


def test_test_support_stays_on_head_beside_a_configured_entry(make_repo, tmp_path):
    repo, base, head = make_repo(
        {"calc.py": BUGGY_CALC, "pytest.ini": CONFIGS["pytest.ini"].format(". helpers")},
        {"calc.py": FIXED_CALC, "helpers/expected.py": "FIVE = 5\n",
         "tests/test_calc.py": "from calc import add\nfrom expected import FIVE\n\n\n"
                               "def test_add():\n    assert add(2, 3) == FIVE\n"},
    )
    report, proc = compare(repo, base, head, tmp_path, "--test-support", "helpers")
    assert [row["verdict"] for row in report["verdicts"]] == ["fix_confirmed"], proc.stderr


def test_test_support_wins_over_the_base_copy_of_the_helpers(make_repo, tmp_path):
    repo, base, head = make_repo(
        {"calc.py": BUGGY_CALC, "pytest.ini": CONFIGS["pytest.ini"].format(". helpers"),
         "helpers/expected.py": "FIVE = 4\n"},
        {"calc.py": FIXED_CALC, "helpers/expected.py": "FIVE = 5\n",
         "tests/test_calc.py": "from calc import add\nfrom expected import FIVE\n\n\n"
                               "def test_add():\n    assert add(2, 3) == FIVE\n"},
    )
    report, proc = compare(repo, base, head, tmp_path, "--test-support", "helpers")
    assert [row["verdict"] for row in report["verdicts"]] == ["fix_confirmed"], proc.stderr
