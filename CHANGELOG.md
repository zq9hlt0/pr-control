# Changelog

## 0.2.0

- Label verdicts by whether the change added, edited or left the test unchanged, with `unknown` when the comparison cannot tell. Reports list added and edited tests first and show how many of those tests fail on base and pass on head.
- Let a base-failure witness name an exception. Classify an unmet `pytest.warns` expectation as an assertion failure even when `-W error` changes how pytest reports it.
- Explain incomplete comparisons and failed `--fail-on` gates on stderr.
- Resolve pytest's configured `pythonpath` against each worktree. If a directory also appears in `--test-support`, use the explicitly selected copy.

## 0.1.0

First tagged version, with the negative-control CLI and GitHub Action.
