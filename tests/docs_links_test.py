"""Check that relative links in the documentation and skill symlinks resolve."""

from __future__ import annotations

from pathlib import Path
import re

import pytest

_ROOT = Path(__file__).resolve().parent.parent
_DOC_DIRS = (".agents", ".claude", ".cursor", ".github", "docs")
_LINK = re.compile(r"\]\(([^)\s]+)\)")
_FENCE = re.compile(r"^```.*?^```", re.MULTILINE | re.DOTALL)
_EXTERNAL = re.compile(r"^(?:[a-z][a-z0-9+.-]*:|#)", re.IGNORECASE)


def _markdown_files() -> list[Path]:
    files = set(_ROOT.glob("*.md"))
    for directory in _DOC_DIRS:
        files.update((_ROOT / directory).rglob("*.md"))
        files.update((_ROOT / directory).rglob("*.mdc"))
    return sorted(files)


@pytest.mark.parametrize(
    "path", _markdown_files(), ids=lambda path: str(path.relative_to(_ROOT))
)
def test_relative_links_resolve(path: Path) -> None:
    """Every relative link must point at an existing file or folder."""
    text = _FENCE.sub("", path.read_text(encoding="utf-8"))
    broken = [
        link
        for link in _LINK.findall(text)
        if not _EXTERNAL.match(link)
        and not (path.parent / link.split("#", 1)[0]).exists()
    ]
    assert not broken, f"broken links in {path.relative_to(_ROOT)}: {broken}"


@pytest.mark.parametrize("tool", [".claude", ".cursor"])
def test_every_skill_is_linked(tool: str) -> None:
    """Each skill in .agents/skills/ must be reachable from the tool's skill folder."""
    skills = {path.parent.name for path in _ROOT.glob(".agents/skills/*/SKILL.md")}
    linked = {path.parent.name for path in _ROOT.glob(f"{tool}/skills/*/SKILL.md")}
    assert linked == skills
