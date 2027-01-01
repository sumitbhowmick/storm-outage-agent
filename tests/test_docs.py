"""Every design decision must say why, and on what evidence."""
import re
from pathlib import Path

import pytest

DOCS = Path(__file__).parents[1] / "docs"
RECORDS = sorted((DOCS / "decisions").glob("0*.md"))
PARTS = ("Decision", "Why", "Evidence", "Cost", "Also considered", "Learned", "Look again if")


@pytest.mark.parametrize("record", RECORDS, ids=lambda path: path.stem)
def test_a_decision_record_is_complete(record):
    text = record.read_text(encoding="utf-8")
    parts = dict(re.findall(r"^## (.+?)\n+(.*?)(?=\n## |\Z)", text, re.MULTILINE | re.DOTALL))
    assert [part for part in PARTS if not parts.get(part, "").strip()] == []
    assert record.name in (DOCS / "decisions/README.md").read_text(encoding="utf-8"), "missing from the list"
    assert record.name in (DOCS / "journal.md").read_text(encoding="utf-8"), "missing from the journal"


def test_links_between_documents_work():
    broken = []
    for page in [*DOCS.rglob("*.md"), DOCS.parent / "README.md", DOCS.parent / "ROADMAP.md"]:
        for link in re.findall(r"\]\(([^)#\s]+)[^)]*\)", page.read_text(encoding="utf-8")):
            if "://" not in link and not (page.parent / link).exists():
                broken.append(f"{page.name}: {link}")
    assert broken == []
