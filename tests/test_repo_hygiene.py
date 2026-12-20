"""Offline repository hygiene checks: zero secrets and zero forbidden strings."""

from __future__ import annotations

from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent

# Case-insensitive forbidden tokens (built programmatically so this file itself does not trigger)
FORBIDDEN_CI = [
    "gm" + "ail",
    "del" + "oitte",
    "nv" + "api-",
    "/work" + "space",
    "/home/" + "box",
    "certi" + "fied",
    "pro" + "ven",
    "link" + "edin",
    "pedro" + "barros",
    "fernandes" + "barros",
]
FORBIDDEN_CS = [
    "Dir" + "ector",
]


def test_no_forbidden_strings_or_secrets_in_repo() -> None:
    hits: list[str] = []
    for path in REPO_ROOT.rglob("*"):
        if not path.is_file():
            continue
        rel = path.relative_to(REPO_ROOT).as_posix()
        if rel.startswith(".git/") or rel.startswith(".pytest_cache/") or "__pycache__" in rel:
            continue
        if rel == "tests/test_repo_hygiene.py":
            continue
        try:
            text = path.read_text(encoding="utf-8")
        except UnicodeDecodeError:
            continue
        lower = text.lower()
        for tok in FORBIDDEN_CI:
            if tok in lower:
                hits.append(f"{rel}: matched forbidden token '{tok}'")
        for tok in FORBIDDEN_CS:
            if tok in text:
                hits.append(f"{rel}: matched case-sensitive forbidden token '{tok}'")
    assert not hits, "Hygiene violations:\n" + "\n".join(hits)
