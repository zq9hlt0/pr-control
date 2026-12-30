"""Short stderr reasons for a comparison that cannot be trusted as complete."""

from __future__ import annotations

import json
import re
from pathlib import Path

_SHOWN = 3


def _line(value: object, limit: int = 300) -> str:
    """One bounded line: test ids and messages come from the tested project."""
    text = "".join(c if c.isprintable() else " " for c in str(value))
    return text if len(text) <= limit else text[:limit - 3] + "..."


def _cause(error: str) -> str:
    text = error
    # Collection errors arrive as JSON, sometimes behind an "attempt N:" label.
    start = error.find("[{")
    if start >= 0:
        try:
            text = str(json.JSONDecoder().raw_decode(error, start)[0][0]["error"])
        except (ValueError, LookupError, TypeError):
            pass
    found = re.findall(r"(?m)^E {2,}(.+)$", text)
    if not found:
        return _line(text)
    # A SyntaxError prints the file and source line first, the error type last.
    named = [line for line in found if re.match(r"[A-Za-z_][\w.]*(Error|Exception|Warning)\b", line)]
    return _line((named or found)[0])


def _support_hint(head: Path, targets: list[str], errors: list[str]) -> str | None:
    """Name the test directory that holds a module a test failed to import."""
    missing = sorted({name for error in errors
                      for name in re.findall(r"No module named '(\w+)", error)})
    found = []
    for name in missing:
        for target in targets:
            path = Path(target.split("::", 1)[0])
            # A directory target can hold the helpers itself.
            own = [path] if (head / path).is_dir() else []
            for parent in [*own, *path.parents]:
                # The root and src are already searched. A package directory or
                # anything under src holds importable code, not loose helpers.
                if (parent == Path(".") or parent.parts[0] == "src"
                        or (head / parent / "__init__.py").is_file()):
                    continue
                if ((head / parent / f"{name}.py").is_file() or (head / parent / name).is_dir()):
                    found.append(parent.as_posix())
    if not found:
        return None
    flags = " ".join(f"--test-support {path}" for path in dict.fromkeys(found))
    return f"a test imports a module that sits next to the tests; try: {flags}"


def incomplete_reasons(payload: dict, head: Path, can_hint: bool) -> list[str]:
    diff = payload["suite_diff"]
    if diff["complete"]:
        return []
    lines = []
    errors = payload["collection_errors"]
    for ref, error in errors.items():
        lines.append(f"{ref}: {_cause(error)}")
    rows = {row["test"]: row for row in payload["verdicts"]}
    raised_on_base = False
    for ref, tests in diff["execution_errors"].items():
        if not tests:
            continue
        lines.append(f"{ref}: {len(tests)} test(s) ended in an error rather than a pass or a failed assertion")
        for test in tests[:_SHOWN]:
            details = rows.get(test, {}).get(f"{ref}_failure_details") or []
            message = next((d["exception_message"] for d in details if d.get("exception_message")), "")
            lines.append(f"  {_line(test, 150)}" + (f": {_line(message, 150)}" if message else ""))
            raised_on_base |= ref == "base" and any(d.get("raised") for d in details)
        if len(tests) > _SHOWN:
            lines.append(f"  and {len(tests) - _SHOWN} more")
    if raised_on_base:
        lines.append("if that exception is the bug being fixed, name it with --base-failure-witness")
    # With a collection error these differences only repeat it.
    if not errors:
        for side in ("base", "head"):
            only = diff[f"only_on_{side}"]
            if only:
                lines.append(f"{len(only)} test(s) ran only on {side}, e.g. {_line(only[0], 150)}")
        if diff["occurrence_mismatches"]:
            lines.append(f"{len(diff['occurrence_mismatches'])} test(s) ran a different number of times on base and head")
    support = payload.get("test_support") or []
    if can_hint:
        hint = _support_hint(head, payload["targets"], list(errors.values()))
        if hint and not support:
            lines.append(hint)
    return ["comparison incomplete, so no verdict can be relied on (details in the report)"] + lines
