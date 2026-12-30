"""A non-zero exit says why on stderr, even when reports go to files."""
import json
import subprocess
import sys

from prcontrol.explain import _cause, _line

CALC = "def value(): return 1\n"


def run(repo, base, head, tmp_path, *flags):
    return subprocess.run(
        [sys.executable, "-m", "prcontrol.cli", str(repo), "--base", base, "--head", head,
         "--json-out", str(tmp_path / "out.json"), "--md-out", str(tmp_path / "out.md"), *flags],
        capture_output=True, text=True)


def test_sibling_import_names_the_test_support_directory(make_repo, tmp_path):
    repo, base, head = make_repo(
        {"calc.py": CALC},
        {"tests/helpers.py": "ONE = 1\n",
         "tests/test_calc.py": "from helpers import ONE\nfrom calc import value\n"
                               "def test_value():\n    assert value() == ONE\n"})
    proc = run(repo, base, head, tmp_path)
    assert proc.returncode == 1
    assert "comparison incomplete" in proc.stderr
    assert "base: ModuleNotFoundError: No module named 'helpers'" in proc.stderr
    assert "try: --test-support tests\n" in proc.stderr
    fixed = run(repo, base, head, tmp_path, "--test-support", "tests")
    assert fixed.returncode == 0, fixed.stderr
    assert fixed.stderr == ""


def test_missing_production_module_gets_no_hint(make_repo, tmp_path):
    repo, base, head = make_repo(
        {"calc.py": CALC},
        {"extra.py": "TWO = 2\n",
         "tests/test_calc.py": "from extra import TWO\ndef test_two():\n    assert TWO == 2\n"})
    proc = run(repo, base, head, tmp_path)
    assert proc.returncode == 1
    assert "base: ModuleNotFoundError: No module named 'extra'" in proc.stderr
    assert "--test-support" not in proc.stderr


def test_raised_exceptions_are_listed_and_bounded(make_repo, tmp_path):
    test = "".join(f"def test_{i}():\n    calc.value()\n" for i in range(5))
    repo, base, head = make_repo(
        {"calc.py": "def value(): raise KeyError('gone')\n"},
        {"calc.py": CALC, "test_calc.py": "import calc\n" + test})
    proc = run(repo, base, head, tmp_path)
    assert proc.returncode == 1
    assert "base: 5 test(s) ended in an error" in proc.stderr
    assert "test_calc.py::test_0: 'gone'" in proc.stderr
    assert "and 2 more" in proc.stderr
    assert "--base-failure-witness" in proc.stderr
    assert all(line.startswith("pr-control: ") for line in proc.stderr.splitlines())


def test_fail_on_exits_say_why(make_repo, tmp_path):
    test = "import calc\ndef test_value():\n    assert calc.value() == 1\n"
    repo, base, head = make_repo({"calc.py": CALC}, {"test_calc.py": test})
    proc = run(repo, base, head, tmp_path, "--fail-on", "no-control")
    assert proc.returncode == 2
    assert "no test shows fix_confirmed (--fail-on no-control); passes_both: 1" in proc.stderr


def test_regression_exit_says_why(make_repo, tmp_path):
    test = "import calc\ndef test_value():\n    assert calc.value() == 1\n"
    repo, base, head = make_repo(
        {"calc.py": CALC, "test_calc.py": test},
        {"calc.py": "def value(): return 2\n"})
    proc = run(repo, base, head, tmp_path, "--targets", "test_calc.py", "--fail-on", "regression")
    assert proc.returncode == 2
    assert "1 new failure(s) on head (--fail-on regression)" in proc.stderr


def test_messages_stay_on_one_bounded_line():
    assert _line("a\n::error::b\x1b[0m") == "a ::error::b [0m"
    assert len(_line("x" * 1000)) == 300
    assert _cause('attempt 1: [{"error": "..\\nE   ValueError: boom\\nE   more"}]') == "ValueError: boom"


def test_cause_names_the_error_not_the_file_line():
    syntax = [{"error": 'x.py:1: in parse\nE     File "/t/a.py", line 1\nE       def (:\nE   SyntaxError: invalid syntax'}]
    assert _cause("attempt 1: " + json.dumps(syntax)) == "SyntaxError: invalid syntax"
    quoted = [{"error": 'E   ValueError: bad "thing" here'}]
    assert _cause(json.dumps(quoted)) == 'ValueError: bad "thing" here'


def test_directory_target_still_gets_the_hint(make_repo, tmp_path):
    repo, base, head = make_repo(
        {"calc.py": CALC},
        {"tests/helpers.py": "ONE = 1\n",
         "tests/test_calc.py": "from helpers import ONE\ndef test_one():\n    assert ONE\n"})
    proc = run(repo, base, head, tmp_path, "--targets", "tests")
    assert "try: --test-support tests\n" in proc.stderr
